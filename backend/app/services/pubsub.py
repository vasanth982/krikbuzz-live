import asyncio
import json
import logging
import uuid
from typing import Any, Awaitable, Callable, Dict, Optional

from app.core.config import get_settings

logger = logging.getLogger(__name__)

CHANNEL_PREFIX = "krikbuzz:match:"


class RedisPubSubBridge:
    """
    Optional Redis pub/sub bridge for scaling Krikbuzz Live across multiple FastAPI instances.
    When REDIS_URL is not configured or unreachable, transparently falls back to local WS broadcast.
    """

    def __init__(self) -> None:
        self.instance_id = str(uuid.uuid4())
        self._client = None
        self._pubsub = None
        self._listen_task: Optional[asyncio.Task] = None
        self._handler: Optional[Callable[[str, Dict[str, Any]], Awaitable[None]]] = None
        self.connected = False

    async def start(
        self,
        local_handler: Callable[[str, Dict[str, Any]], Awaitable[None]],
    ) -> None:
        self._handler = local_handler
        settings = get_settings()
        if not settings.is_redis_configured:
            logger.info("REDIS_URL not set; using local in-process WebSocket broadcasting.")
            return

        try:
            import redis.asyncio as aioredis

            self._client = aioredis.from_url(
                settings.redis_url,
                encoding="utf-8",
                decode_responses=True,
                socket_connect_timeout=3,
            )
            await self._client.ping()
            self._pubsub = self._client.pubsub()
            await self._pubsub.psubscribe(f"{CHANNEL_PREFIX}*")
            self.connected = True
            self._listen_task = asyncio.create_task(self._listen_loop())
            logger.info("Connected to Redis pub/sub (instance=%s).", self.instance_id[:8])
        except Exception as exc:
            logger.warning("Redis unavailable (%s); falling back to local broadcasting.", exc)
            self.connected = False
            self._client = None
            self._pubsub = None

    async def _listen_loop(self) -> None:
        try:
            async for message in self._pubsub.listen():
                if message.get("type") != "pmessage":
                    continue
                try:
                    payload = json.loads(message["data"])
                    if payload.get("origin") == self.instance_id:
                        continue  # Avoid double-broadcasting our own published event
                    match_id = payload.get("match_id")
                    event = payload.get("event")
                    if match_id and event and self._handler:
                        await self._handler(match_id, event)
                except Exception as exc:
                    logger.warning("Error handling Redis pub/sub message: %s", exc)
        except asyncio.CancelledError:
            pass
        except Exception as exc:
            logger.warning("Redis listen loop stopped: %s", exc)
            self.connected = False

    async def publish(self, match_id: str, event: Dict[str, Any]) -> None:
        if not self.connected or self._client is None:
            return
        try:
            envelope = json.dumps({
                "origin": self.instance_id,
                "match_id": match_id,
                "event": event,
            })
            await self._client.publish(f"{CHANNEL_PREFIX}{match_id}", envelope)
        except Exception as exc:
            logger.warning("Failed to publish event to Redis: %s", exc)

    async def stop(self) -> None:
        self.connected = False
        if self._listen_task:
            self._listen_task.cancel()
            try:
                await self._listen_task
            except asyncio.CancelledError:
                pass
            self._listen_task = None
        if self._pubsub:
            try:
                await self._pubsub.close()
            except Exception:
                pass
            self._pubsub = None
        if self._client:
            try:
                await self._client.aclose()
            except Exception:
                pass
            self._client = None


pubsub_bridge = RedisPubSubBridge()

