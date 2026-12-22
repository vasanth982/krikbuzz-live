def test_health_contract(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_signup_login_and_duplicate_rejection(client):
    # Signup creates fan account even if caller tries to pass role="admin"
    signup_res = client.post(
        "/api/auth/signup",
        json={
            "name": "Cricket Fan",
            "email": "fan@example.com",
            "password": "password123",
            "role": "admin",
        },
    )
    assert signup_res.status_code == 201
    body = signup_res.json()
    assert "token" in body and body["token"]
    assert body["user"]["email"] == "fan@example.com"
    assert body["user"]["name"] == "Cricket Fan"
    assert body["user"]["role"] == "fan"
    assert "hashed_password" not in body["user"]
    assert "password" not in body["user"]

    # Duplicate email rejected
    dup_res = client.post(
        "/api/auth/signup",
        json={"name": "Another", "email": "FAN@example.com", "password": "password123"},
    )
    assert dup_res.status_code == 409

    # Valid login
    login_res = client.post(
        "/api/auth/login",
        json={"email": "fan@example.com", "password": "password123"},
    )
    assert login_res.status_code == 200
    login_body = login_res.json()
    assert login_body["token"]
    assert login_body["user"]["role"] == "fan"

    # Invalid password rejected
    bad_res = client.post(
        "/api/auth/login",
        json={"email": "fan@example.com", "password": "wrongpassword"},
    )
    assert bad_res.status_code == 401


def test_role_enforcement_on_admin_and_simulate(client, fan_auth, admin_auth):
    # Unauthenticated blocked
    assert client.post("/api/matches/demo/simulate", json={"action": "step"}).status_code == 401
    assert client.get("/api/admin/overview").status_code == 401

    # Fan forbidden
    fan_headers = {"Authorization": f"Bearer {fan_auth['token']}"}
    assert client.post("/api/matches/demo/simulate", json={"action": "step"}, headers=fan_headers).status_code == 403
    assert client.get("/api/admin/overview", headers=fan_headers).status_code == 403

    # Admin allowed
    admin_headers = {"Authorization": f"Bearer {admin_auth['token']}"}
    sim_res = client.post("/api/matches/demo/simulate", json={"action": "step", "count": 2}, headers=admin_headers)
    assert sim_res.status_code == 200
    assert sim_res.json()["match"]["last_seq"] == 2

    ov_res = client.get("/api/admin/overview", headers=admin_headers)
    assert ov_res.status_code == 200
    assert ov_res.json()["total_deliveries"] == 2

