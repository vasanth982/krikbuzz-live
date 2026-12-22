from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_admin
from app.models.ball import Ball
from app.models.match import Match
from app.models.user import User
from app.schemas.match import BallOut, BallsResponse, MatchListResponse, MatchOut, SimulateRequest
from app.services.scoring import serialize_match_state
from app.services.simulator import ensure_demo_match, simulator

router = APIRouter(prefix="/api/matches", tags=["matches"])


@router.get("", response_model=MatchListResponse)
def list_matches(db: Session = Depends(get_db)):
    ensure_demo_match(db)
    matches = db.query(Match).order_by(Match.created_at.asc()).all()
    serialized = [
        MatchOut(**serialize_match_state(
            db,
            m,
            simulator_running=simulator.is_running,
            simulator_paused=simulator.is_paused,
        ))
        for m in matches
    ]
    return MatchListResponse(matches=serialized)


@router.get("/{match_id}", response_model=MatchOut)
def get_match(match_id: str, db: Session = Depends(get_db)):
    match = db.query(Match).filter(Match.id == match_id).first()
    if match is None:
        if match_id == "demo":
            match = ensure_demo_match(db)
        else:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Match '{match_id}' not found.",
            )
    return MatchOut(**serialize_match_state(
        db,
        match,
        simulator_running=simulator.is_running,
        simulator_paused=simulator.is_paused,
    ))


@router.get("/{match_id}/balls", response_model=BallsResponse)
def get_match_balls(
    match_id: str,
    since: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    match = db.query(Match).filter(Match.id == match_id).first()
    if match is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Match '{match_id}' not found.",
        )
    balls = (
        db.query(Ball)
        .filter(Ball.match_id == match_id, Ball.seq > since)
        .order_by(Ball.seq.asc())
        .all()
    )
    return BallsResponse(balls=[BallOut.model_validate(b) for b in balls])


@router.post("/{match_id}/simulate")
async def trigger_simulation(
    match_id: str,
    payload: SimulateRequest = SimulateRequest(),
    _admin: User = Depends(get_current_admin),
    db: Session = Depends(get_db),
):
    match = db.query(Match).filter(Match.id == match_id).first()
    if match is None:
        if match_id == "demo":
            match = ensure_demo_match(db)
        else:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Match '{match_id}' not found.",
            )

    action = payload.action.lower().strip()
    if action == "pause":
        simulator.pause()
        state = serialize_match_state(db, match, simulator.is_running, simulator.is_paused)
        return {"action": "pause", "match": state}

    if action == "resume":
        simulator.resume()
        if not simulator.is_running:
            await simulator.start()
        state = serialize_match_state(db, match, simulator.is_running, simulator.is_paused)
        return {"action": "resume", "match": state}

    if action == "start":
        simulator.resume()
        await simulator.start()  # Safe: never creates duplicate simulator task
        state = serialize_match_state(db, match, simulator.is_running, simulator.is_paused)
        return {"action": "start", "match": state}

    if action == "reset":
        state = await simulator.reset_cycle(match_id)
        return {"action": "reset", "match": state}

    if action == "step":
        state = None
        for _ in range(payload.count):
            state = await simulator.step_match(match_id)
        return {"action": "step", "steps": payload.count, "match": state}

    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Invalid simulation action. Use: step, start, pause, resume, reset.",
    )

