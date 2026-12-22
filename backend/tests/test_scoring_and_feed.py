from app.models.match import Match
from app.services.scoring import (
    apply_delivery_to_match,
    calculate_run_rate,
    format_overs,
)


def test_cricket_scoring_rules_extras_and_wickets(db_session_factory, client):
    with db_session_factory() as db:
        match = db.query(Match).filter(Match.id == "demo").first()

        # Ball 1: legal 4
        b1 = apply_delivery_to_match(db, match, "Arjun Sharma", "Zaid Khan", 4, 0, None, True, False, None, "Four")
        # Ball 2: wide (illegal! +1 extra, does NOT advance legal_balls)
        b2 = apply_delivery_to_match(db, match, "Arjun Sharma", "Zaid Khan", 0, 1, "wide", False, False, None, "Wide")
        # Ball 3: no-ball with 2 batter runs (illegal! +1 extra +2 bat = 3 total)
        b3 = apply_delivery_to_match(db, match, "Arjun Sharma", "Zaid Khan", 2, 1, "no_ball", False, False, None, "No ball")
        # Ball 4: leg bye (legal! +2 extras)
        b4 = apply_delivery_to_match(db, match, "Arjun Sharma", "Zaid Khan", 0, 2, "leg_bye", True, False, None, "Leg bye")
        # Ball 5: wicket (legal!)
        b5 = apply_delivery_to_match(db, match, "Arjun Sharma", "Zaid Khan", 0, 0, None, True, True, "bowled", "Wicket")
        db.commit()

        assert [b1.seq, b2.seq, b3.seq, b4.seq, b5.seq] == [1, 2, 3, 4, 5]
        assert match.legal_balls == 3
        assert format_overs(match.legal_balls) == "0.3"
        assert match.total_runs == 4 + 1 + 3 + 2 + 0  # 10
        assert match.wickets == 1
        assert calculate_run_rate(match.total_runs, match.legal_balls) == 20.0

    # Verify required API contracts
    matches_res = client.get("/api/matches")
    assert matches_res.status_code == 200
    assert any(m["id"] == "demo" for m in matches_res.json()["matches"])

    match_res = client.get("/api/matches/demo")
    assert match_res.status_code == 200
    m = match_res.json()
    assert m["total_runs"] == 10
    assert m["wickets"] == 1
    assert m["overs"] == "0.3"
    assert m["extras_total"] == 4
    assert m["run_rate"] == 20.0

    # Replay balls since seq=2 -> must return seq 3, 4, 5 in order
    balls_res = client.get("/api/matches/demo/balls?since=2")
    assert balls_res.status_code == 200
    balls = balls_res.json()["balls"]
    assert [b["seq"] for b in balls] == [3, 4, 5]


def test_strike_rotation_bowler_charges_and_rrr(db_session_factory):
    from app.services.scoring import (
        calculate_required_run_rate,
        compute_crease_and_scorecards,
        get_current_innings_balls,
    )

    with db_session_factory() as db:
        match = db.query(Match).filter(Match.id == "demo").first()

        # 1. Single by Arjun -> rotates strike to Kabir
        apply_delivery_to_match(db, match, "Arjun Sharma", "Zaid Khan", 1, 0, None, True, False, None, "1")
        # 2. Wide + 1 extra (2 extras total) -> odd running run rotates back to Arjun; illegal ball!
        apply_delivery_to_match(db, match, "Kabir Mehta", "Zaid Khan", 0, 2, "wide", False, False, None, "2Wd")
        # 3. Bye 1 by Arjun -> rotates to Kabir; NOT charged to bowler
        apply_delivery_to_match(db, match, "Arjun Sharma", "Zaid Khan", 0, 1, "bye", True, False, None, "1B")
        # 4. Run-out of Kabir -> wicket increments, bowler NOT credited with wicket
        apply_delivery_to_match(db, match, "Kabir Mehta", "Zaid Khan", 0, 0, None, True, True, "run_out", "RO")
        # 5. Rohan enters, dot
        apply_delivery_to_match(db, match, "Rohan Verma", "Zaid Khan", 0, 0, None, True, False, None, "0")
        # 6. No-ball + 4 off Rohan -> batter gets 4, extras +1, illegal ball
        apply_delivery_to_match(db, match, "Rohan Verma", "Zaid Khan", 4, 1, "no_ball", False, False, None, "Nb+4")
        # 7. Caught off Rohan -> bowler credited with wicket
        apply_delivery_to_match(db, match, "Rohan Verma", "Zaid Khan", 0, 0, None, True, True, "caught", "W")
        # 8. Siddharth enters, dot completes over 1 (6 legal balls!) -> end-of-over swap puts Arjun on strike
        apply_delivery_to_match(db, match, "Siddharth Nair", "Zaid Khan", 0, 0, None, True, False, None, "0")
        db.commit()

        assert match.legal_balls == 6
        assert format_overs(match.legal_balls) == "1.0"
        assert match.total_runs == 1 + 2 + 1 + 0 + 0 + 5 + 0 + 0  # 9
        assert match.wickets == 2

        innings_balls = get_current_innings_balls(db, match)
        crease = compute_crease_and_scorecards(
            match.batting_team, match.bowling_team, innings_balls, legal_balls_override=match.legal_balls
        )
        # End-of-over swap after Siddharth's dot puts Arjun back on strike
        assert crease["striker"] == "Arjun Sharma"
        assert crease["non_striker"] == "Siddharth Nair"
        # Extras = 2 (wide) + 1 (bye) + 1 (no-ball) = 4
        assert crease["extras_total"] == 4

        zaid = next(bw for bw in crease["bowling_scorecard"] if bw["name"] == "Zaid Khan")
        # Bowler charged: 1 (Arjun) + 2 (wide) + 5 (no-ball+4) = 8 (bye excluded!)
        assert zaid["runs_conceded"] == 8
        # Bowler wickets: 1 (caught), run_out excluded!
        assert zaid["wickets"] == 1
        assert zaid["overs"] == "1.0"

        rohan = next(bt for bt in crease["batting_scorecard"] if bt["name"] == "Rohan Verma")
        assert rohan["runs"] == 4
        assert rohan["is_out"] is True

        # Second-innings RRR math
        runs_req, balls_rem, rrr = calculate_required_run_rate(
            target=151, total_runs=90, legal_balls=60, overs_limit=20
        )
        assert (runs_req, balls_rem, rrr) == (61, 60, 6.1)


async def test_simulator_start_is_idempotent():
    from app.services.simulator import MatchSimulator

    sim = MatchSimulator()
    await sim.start()
    first_task = sim._task
    await sim.start()
    assert sim._task is first_task
    await sim.stop()
    assert not sim.is_running

