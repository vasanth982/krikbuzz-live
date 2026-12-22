from app.models.match import Match
from app.services.ai_service import build_fallback_commentary
from app.services.scoring import apply_delivery_to_match


def test_commentary_fallback_is_grounded():
    text = build_fallback_commentary(
        {
            "over_number": 4,
            "ball_number": 2,
            "batter": "Arjun Sharma",
            "bowler": "Zaid Khan",
            "batter_runs": 4,
            "extras": 0,
            "extra_type": None,
            "wicket": False,
            "wicket_type": None,
        },
        "28/1",
    )
    assert "3.2" in text
    assert "FOUR" in text
    assert "Arjun Sharma" in text
    assert "28/1" in text


def test_ask_the_match_grounded_and_unknown_refusal(client, db_session_factory):
    with db_session_factory() as db:
        match = db.query(Match).filter(Match.id == "demo").first()
        apply_delivery_to_match(db, match, "Arjun Sharma", "Zaid Khan", 6, 0, None, True, False, None, "Six!")
        apply_delivery_to_match(db, match, "Arjun Sharma", "Zaid Khan", 4, 0, None, True, False, None, "Four!")
        apply_delivery_to_match(db, match, "Arjun Sharma", "Zaid Khan", 0, 0, None, True, True, "caught", "Out!")
        db.commit()

    # Grounded top scorer question
    top_res = client.post("/api/matches/demo/ask", json={"question": "Who is the top scorer?"})
    assert top_res.status_code == 200
    body = top_res.json()
    assert body["grounded"] is True
    assert "Arjun Sharma" in body["answer"]
    assert "10" in body["answer"]

    # Grounded wickets question
    wkt_res = client.post("/api/matches/demo/ask", json={"question": "How many wickets have fallen?"})
    assert wkt_res.status_code == 200
    assert "1 wicket" in wkt_res.json()["answer"]

    # Unknown / out-of-scope question must honestly refuse
    unknown_res = client.post("/api/matches/demo/ask", json={"question": "What is the weather in London tomorrow?"})
    assert unknown_res.status_code == 200
    assert unknown_res.json()["grounded"] is False
    assert "cannot answer" in unknown_res.json()["answer"].lower()


async def test_gemini_failure_graceful_fallback_and_ungrounded_guard(monkeypatch):
    from app.core import config
    from app.services import ai_service, moderation_service

    settings = config.get_settings()
    monkeypatch.setattr(settings, "gemini_api_key", "fake-test-key")

    called = {"count": 0}

    async def failing_gemini(_prompt: str, timeout_seconds: float = 8.0):
        called["count"] += 1
        return None  # Simulates timeout/exception handled inside _call_gemini_text

    monkeypatch.setattr(ai_service, "_call_gemini_text", failing_gemini)

    # 1. Commentary falls back without crashing
    text, provider = await ai_service.generate_ball_commentary(
        {
            "over_number": 1,
            "ball_number": 1,
            "batter": "Arjun Sharma",
            "bowler": "Zaid Khan",
            "batter_runs": 6,
            "extras": 0,
            "total_runs": 6,
            "extra_type": None,
            "wicket": False,
            "wicket_type": None,
        },
        "6/0",
    )
    assert provider == "fallback"
    assert "SIX" in text

    # 2. Grounded Ask falls back cleanly when Gemini fails
    ans_res = await ai_service.answer_match_question(
        "What is the score?",
        {
            "match_name": "Demo",
            "status": "live",
            "current_innings": 1,
            "batting_team": "Mumbai Mavericks",
            "bowling_team": "Bangalore Blazers",
            "total_runs": 6,
            "wickets": 0,
            "legal_balls": 1,
            "overs": "0.1",
            "overs_limit": 20,
            "run_rate": 36.0,
            "target": None,
            "runs_required": None,
            "balls_remaining": None,
            "required_run_rate": None,
            "extras_total": 0,
            "total_balls_in_cycle": 1,
            "current_innings_balls_count": 1,
            "current_batters": [],
            "current_bowler": None,
            "top_scorer_current_innings": None,
            "top_scorer_overall": None,
            "top_bowler": None,
            "previous_over": None,
            "last_wicket": None,
            "batters_map": {},
            "bowlers_map": {},
            "result_text": None,
        },
    )
    assert ans_res["provider"] == "fallback"
    assert ans_res["grounded"] is True
    assert "6/0" in ans_res["answer"]

    # 3. Out-of-scope / ungrounded question MUST NOT even call Gemini
    before = called["count"]
    out_of_scope = await ai_service.answer_match_question(
        "What is the weather in London tomorrow?",
        {
            "current_innings_balls_count": 1,
            "total_balls_in_cycle": 1,
            "batters_map": {},
            "bowlers_map": {},
        },
    )
    assert out_of_scope["grounded"] is False
    assert called["count"] == before

    # 4. Moderation stays up when Gemini fails
    ok, reason, prov = await moderation_service.moderate_message("Great bowling!")
    assert ok is True and reason == "approved" and prov == "local"


def test_prediction_auth_required_and_password_hashed(client, db_session_factory):
    from app.models.user import User

    # Unauthenticated predictions blocked
    assert client.post("/api/matches/demo/predictions", json={"innings": 1, "over": 1, "bucket": "0-5"}).status_code == 401
    assert client.get("/api/matches/demo/predictions").status_code == 401

    # Password stored securely with bcrypt hash (never plaintext)
    plain = "SuperSecretPass99!"
    res = client.post("/api/auth/signup", json={"name": "Secure Fan", "email": "secure@example.com", "password": plain})
    assert res.status_code == 201
    assert "password" not in res.json()["user"]
    assert "hashed_password" not in res.json()["user"]

    with db_session_factory() as db:
        u = db.query(User).filter(User.email == "secure@example.com").first()
        assert u is not None
        assert u.hashed_password != plain
        assert u.hashed_password.startswith("$2")

