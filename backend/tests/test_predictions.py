from app.models.match import Match
from app.services.prediction_service import calculate_points
from app.services.scoring import apply_delivery_to_match


def test_prediction_bucket_scoring_math():
    assert calculate_points("0-5", 0) == 10
    assert calculate_points("0-5", 5) == 10
    assert calculate_points("0-5", 6) == 3
    assert calculate_points("0-5", 11) == 0

    assert calculate_points("6-10", 6) == 10
    assert calculate_points("6-10", 10) == 10
    assert calculate_points("6-10", 5) == 3
    assert calculate_points("6-10", 12) == 3

    assert calculate_points("11+", 11) == 10
    assert calculate_points("11+", 20) == 10
    assert calculate_points("11+", 8) == 3
    assert calculate_points("11+", 4) == 0


def test_prediction_lifecycle_duplicate_late_and_leaderboard(client, fan_auth, admin_auth, db_session_factory):
    headers_fan1 = {"Authorization": f"Bearer {fan_auth['token']}"}

    # Second fan
    fan2_res = client.post(
        "/api/auth/signup",
        json={"name": "Second Fan", "email": "fan2@example.com", "password": "password123"},
    )
    headers_fan2 = {"Authorization": f"Bearer {fan2_res.json()['token']}"}

    # Third fan
    fan3_res = client.post(
        "/api/auth/signup",
        json={"name": "Third Fan", "email": "fan3@example.com", "password": "password123"},
    )
    headers_fan3 = {"Authorization": f"Bearer {fan3_res.json()['token']}"}

    # Submit valid predictions for innings 1, over 1 (hasn't started yet)
    r1 = client.post("/api/matches/demo/predictions", json={"innings": 1, "over": 1, "bucket": "6-10"}, headers=headers_fan1)
    assert r1.status_code == 201

    # Duplicate rejected
    dup = client.post("/api/matches/demo/predictions", json={"innings": 1, "over": 1, "bucket": "0-5"}, headers=headers_fan1)
    assert dup.status_code == 409

    r2 = client.post("/api/matches/demo/predictions", json={"innings": 1, "over": 1, "bucket": "11+"}, headers=headers_fan2)
    assert r2.status_code == 201
    r3 = client.post("/api/matches/demo/predictions", json={"innings": 1, "over": 1, "bucket": "0-5"}, headers=headers_fan3)
    assert r3.status_code == 201

    # Now bowl over 1 with exact total = 8 runs (6-10 exact for fan1, adjacent for fan2 & fan3)
    with db_session_factory() as db:
        match = db.query(Match).filter(Match.id == "demo").first()
        runs = [1, 1, 2, 0, 4, 0]  # total 8
        for idx, r in enumerate(runs):
            apply_delivery_to_match(db, match, "Arjun Sharma", "Zaid Khan", r, 0, None, True, False, None, f"Ball {idx+1}")
        db.commit()

        from app.services.prediction_service import score_completed_over
        scored = score_completed_over(db, match, 1, 1)
        db.commit()
        assert scored == 3

    # Late submission for over 1 must be rejected!
    late = client.post("/api/matches/demo/predictions", json={"innings": 1, "over": 1, "bucket": "6-10"}, headers=headers_fan1)
    assert late.status_code == 409

    # Leaderboard reflects exact=10 for fan1, adjacent=3 for fan2 & fan3
    lb_res = client.get("/api/matches/demo/leaderboard")
    assert lb_res.status_code == 200
    lb = lb_res.json()["leaderboard"]
    assert lb[0]["username"] == "Test Fan"
    assert lb[0]["total_points"] == 10
    assert lb[0]["exact_predictions"] == 1
    assert lb[0]["accuracy"] == 100.0
    assert lb[1]["total_points"] == 3
    assert lb[2]["total_points"] == 3

