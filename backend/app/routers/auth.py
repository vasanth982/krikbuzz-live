from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.permissions import ROLE_FAN
from app.core.security import create_access_token, hash_password, verify_password
from app.database import get_db
from app.dependencies import get_current_user
from app.models.chat import ChatMessage
from app.models.prediction import Prediction
from app.models.user import User
from app.schemas.auth import AuthResponse, LoginRequest, SignupRequest, UserOut, UserProfileOut
from app.services.prediction_service import get_user_prediction_stats

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/signup", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def signup(payload: SignupRequest, db: Session = Depends(get_db)):
    existing = db.query(User).filter(func.lower(User.email) == payload.email.lower()).first()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    # Public signup ALWAYS creates fan role regardless of any extra fields sent.
    user = User(
        name=payload.name,
        email=payload.email.lower(),
        hashed_password=hash_password(payload.password),
        role=ROLE_FAN,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(user_id=user.id, email=user.email, role=user.role)
    return AuthResponse(token=token, user=UserOut.model_validate(user))


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(func.lower(User.email) == payload.email.lower()).first()
    if user is None or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    token = create_access_token(user_id=user.id, email=user.email, role=user.role)
    return AuthResponse(token=token, user=UserOut.model_validate(user))


@router.get("/me", response_model=UserProfileOut)
def get_profile(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    total_points, total_preds, exact, adjacent, accuracy = get_user_prediction_stats(
        db, current_user.id
    )
    messages_sent = (
        db.query(func.count(ChatMessage.id))
        .filter(
            ChatMessage.user_id == current_user.id,
            ChatMessage.moderation_status == "approved",
        )
        .scalar()
        or 0
    )
    pred_matches = {
        r[0]
        for r in db.query(Prediction.match_id)
        .filter(Prediction.user_id == current_user.id)
        .distinct()
        .all()
    }
    chat_matches = {
        r[0]
        for r in db.query(ChatMessage.match_id)
        .filter(ChatMessage.user_id == current_user.id)
        .distinct()
        .all()
    }

    return UserProfileOut(
        id=current_user.id,
        name=current_user.name,
        email=current_user.email,
        role=current_user.role,
        created_at=current_user.created_at,
        total_points=total_points,
        total_predictions=total_preds,
        exact_predictions=exact,
        adjacent_predictions=adjacent,
        accuracy=accuracy,
        messages_sent=int(messages_sent),
        matches_participated=len(pred_matches | chat_matches),
    )

