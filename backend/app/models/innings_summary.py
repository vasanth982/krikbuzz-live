from datetime import datetime, timezone

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class InningsSummary(Base):
    __tablename__ = "innings_summaries"
    __table_args__ = (
        UniqueConstraint(
            "match_id",
            "match_cycle",
            "innings",
            name="uq_innings_summary_cycle",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    match_id: Mapped[str] = mapped_column(String(64), ForeignKey("matches.id", ondelete="CASCADE"), nullable=False, index=True)
    match_cycle: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    innings: Mapped[int] = mapped_column(Integer, nullable=False)
    highlights_json: Mapped[str] = mapped_column(Text, nullable=False)
    provider: Mapped[str] = mapped_column(String(24), nullable=False, default="fallback")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    match = relationship("Match", back_populates="innings_summaries")

