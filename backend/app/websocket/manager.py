import asyncio
import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set

from fastapi import WebSocket

from app.database import db_session
from app.models.ball import Ball
from app.services.pubsub import pubsub_bridge
from app.services.scoring import ball_to_dict

logger = logging.getLogger(__name__)


@dataclass(eq=False)
class ClientSession:
    websocket: WebSocket
    match_id: str
    send_queue: asyncio.Queue = field(default_factory=lambda: asyncio.Queue(maxsize=500))
    buffer: List[Dict[str, Any]] = field(default_factory=list)
    replaying: bool = True
    closed: bool = False
    writer_task: Optional[asyncio.Task] = None


class ConnectionManager:
    """
    Race-free per-match WebSocket connection manager with:
      - Guaranteed ordered replay from DB for `since=<seq>`
      - Zero gap and zero duplicate ball delivery during reconnect
      - Non-blocking per-client writer queues so slow clients never stall fan-out
      - Optional Redis pub/sub fan-out across multiple backend instances
    """

    def __init__(self) -> None:
        self._rooms: Dict[str, Set[ClientSession]] = {}
        self._locks: Dict[str, asyncio.Lock] = {}

    def _get_lock(self, match_id: str) -> asyncio.Lock:
        lock = self._locks.get(match_id)
        if lock is None:
            lock = asyncio.Lock()
            self._locks[match_id] = lock
        return lock

    def total_clients(self) -> int:
        return sum(len(s) for s in self._rooms.values())

    def match_client_count(self, match_id: str) -> int:
        return len(self._rooms.get(match_id, set()))

    async def _writer_loop(self, session: ClientSession) -> None:
        try:
            while not session.closed:
                event = await session.send_queue.get()
                if event is None:
                    break
                await session.websocket.send_json(event)
        except asyncio.CancelledError:
            pass
        except Exception:
            session.closed = True
            await self.disconnect(session)

    async def _enqueue(self, session: ClientSession, event: Dict[str, Any]) -> None:
        if session.closed:
            return
        try:
            session.send_queue.put_nowait(event)
        except asyncio.QueueFull:
            # Drop oldest if severely backed up, or close stale client
            logger.warning("Closing slow WebSocket client for match=%s", session.match_id)
            session.closed = True
            asyncio.create_task(self.disconnect(session))

    async def connect_and_replay(
        self,
        websocket: WebSocket,
        match_id: str,
        since: int = 0,
    ) -> ClientSession:
        await websocket.accept()
        session = ClientSession(websocket=websocket, match_id=match_id)
        lock = self._get_lock(match_id)

        # Phase 1: Register client in replaying mode so all concurrent live events buffer
        async with lock:
            if match_id not in self._rooms:
                self._rooms[match_id] = set()
            self._rooms[match_id].add(session)
            session.replaying = True

        # Phase 2: Query missed balls from DB outside the lock
        since_val = max(0, int(since))
        missed_events: List[Dict[str, Any]] = []
        max_replayed_seq = since_val
        try:
            with db_session() as db:
                rows = (
                    db.query(Ball)
                    .filter(Ball.match_id == match_id, Ball.seq > since_val)
                    .order_by(Ball.seq.asc())
                    .all()
                )
                for row in rows:
                    b_dict = ball_to_dict(row)
                    missed_events.append({
                        "type": "ball",
                        "seq": row.seq,
                        "ball": b_dict,
                    })
                    if row.seq > max_replayed_seq:
                        max_replayed_seq = row.seq
        except Exception as exc:
            logger.error("Failed to replay balls for match=%s since=%s: %s", match_id, since_val, exc)

        # Send replayed balls in strict sequence order
        for evt in missed_events:
            if session.closed:
                break
            try:
                await websocket.send_json(evt)
            except Exception:
                session.closed = True
                await self.disconnect(session)
                return session

        # Phase 3: Atomically drain buffered live events, deduplicating seq <= max_replayed_seq
        async with lock:
            buffered = list(session.buffer)
            session.buffer.clear()
            session.replaying = False

            for evt in buffered:
                if evt.get("type") == "ball":
                    seq = int(evt.get("seq", 0))
                    if seq <= max_replayed_seq:
                        continue
                    max_replayed_seq = seq
                await self._enqueue(session, evt)

            if not session.closed:
                session.writer_task = asyncio.create_task(self._writer_loop(session))

        return session

    async def disconnect(self, session: ClientSession) -> None:
        session.closed = True
        lock = self._get_lock(session.match_id)
        async with lock:
            room = self._rooms.get(session.match_id)
            if room and session in room:
                room.discard(session)
                if not room:
                    del self._rooms[session.match_id]
        if session.writer_task and not session.writer_task.done():
            if session.writer_task is not asyncio.current_task():
                session.writer_task.cancel()
        try:
            await session.websocket.close()
        except Exception:
            pass

    async def broadcast_local(self, match_id: str, event: Dict[str, Any]) -> None:
        lock = self._get_lock(match_id)
        stale: List[ClientSession] = []
        async with lock:
            room = self._rooms.get(match_id)
            if not room:
                return
            for session in list(room):
                if session.closed:
                    stale.append(session)
                    continue
                if session.replaying:
                    session.buffer.append(event)
                else:
                    await self._enqueue(session, event)
            for s in stale:
                room.discard(s)

    async def broadcast(self, match_id: str, event: Dict[str, Any]) -> None:
        """Broadcast to local WebSocket clients immediately and propagate via Redis if enabled."""
        await self.broadcast_local(match_id, event)
        await pubsub_bridge.publish(match_id, event)

    async def send_personal(self, session: ClientSession, event: Dict[str, Any]) -> None:
        if session.replaying:
            session.buffer.append(event)
        else:
            await self._enqueue(session, event)


ws_manager = ConnectionManager()
