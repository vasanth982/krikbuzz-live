from typing import Any, Dict, List, Tuple

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.ball import Ball
from app.models.match import Match
from app.models.prediction import Prediction
from app.models.user import User

BUCKETS = ["0-5", "6-10", "11+"]
TIE_BREAK_RULE = (
    "Ranked by total_points DESC, exact_predictions DESC, "
    "accuracy DESC, username ASC, user_id ASC."
)


def runs_to_bucket(runs: int) -> str:
    if runs <= 5:
        return "0-5"
    if runs <= 10:
        return "6-10"
    return "11+"


def calculate_points(predicted_bucket: str, actual_runs: int) -> int:
    actual_bucket = runs_to_bucket(actual_runs)
    if predicted_bucket == actual_bucket:
        return 10
    p_idx = BUCKETS.index(predicted_bucket)
    a_idx = BUCKETS.index(actual_bucket)
    if abs(p_idx - a_idx) == 1:
        return 3
    return 0


def score_completed_over(
    db: Session,
    match: Match,
    innings: int,
    over_number: int,
) -> int:
    """
    Score all pending predictions for a completed over inside the caller's DB transaction.
    Returns number of predictions scored.
    """
    pending_preds = (
        db.query(Prediction)
        .filter(
            Prediction.match_id == match.id,
            Prediction.match_cycle == match.match_cycle,
            Prediction.innings == innings,
            Prediction.over_number == over_number,
            Prediction.status == "pending",
        )
        .all()
    )
    if not pending_preds:
        return 0

    over_runs = (
        db.query(func.coalesce(func.sum(Ball.total_runs), 0))
        .filter(
            Ball.match_id == match.id,
            Ball.match_cycle == match.match_cycle,
            Ball.innings == innings,
            Ball.over_number == over_number,
        )
        .scalar()
    )
    actual_runs = int(over_runs or 0)

    for pred in pending_preds:
        pred.actual_runs = actual_runs
        pred.points = calculate_points(pred.bucket, actual_runs)
        pred.status = "scored"

    db.flush()
    return len(pending_preds)


def get_leaderboard(db: Session, match_id: str) -> List[Dict[str, Any]]:
    rows = (
        db.query(
            User.id.label("user_id"),
            User.name.label("username"),
            func.coalesce(func.sum(Prediction.points), 0).label("total_points"),
            func.count(Prediction.id).label("total_predictions"),
        )
        .join(Prediction, Prediction.user_id == User.id)
        .filter(Prediction.match_id == match_id)
        .group_by(User.id, User.name)
        .all()
    )

    if not rows:
        return []

    # Exact & adjacent counts per user
    scored_preds = (
        db.query(Prediction)
        .filter(Prediction.match_id == match_id, Prediction.status == "scored")
        .all()
    )
    exact_map: Dict[int, int] = {}
    adj_map: Dict[int, int] = {}
    scored_count_map: Dict[int, int] = {}
    for p in scored_preds:
        scored_count_map[p.user_id] = scored_count_map.get(p.user_id, 0) + 1
        if p.points == 10:
            exact_map[p.user_id] = exact_map.get(p.user_id, 0) + 1
        elif p.points == 3:
            adj_map[p.user_id] = adj_map.get(p.user_id, 0) + 1

    entries: List[Dict[str, Any]] = []
    for row in rows:
        uid = int(row.user_id)
        total_preds = int(row.total_predictions)
        scored_count = scored_count_map.get(uid, 0)
        exact = exact_map.get(uid, 0)
        adjacent = adj_map.get(uid, 0)
        accuracy = round((exact / scored_count) * 100.0, 1) if scored_count > 0 else 0.0
        entries.append({
            "rank": 0,
            "user_id": uid,
            "username": row.username,
            "total_points": int(row.total_points or 0),
            "exact_predictions": exact,
            "adjacent_predictions": adjacent,
            "total_predictions": total_preds,
            "accuracy": accuracy,
        })

    entries.sort(
        key=lambda e: (
            -e["total_points"],
            -e["exact_predictions"],
            -e["accuracy"],
            e["username"].lower(),
            e["user_id"],
        )
    )
    for idx, entry in enumerate(entries, start=1):
        entry["rank"] = idx
    return entries


def get_user_prediction_stats(db: Session, user_id: int, match_id: str | None = None) -> Tuple[int, int, int, int, float]:
    query = db.query(Prediction).filter(Prediction.user_id == user_id)
    if match_id is not None:
        query = query.filter(Prediction.match_id == match_id)
    preds = query.all()
    total = len(preds)
    total_points = sum(p.points or 0 for p in preds)
    scored = [p for p in preds if p.status == "scored"]
    exact = sum(1 for p in scored if p.points == 10)
    adjacent = sum(1 for p in scored if p.points == 3)
    accuracy = round((exact / len(scored)) * 100.0, 1) if scored else 0.0
    return total_points, total, exact, adjacent, accuracy

