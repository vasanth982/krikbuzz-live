from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.match import Match
from app.schemas.prediction import LeaderboardEntry, LeaderboardResponse
from app.services.prediction_service import TIE_BREAK_RULE, get_leaderboard

router = APIRouter(prefix="/api/matches", tags=["leaderboard"])


@router.get("/{match_id}/leaderboard", response_model=LeaderboardResponse)
def match_leaderboard(match_id: str, db: Session = Depends(get_db)):
    match = db.query(Match).filter(Match.id == match_id).first()
    if match is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Match '{match_id}' not found.",
        )

    entries = get_leaderboard(db, match_id)
    return LeaderboardResponse(
        match_id=match_id,
        tie_break_rule=TIE_BREAK_RULE,
        leaderboard=[LeaderboardEntry(**e) for e in entries],
    )

