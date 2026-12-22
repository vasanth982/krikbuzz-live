from contextlib import contextmanager
from typing import Generator

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings


class Base(DeclarativeBase):
    pass


def _normalize_database_url(url: str) -> str:
    # Render / Heroku sometimes supply postgres:// instead of postgresql://
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql://", 1)
    return url


def _build_engine(database_url: str):
    url = _normalize_database_url(database_url)
    connect_args = {}
    engine_kwargs = {"pool_pre_ping": True}

    if url.startswith("sqlite"):
        connect_args = {"check_same_thread": False, "timeout": 30}
    else:
        engine_kwargs.update({"pool_size": 10, "max_overflow": 20})

    eng = create_engine(url, connect_args=connect_args, **engine_kwargs)

    if url.startswith("sqlite"):
        @event.listens_for(eng, "connect")
        def _set_sqlite_pragma(dbapi_conn, _connection_record):
            cursor = dbapi_conn.cursor()
            cursor.execute("PRAGMA journal_mode=WAL;")
            cursor.execute("PRAGMA foreign_keys=ON;")
            cursor.execute("PRAGMA busy_timeout=30000;")
            cursor.close()

    return eng


settings = get_settings()
engine = _build_engine(settings.database_url)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def configure_database(database_url: str) -> None:
    """Reconfigure engine and SessionLocal (used by automated tests)."""
    global engine, SessionLocal
    engine.dispose()
    engine = _build_engine(database_url)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def _migrate_predictions_match_cycle(eng) -> None:
    """
    Idempotent schema migration for pre-existing databases whose `predictions` table
    predates `match_cycle` and the cycle-scoped uniqueness constraint.
    """
    inspector = inspect(eng)
    if "predictions" not in inspector.get_table_names():
        return

    columns = {col["name"] for col in inspector.get_columns("predictions")}
    uqs = {uq.get("name") for uq in inspector.get_unique_constraints("predictions")}
    has_new_uq = "uq_prediction_user_match_cycle_innings_over" in uqs

    if "match_cycle" in columns and has_new_uq:
        return

    dialect = eng.dialect.name
    with eng.begin() as conn:
        if dialect == "sqlite":
            # SQLite cannot alter UNIQUE constraints in place; rebuild safely preserving rows.
            conn.execute(text("PRAGMA foreign_keys=OFF;"))
            try:
                conn.execute(text("""
                    CREATE TABLE predictions_new (
                        id INTEGER NOT NULL PRIMARY KEY,
                        user_id INTEGER NOT NULL,
                        match_id VARCHAR(64) NOT NULL,
                        match_cycle INTEGER NOT NULL DEFAULT 1,
                        innings INTEGER NOT NULL,
                        over_number INTEGER NOT NULL,
                        bucket VARCHAR(16) NOT NULL,
                        actual_runs INTEGER,
                        points INTEGER,
                        status VARCHAR(20) NOT NULL DEFAULT 'pending',
                        created_at DATETIME NOT NULL,
                        CONSTRAINT uq_prediction_user_match_cycle_innings_over
                            UNIQUE (user_id, match_id, match_cycle, innings, over_number),
                        FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE,
                        FOREIGN KEY(match_id) REFERENCES matches (id) ON DELETE CASCADE
                    );
                """))
                if "match_cycle" in columns:
                    conn.execute(text("""
                        INSERT INTO predictions_new
                            (id, user_id, match_id, match_cycle, innings, over_number, bucket, actual_runs, points, status, created_at)
                        SELECT
                            id, user_id, match_id, COALESCE(match_cycle, 1), innings, over_number, bucket, actual_runs, points, status, created_at
                        FROM predictions;
                    """))
                else:
                    conn.execute(text("""
                        INSERT INTO predictions_new
                            (id, user_id, match_id, match_cycle, innings, over_number, bucket, actual_runs, points, status, created_at)
                        SELECT
                            id, user_id, match_id, 1, innings, over_number, bucket, actual_runs, points, status, created_at
                        FROM predictions;
                    """))
                conn.execute(text("DROP TABLE predictions;"))
                conn.execute(text("ALTER TABLE predictions_new RENAME TO predictions;"))
                conn.execute(text("CREATE INDEX IF NOT EXISTS ix_predictions_id ON predictions (id);"))
                conn.execute(text("CREATE INDEX IF NOT EXISTS ix_predictions_user_id ON predictions (user_id);"))
                conn.execute(text("CREATE INDEX IF NOT EXISTS ix_predictions_match_id ON predictions (match_id);"))
                conn.execute(text("CREATE INDEX IF NOT EXISTS ix_predictions_match_cycle ON predictions (match_cycle);"))
                conn.execute(text("CREATE INDEX IF NOT EXISTS ix_predictions_innings ON predictions (innings);"))
                conn.execute(text("CREATE INDEX IF NOT EXISTS ix_predictions_over_number ON predictions (over_number);"))
            finally:
                conn.execute(text("PRAGMA foreign_keys=ON;"))
        else:
            if "match_cycle" not in columns:
                conn.execute(text(
                    "ALTER TABLE predictions ADD COLUMN match_cycle INTEGER NOT NULL DEFAULT 1;"
                ))
            conn.execute(text(
                "CREATE INDEX IF NOT EXISTS ix_predictions_match_cycle ON predictions (match_cycle);"
            ))
            if "uq_prediction_user_match_innings_over" in uqs:
                conn.execute(text(
                    "ALTER TABLE predictions DROP CONSTRAINT uq_prediction_user_match_innings_over;"
                ))
            if not has_new_uq:
                conn.execute(text(
                    "ALTER TABLE predictions ADD CONSTRAINT uq_prediction_user_match_cycle_innings_over "
                    "UNIQUE (user_id, match_id, match_cycle, innings, over_number);"
                ))


def init_db() -> None:
    # Import all models so metadata is populated before create_all
    import app.models  # noqa: F401
    Base.metadata.create_all(bind=engine)
    _migrate_predictions_match_cycle(engine)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def db_session() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()

