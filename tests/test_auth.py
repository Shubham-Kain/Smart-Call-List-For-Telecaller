from tests.conftest import login_and_get_csrf


def test_unauthenticated_cannot_access_protected_apis(client):
    assert client.get("/api/leads").status_code == 401
    assert client.get("/api/dashboard/summary").status_code == 401
    assert client.get("/api/dashboard/next-calls").status_code == 401
    assert client.post("/api/leads/1/calls", json={"outcome": "answered", "notes": "test"}).status_code == 401


def test_invalid_pin_rejected(client):
    res = client.post("/auth/login", json={"pin": "9999"})
    assert res.status_code == 401
    assert client.get("/auth/session").json()["authenticated"] is False


def test_login_csrf_and_logout_flow(client):
    csrf = login_and_get_csrf(client, "1234")
    assert client.get("/auth/session").json()["authenticated"] is True
    assert client.get("/api/dashboard/summary").status_code == 200

    # State-changing request without CSRF header must fail with 403
    res_no_csrf = client.post("/api/leads/1/opt-out")
    assert res_no_csrf.status_code == 403

    # With valid CSRF header, succeeds
    res_logout = client.post("/auth/logout", headers={"X-CSRF-Token": csrf})
    assert res_logout.status_code == 200
    assert client.get("/api/dashboard/summary").status_code == 401
