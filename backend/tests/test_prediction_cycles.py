from pathlib import Path

import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.database import _migrate_predictions_match_cycle
from app.models.ball import Ball
from app.models.match import Match
from app.models.prediction import Prediction
from app.services.prediction_service import score_completed_over
from app.services.scoring import apply_delivery_to_match


def test_predictions_allow_same_over_across_match_cycles_and_isolate_scoring(
    client, fan_auth, admin_auth, db_session_factory
):
    fan_headers = {"Authorization": f"Bearer {fan_auth['token']}"}
    admin_headers = {"Authorization": f"Bearer {admin_auth['token']}"}

    # --- Cycle 1 ---
    # Predict over 1 (bucket 6-10) and over 2 (bucket 11+, left pending when cycle resets)
    c1_o1 = client.post(
        "/api/matches/demo/predictions",
        json={"innings": 1, "over": 1, "bucket": "6-10"},
        headers=fan_headers,
    )
    assert c1_o1.status_code == 201
    assert c1_o1.json()["match_cycle"] == 1

    c1_o2 = client.post(
        "/api/matches/demo/predictions",
        json={"innings": 1, "over": 2, "bucket": "11+"},
        headers=fan_headers,
    )
    assert c1_o2.status_code == 201
    assert c1_o2.json()["match_cycle"] == 1

    # Duplicate in cycle 1 must be rejected
    dup_c1 = client.post(
        "/api/matches/demo/predictions",
        json={"innings": 1, "over": 1, "bucket": "0-5"},
        headers=fan_headers,
    )
    assert dup_c1.status_code == 409

    # Complete cycle 1 over 1 with 8 runs (exact match -> 10 pts)
    with db_session_factory() as db:
        match = db.query(Match).filter(Match.id == "demo").first()
        for r in [1, 1, 2, 0, 4, 0]:
            apply_delivery_to_match(db, match, "Arjun Sharma", "Zaid Khan", r, 0, None, True, False, None, "run")
        db.commit()
        assert score_completed_over(db, match, 1, 1) == 1
        db.commit()
        cycle1_max_seq = db.query(Ball.seq).order_by(Ball.seq.desc()).first()[0]
        assert cycle1_max_seq == 6

    # Reset match to cycle 2 (admin action) while cycle 1 over 2 is STILL pending
    reset_res = client.post(
        "/api/matches/demo/simulate",
        json={"action": "reset"},
        headers=admin_headers,
    )
    assert reset_res.status_code == 200
    assert reset_res.json()["match"]["match_cycle"] == 2
    assert reset_res.json()["match"]["total_runs"] == 0
    assert reset_res.json()["match"]["legal_balls"] == 0

    # --- Cycle 2 ---
    # Same user can now predict Innings 1 Over 1 again in cycle 2!
    c2_o1 = client.post(
        "/api/matches/demo/predictions",
        json={"innings": 1, "over": 1, "bucket": "0-5"},
        headers=fan_headers,
    )
    assert c2_o1.status_code == 201
    assert c2_o1.json()["match_cycle"] == 2

    # Duplicate inside cycle 2 must still be rejected
    dup_c2 = client.post(
        "/api/matches/demo/predictions",
        json={"innings": 1, "over": 1, "bucket": "11+"},
        headers=fan_headers,
    )
    assert dup_c2.status_code == 409

    # Bowl cycle 2 over 1 (3 runs -> exact 10 pts for 0-5) AND cycle 2 over 2 (12 runs)
    with db_session_factory() as db:
        match = db.query(Match).filter(Match.id == "demo").first()
        assert match.match_cycle == 2
        for r in [0, 1, 0, 1, 0, 1]:  # over 1 = 3 runs
            apply_delivery_to_match(db, match, "Arjun Sharma", "Zaid Khan", r, 0, None, True, False, None, "run")
        db.commit()
        assert score_completed_over(db, match, 1, 1) == 1
        db.commit()

        for r in [2, 2, 2, 2, 2, 2]:  # over 2 = 12 runs
            apply_delivery_to_match(db, match, "Arjun Sharma", "Zaid Khan", r, 0, None, True, False, None, "run")
        db.commit()
        # Cycle 1 over 2 pending prediction MUST NOT be scored against cycle 2 over 2!
        assert score_completed_over(db, match, 1, 2) == 0
        db.commit()

        # Verify permanent strictly increasing ball seq across cycles (1..18)
        all_seqs = [row[0] for row in db.query(Ball.seq).order_by(Ball.seq.asc()).all()]
        assert all_seqs == list(range(1, 19))

        # Verify cycle 1 over 2 remains untouched (pending, points=None)
        c1_o2_row = db.query(Prediction).filter(Prediction.id == c1_o2.json()["id"]).first()
        assert c1_o2_row.status == "pending"
        assert c1_o2_row.points is None
        assert c1_o2_row.actual_runs is None

    # Verify history API returns current_cycle=2 and total_points=20 (10 from cycle 1 + 10 from cycle 2)
    hist = client.get("/api/matches/demo/predictions", headers=fan_headers)
    assert hist.status_code == 200
    body = hist.json()
    assert body["current_cycle"] == 2
    assert body["total_points"] == 20
    assert body["exact_predictions"] == 2
    assert body["total_predictions"] == 3


