def test_websocket_replay_and_live_multi_client(client, admin_auth):
    headers = {"Authorization": f"Bearer {admin_auth['token']}"}

    # Generate 3 initial balls before clients connect
    sim1 = client.post("/api/matches/demo/simulate", json={"action": "step", "count": 3}, headers=headers)
    assert sim1.status_code == 200

    # Client A connects with since=0 -> must replay seq 1, 2, 3 in order
    # Client B connects with since=1 -> must replay seq 2, 3 in order
    with client.websocket_connect("/ws?matchId=demo&since=0") as ws_a, \
         client.websocket_connect("/ws?matchId=demo&since=1") as ws_b:

        replayed_a = [ws_a.receive_json() for _ in range(3)]
        assert [m["type"] for m in replayed_a] == ["ball", "ball", "ball"]
        assert [m["seq"] for m in replayed_a] == [1, 2, 3]

        replayed_b = [ws_b.receive_json() for _ in range(2)]
        assert [m["type"] for m in replayed_b] == ["ball", "ball"]
        assert [m["seq"] for m in replayed_b] == [2, 3]

        # Heartbeat pong works
        ws_a.send_json({"type": "ping"})
        pong = ws_a.receive_json()
        assert pong["type"] == "pong"

        # Now trigger a live ball (seq 4) while both clients are connected
        sim2 = client.post("/api/matches/demo/simulate", json={"action": "step", "count": 1}, headers=headers)
        assert sim2.status_code == 200

        live_a = ws_a.receive_json()
        live_b = ws_b.receive_json()
        assert live_a["type"] == "ball" and live_a["seq"] == 4
        assert live_b["type"] == "ball" and live_b["seq"] == 4


async def test_websocket_replay_live_transition_no_gaps_no_duplicates(db_session_factory):
    """
    Directly tests the 3-phase lock + buffer handoff in ConnectionManager
    when a live ball arrives concurrently during DB replay.
    """
    from app.models.match import Match
    from app.services.scoring import apply_delivery_to_match, ball_to_dict
    from app.websocket.manager import ConnectionManager

    mgr = ConnectionManager()

    with db_session_factory() as db:
        match = db.query(Match).filter(Match.id == "demo").first()
        b1 = apply_delivery_to_match(db, match, "Arjun Sharma", "Zaid Khan", 1, 0, None, True, False, None, "1")
        b2 = apply_delivery_to_match(db, match, "Arjun Sharma", "Zaid Khan", 4, 0, None, True, False, None, "4")
        db.commit()
        db.refresh(b1)
        db.refresh(b2)
        b2_evt = {"type": "ball", "seq": b2.seq, "ball": ball_to_dict(b2)}

    class FakeWS:
        def __init__(self):
            self.sent = []
            self.accepted = False
            self.closed = False

        async def accept(self):
            self.accepted = True

        async def send_json(self, data):
            self.sent.append(data)
            # Simulate a concurrent live broadcast arriving right after seq 1 replays
            if data.get("type") == "ball" and data.get("seq") == 1:
                # Duplicate of seq 2 (already in DB replay) AND brand-new live seq 3
                await mgr.broadcast_local("demo", b2_evt)
                await mgr.broadcast_local("demo", {"type": "ball", "seq": 3, "ball": {"seq": 3}})

        async def close(self):
            self.closed = True

    import asyncio

    ws = FakeWS()
    session = await mgr.connect_and_replay(ws, match_id="demo", since=0)
    await asyncio.sleep(0.05)  # Let writer task drain queued live event

    ball_seqs = [m["seq"] for m in ws.sent if m.get("type") == "ball"]
    assert ball_seqs == [1, 2, 3], f"Expected strictly [1, 2, 3], got {ball_seqs}"

    await mgr.disconnect(session)

