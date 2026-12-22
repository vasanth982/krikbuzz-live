from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.match import Match
from app.schemas.ai import AskRequest, AskResponse
from app.services.ai_service import answer_match_question
from app.services.match_facts import gather_match_facts

router = APIRouter(prefix="/api/matches", tags=["ai"])


@router.post("/{match_id}/ask", response_model=AskResponse)
async def ask_the_match(
    match_id: str,
    payload: AskRequest,
    db: Session = Depends(get_db),
):
    match = db.query(Match).filter(Match.id == match_id).first()
    if match is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Match '{match_id}' not found.",
        )

    facts = gather_match_facts(db, match)
    result = await answer_match_question(payload.question, facts)
    return AskResponse(**result)