def test_legacy_predictions_table_migration_sqlite(tmp_path: Path):
    """Ensure existing pre-cycle SQLite DBs migrate safely without losing predictions."""
    db_file = tmp_path / "legacy.db"
    eng = create_engine(f"sqlite:///{db_file.as_posix()}")

    with eng.begin() as conn:
        conn.execute(text("CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT, email TEXT UNIQUE, hashed_password TEXT, role TEXT, created_at DATETIME);"))
        conn.execute(text("CREATE TABLE matches (id VARCHAR(64) PRIMARY KEY, match_name TEXT, team_a TEXT, team_b TEXT, status TEXT, current_innings INTEGER, batting_team TEXT, bowling_team TEXT, total_runs INTEGER, wickets INTEGER, legal_balls INTEGER, overs_limit INTEGER, target INTEGER, first_innings_runs INTEGER, first_innings_wickets INTEGER, first_innings_legal_balls INTEGER, result_text TEXT, match_cycle INTEGER, created_at DATETIME, updated_at DATETIME);"))
        conn.execute(text("""
            CREATE TABLE predictions (
                id INTEGER PRIMARY KEY,
                user_id INTEGER NOT NULL,
                match_id VARCHAR(64) NOT NULL,
                innings INTEGER NOT NULL,
                over_number INTEGER NOT NULL,
                bucket VARCHAR(16) NOT NULL,
                actual_runs INTEGER,
                points INTEGER,
                status VARCHAR(20) NOT NULL DEFAULT 'pending',
                created_at DATETIME NOT NULL,
                CONSTRAINT uq_prediction_user_match_innings_over UNIQUE (user_id, match_id, innings, over_number),
                FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY(match_id) REFERENCES matches(id) ON DELETE CASCADE
            );
        """))
        conn.execute(text("INSERT INTO users VALUES (1, 'Fan', 'fan@example.com', 'hash', 'fan', '2026-01-01 00:00:00');"))
        conn.execute(text("INSERT INTO matches VALUES ('demo', 'Demo', 'A', 'B', 'live', 1, 'A', 'B', 0, 0, 0, 20, NULL, NULL, NULL, NULL, NULL, 1, '2026-01-01 00:00:00', '2026-01-01 00:00:00');"))
        conn.execute(text("INSERT INTO predictions VALUES (1, 1, 'demo', 1, 3, '6-10', 8, 10, 'scored', '2026-01-01 00:00:00');"))

    # Run idempotent migration twice
    _migrate_predictions_match_cycle(eng)
    _migrate_predictions_match_cycle(eng)

    inspector = inspect(eng)
    cols = {c["name"] for c in inspector.get_columns("predictions")}
    assert "match_cycle" in cols
    uq_names = {u["name"] for u in inspector.get_unique_constraints("predictions")}
    assert "uq_prediction_user_match_cycle_innings_over" in uq_names

    Session = sessionmaker(bind=eng)
    with Session() as db:
        rows = db.execute(text("SELECT id, match_cycle, bucket, points FROM predictions")).fetchall()
        assert rows == [(1, 1, "6-10", 10)]

        # Inserting same user/match/innings/over in cycle 2 must succeed
        db.execute(text(
            "INSERT INTO predictions (user_id, match_id, match_cycle, innings, over_number, bucket, status, created_at) "
            "VALUES (1, 'demo', 2, 1, 3, '0-5', 'pending', '2026-01-02 00:00:00')"
        ))
        db.commit()

        # Inserting duplicate in cycle 2 must fail with IntegrityError
        with pytest.raises(IntegrityError):
            db.execute(text(
                "INSERT INTO predictions (user_id, match_id, match_cycle, innings, over_number, bucket, status, created_at) "
                "VALUES (1, 'demo', 2, 1, 3, '11+', 'pending', '2026-01-02 00:00:01')"
            ))
            db.commit()
    eng.dispose()

