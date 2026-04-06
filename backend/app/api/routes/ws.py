from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect
from jose import JWTError

from app.core.security import decode_token

router = APIRouter()

# In-memory connection store (per-process; for production, use Redis pub/sub)
_connections: dict[int, WebSocket] = {}


async def _authenticate_ws(token: str) -> dict | None:
    try:
        payload = decode_token(token)
        if payload.get("type") != "access":
            return None
        return payload
    except JWTError:
        return None


# -------------------------------------------------------------------------
# 11.1 WebSocket /ws/notifications
# -------------------------------------------------------------------------
@router.websocket("/notifications")
async def ws_notifications(
    websocket: WebSocket,
    token: str = Query(...),
):
    payload = await _authenticate_ws(token)
    if not payload:
        await websocket.close(code=4001, reason="Invalid token")
        return

    user_id = int(payload["sub"])
    await websocket.accept()
    _connections[user_id] = websocket

    try:
        while True:
            # Keep connection alive, listen for client pings
            await websocket.receive_text()
    except WebSocketDisconnect:
        _connections.pop(user_id, None)


async def send_notification(user_id: int, event: str, data: dict) -> None:
    """Utility to push a notification to a connected user."""
    ws = _connections.get(user_id)
    if ws:
        try:
            await ws.send_json({"event": event, "data": data})
        except Exception:
            _connections.pop(user_id, None)
