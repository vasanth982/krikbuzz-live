from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database import get_db
from app.dependencies import get_current_admin
from app.models.ball import Ball
from app.models.chat import ChatMessage
from app.models.prediction import Prediction
from app.models.user import User
from app.schemas.admin import AdminOverviewOut
from app.services.pubsub import pubsub_bridge
from app.services.scoring import format_overs
from app.services.simulator import ensure_demo_match, simulator
from app.websocket.manager import ws_manager

router = APIRouter(prefix="/api/admin", tags=["admin"])


@router.get("/overview", response_model=AdminOverviewOut)
def admin_overview(
    _admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    demo = ensure_demo_match(db)

    total_users = db.query(func.count(User.id)).scalar() or 0
    total_deliveries = db.query(func.count(Ball.id)).scalar() or 0
    total_predictions = db.query(func.count(Prediction.id)).scalar() or 0
    scored_predictions = (
        db.query(func.count(Prediction.id))
        .filter(Prediction.status == "scored")
        .scalar()
        or 0
    )
    chat_approved = (
        db.query(func.count(ChatMessage.id))
        .filter(ChatMessage.moderation_status == "approved")
        .scalar()
        or 0
    )
    chat_rejected = (
        db.query(func.count(ChatMessage.id))
        .filter(ChatMessage.moderation_status == "rejected")
        .scalar()
        or 0
    )

    recent_users_rows = db.query(User).order_by(User.created_at.desc()).limit(10).all()
    recent_users = [
        {
            "id": u.id,
            "name": u.name,
            "email": u.email,
            "role": u.role,
            "created_at": u.created_at.isoformat() if u.created_at else None,
        }
        for u in recent_users_rows
    ]

    recent_chat_rows = (
        db.query(ChatMessage, User.name)
        .join(User, User.id == ChatMessage.user_id)
        .order_by(ChatMessage.created_at.desc())
        .limit(15)
        .all()
    )
    recent_chat = [
        {
            "id": msg.id,
            "username": uname,
            "match_id": msg.match_id,
            "text": msg.text,
            "moderation_status": msg.moderation_status,
            "moderation_reason": msg.moderation_reason,
            "created_at": msg.created_at.isoformat() if msg.created_at else None,
        }
        for msg, uname in recent_chat_rows
    ]

    return AdminOverviewOut(
        demo_match_id=demo.id,
        match_status=demo.status,
        current_score=f"{demo.total_runs}/{demo.wickets}",
        current_innings=demo.current_innings,
        overs=format_overs(demo.legal_balls),
        match_cycle=demo.match_cycle,
        simulator_running=simulator.is_running,
        simulator_paused=simulator.is_paused,
        simulator_interval_seconds=settings.simulator_interval_seconds,
        total_users=int(total_users),
        connected_ws_clients=ws_manager.total_clients(),
        total_deliveries=int(total_deliveries),
        total_predictions=int(total_predictions),
        scored_predictions=int(scored_predictions),
        chat_approved_count=int(chat_approved),
        chat_rejected_count=int(chat_rejected),
        gemini_configured=settings.is_gemini_configured,
        redis_configured=settings.is_redis_configured,
        redis_connected=pubsub_bridge.connected,
        health_status="ok",
        recent_users=recent_users,
        recent_chat=recent_chat,
    )

