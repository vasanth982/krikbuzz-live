from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models.match import Match
from app.models.prediction import Prediction
from app.models.user import User
from app.schemas.prediction import (
    PredictionListResponse,
    PredictionOut,
    PredictionRequest,
)
from app.services.prediction_service import get_user_prediction_stats
from app.services.scoring import get_open_over_for_prediction, is_over_started

router = APIRouter(prefix="/api/matches", tags=["predictions"])


@router.post("/{match_id}/predictions", response_model=PredictionOut, status_code=status.HTTP_201_CREATED)
def submit_prediction(
    match_id: str,
    payload: PredictionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    match = db.query(Match).filter(Match.id == match_id).first()
    if match is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Match '{match_id}' not found.",
        )

    if payload.innings not in (1, 2):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Innings must be 1 or 2.",
        )

    if payload.over < 1 or payload.over > match.overs_limit:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Over must be between 1 and {match.overs_limit}.",
        )

    if is_over_started(db, match, payload.innings, payload.over):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Predictions are locked for innings {payload.innings}, over {payload.over} (already started or completed).",
        )

    existing = (
        db.query(Prediction)
        .filter(
            Prediction.user_id == current_user.id,
            Prediction.match_id == match_id,
            Prediction.match_cycle == match.match_cycle,
            Prediction.innings == payload.innings,
            Prediction.over_number == payload.over,
        )
        .first()
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You have already submitted a prediction for this innings and over in the current match cycle.",
        )

    prediction = Prediction(
        user_id=current_user.id,
        match_id=match_id,
        match_cycle=match.match_cycle,
        innings=payload.innings,
        over_number=payload.over,
        bucket=payload.bucket,
        status="pending",
    )
    db.add(prediction)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You have already submitted a prediction for this innings and over in the current match cycle.",
        )
    db.refresh(prediction)
    return PredictionOut.model_validate(prediction)


@router.get("/{match_id}/predictions", response_model=PredictionListResponse)
def list_user_predictions(
    match_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    match = db.query(Match).filter(Match.id == match_id).first()
    if match is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Match '{match_id}' not found.",
        )

    preds = (
        db.query(Prediction)
        .filter(Prediction.match_id == match_id, Prediction.user_id == current_user.id)
        .order_by(Prediction.created_at.desc())
        .all()
    )
    total_points, total_preds, exact, adjacent, accuracy = get_user_prediction_stats(
        db, current_user.id, match_id=match_id
    )
    open_from = get_open_over_for_prediction(db, match)
    current_over = (match.legal_balls // 6) + 1

    return PredictionListResponse(
        predictions=[PredictionOut.model_validate(p) for p in preds],
        current_cycle=match.match_cycle,
        current_innings=match.current_innings,
        current_over=min(current_over, match.overs_limit),
        open_from_over=open_from,
        total_points=total_points,
        exact_predictions=exact,
        adjacent_predictions=adjacent,
        total_predictions=total_preds,
        accuracy=accuracy,
    )

