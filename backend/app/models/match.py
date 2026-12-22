from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Match(Base):
    __tablename__ = "matches"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, index=True)
    match_name: Mapped[str] = mapped_column(String(200), nullable=False)
    team_a: Mapped[str] = mapped_column(String(100), nullable=False)
    team_b: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="live")
    current_innings: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    batting_team: Mapped[str] = mapped_column(String(100), nullable=False)
    bowling_team: Mapped[str] = mapped_column(String(100), nullable=False)
    total_runs: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    wickets: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    legal_balls: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    overs_limit: Mapped[int] = mapped_column(Integer, nullable=False, default=20)
    target: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    first_innings_runs: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    first_innings_wickets: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    first_innings_legal_balls: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    result_text: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    match_cycle: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    balls = relationship("Ball", back_populates="match", cascade="all, delete-orphan")
    predictions = relationship("Prediction", back_populates="match", cascade="all, delete-orphan")
    chat_messages = relationship("ChatMessage", back_populates="match", cascade="all, delete-orphan")
    innings_summaries = relationship("InningsSummary", back_populates="match", cascade="all, delete-orphan")

