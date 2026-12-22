import logging

from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect

from app.websocket.manager import ws_manager

logger = logging.getLogger(__name__)

router = APIRouter()


@router.websocket("/ws")
async def websocket_endpoint(
    websocket: WebSocket,
    matchId: str = Query(default="demo"),
    since: int = Query(default=0, ge=0),
):
    session = await ws_manager.connect_and_replay(websocket, match_id=matchId, since=since)
    try:
        while not session.closed:
            data = await websocket.receive_json()
            msg_type = data.get("type") if isinstance(data, dict) else None
            if msg_type == "ping":
                await ws_manager.send_personal(session, {"type": "pong"})
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        logger.debug("WebSocket closed for match=%s: %s", matchId, exc)
    finally:
        await ws_manager.disconnect(session)

