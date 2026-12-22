def test_chat_valid_moderation_and_rate_limit(client, fan_auth):
    headers = {"Authorization": f"Bearer {fan_auth['token']}"}

    # Unauthenticated blocked
    assert client.post("/api/matches/demo/chat", json={"text": "Hello"}).status_code == 401

    # Moderation blocks abusive message with HTTP 422
    bad = client.post(
        "/api/matches/demo/chat",
        json={"text": "You are a total idiot"},
        headers=headers,
    )
    assert bad.status_code == 422

    # Valid messages (note: rejected message also counted in recent window? Wait - let's check!)
    # Our rate limit counts messages in ChatMessage table within last 10s, so 4 more valid messages hit 5 total.
    valid_ok = client.post(
        "/api/matches/demo/chat",
        json={"text": "What a fantastic six!"},
        headers=headers,
    )
    assert valid_ok.status_code == 201
    assert valid_ok.json()["moderation_status"] == "approved"

    # Persist check
    hist = client.get("/api/matches/demo/chat")
    assert hist.status_code == 200
    assert len(hist.json()["messages"]) == 1
    assert hist.json()["messages"][0]["text"] == "What a fantastic six!"

    # Fill up to rate limit (5 messages within 10s)
    for i in range(3):
        res = client.post(
            "/api/matches/demo/chat",
            json={"text": f"Great ball #{i}"},
            headers=headers,
        )
        assert res.status_code == 201

    # 6th message in 10s window must return HTTP 429
    limited = client.post(
        "/api/matches/demo/chat",
        json={"text": "Too fast!"},
        headers=headers,
    )
    assert limited.status_code == 429

