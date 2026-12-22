from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database import get_db
from app.dependencies import get_current_user
from app.models.chat import ChatMessage
from app.models.match import Match
from app.models.user import User
from app.schemas.chat import ChatListResponse, ChatMessageOut, ChatRequest
from app.services.moderation_service import moderate_message
from app.websocket.manager import ws_manager

router = APIRouter(prefix="/api/matches", tags=["chat"])


@router.get("/{match_id}/chat", response_model=ChatListResponse)
def get_chat_messages(
    match_id: str,
    limit: int = Query(default=60, ge=1, le=200),
    db: Session = Depends(get_db),
):
    match = db.query(Match).filter(Match.id == match_id).first()
    if match is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Match '{match_id}' not found.",
        )

    rows = (
        db.query(ChatMessage, User.name)
        .join(User, User.id == ChatMessage.user_id)
        .filter(
            ChatMessage.match_id == match_id,
            ChatMessage.moderation_status == "approved",
        )
        .order_by(ChatMessage.created_at.desc())
        .limit(limit)
        .all()
    )
    rows.reverse()

    messages = [
        ChatMessageOut(
            id=msg.id,
            user_id=msg.user_id,
            username=username,
            match_id=msg.match_id,
            text=msg.text,
            moderation_status=msg.moderation_status,
            moderation_reason=msg.moderation_reason,
            created_at=msg.created_at,
        )
        for msg, username in rows
    ]
    return ChatListResponse(messages=messages)


@router.post("/{match_id}/chat", response_model=ChatMessageOut, status_code=status.HTTP_201_CREATED)
async def post_chat_message(
    match_id: str,
    payload: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    match = db.query(Match).filter(Match.id == match_id).first()
    if match is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Match '{match_id}' not found.",
        )

    text = payload.text.strip()
    if not text:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Message cannot be empty.",
        )
    if len(text) > settings.chat_max_length:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"Message exceeds maximum length of {settings.chat_max_length} characters.",
        )

    # Rate limit: max 5 messages per user in 10 seconds
    cutoff = datetime.now(timezone.utc) - timedelta(seconds=settings.chat_window_seconds)
    recent_count = (
        db.query(func.count(ChatMessage.id))
        .filter(
            ChatMessage.user_id == current_user.id,
            ChatMessage.created_at >= cutoff,
        )
        .scalar()
        or 0
    )
    if recent_count >= settings.chat_max_messages:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                f"Rate limit exceeded: maximum {settings.chat_max_messages} messages "
                f"per {settings.chat_window_seconds} seconds."
            ),
        )

    # Moderation check (Gemini when configured + deterministic local safeguard)
    is_allowed, reason, _provider = await moderate_message(text)
    if not is_allowed:
        rejected_msg = ChatMessage(
            user_id=current_user.id,
            match_id=match_id,
            text=text,
            moderation_status="rejected",
            moderation_reason=reason,
        )
        db.add(rejected_msg)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=reason,
        )

    message = ChatMessage(
        user_id=current_user.id,
        match_id=match_id,
        text=text,
        moderation_status="approved",
        moderation_reason=None,
    )
    db.add(message)
    db.commit()
    db.refresh(message)

    out = ChatMessageOut(
        id=message.id,
        user_id=current_user.id,
        username=current_user.name,
        match_id=message.match_id,
        text=message.text,
        moderation_status=message.moderation_status,
        moderation_reason=None,
        created_at=message.created_at,
    )

    await ws_manager.broadcast(match_id, {
        "type": "chat",
        "message": out.model_dump(mode="json"),
    })
    return out

