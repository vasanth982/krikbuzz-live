import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func

from app.core.config import get_settings
from app.core.permissions import ROLE_ADMIN
from app.core.security import hash_password
from app.database import db_session, init_db
from app.models.user import User
from app.routers import admin, ask, auth, chat, health, leaderboard, matches, predictions
from app.services.pubsub import pubsub_bridge
from app.services.simulator import ensure_demo_match, simulator
from app.websocket.manager import ws_manager
from app.websocket.routes import router as ws_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


def _seed_admin_if_configured() -> None:
    settings = get_settings()
    if not settings.admin_email or not settings.admin_password:
        return
    email = settings.admin_email.strip().lower()
    with db_session() as db:
        existing = db.query(User).filter(func.lower(User.email) == email).first()
        if existing is None:
            admin_user = User(
                name=settings.admin_name.strip() or "Match Admin",
                email=email,
                hashed_password=hash_password(settings.admin_password),
                role=ROLE_ADMIN,
            )
            db.add(admin_user)
            db.commit()
            logger.info("Seeded initial admin user: %s", email)
        elif existing.role != ROLE_ADMIN:
            existing.role = ROLE_ADMIN
            db.commit()
            logger.info("Promoted configured admin user: %s", email)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    init_db()
    with db_session() as db:
        ensure_demo_match(db)
    _seed_admin_if_configured()

    await pubsub_bridge.start(ws_manager.broadcast_local)

    if settings.simulator_enabled:
        await simulator.start()

    try:
        yield
    finally:
        await simulator.stop()
        await pubsub_bridge.stop()


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Krikbuzz Live API",
        description="Real-Time Cricket Match Centre with Grounded AI Commentary & Predictions",
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router)
    app.include_router(auth.router)
    app.include_router(matches.router)
    app.include_router(predictions.router)
    app.include_router(leaderboard.router)
    app.include_router(chat.router)
    app.include_router(ask.router)
    app.include_router(admin.router)
    app.include_router(ws_router)

    return app


app = create_app()

