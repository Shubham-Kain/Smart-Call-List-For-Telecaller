from sqlalchemy.orm import sessionmaker
from app.models.call_log import CallLog
from seed import seed_database
from tests.conftest import login_and_get_csrf


def test_seed_script_is_idempotent(db_session):
    first = seed_database(db_session)
    assert first >= 30
    second = seed_database(db_session)
    assert second == 0


def test_logging_call_persists_multiple_records_and_survives_reconnect(client, db_engine):
    csrf = login_and_get_csrf(client)
    headers = {"X-CSRF-Token": csrf}

    # Log first call
    r1 = client.post(
        "/api/leads/1/calls",
        headers=headers,
        json={"outcome": "no_answer", "notes": "First attempt: phone rang, no pickup."},
    )
    assert r1.status_code == 201

    # Log second call for the same lead
    r2 = client.post(
        "/api/leads/1/calls",
        headers=headers,
        json={
            "outcome": "callback",
            "notes": "Second attempt: spoke with customer, asked to call tomorrow 4 PM.",
            "follow_up_at": "2026-12-20T16:00:00+05:30",
        },
    )
    assert r2.status_code == 201

    # Verify both calls are preserved via API
    history = client.get("/api/leads/1/calls").json()
    notes_list = [c["notes"] for c in history]
    assert "First attempt: phone rang, no pickup." in notes_list
    assert "Second attempt: spoke with customer, asked to call tomorrow 4 PM." in notes_list

    # Verify persistence using a brand-new SQLAlchemy session (simulating reconnect/refresh)
    FreshSession = sessionmaker(autocommit=False, autoflush=False, bind=db_engine)
    with FreshSession() as fresh_db:
        persisted_calls = fresh_db.query(CallLog).filter(CallLog.lead_id == 1).all()
        persisted_notes = [c.notes for c in persisted_calls]
        assert "First attempt: phone rang, no pickup." in persisted_notes
        assert "Second attempt: spoke with customer, asked to call tomorrow 4 PM." in persisted_notes


def test_opt_out_excludes_lead_from_next_calls(client):
    csrf = login_and_get_csrf(client)
    headers = {"X-CSRF-Token": csrf}

    res = client.post("/api/leads/1/opt-out", headers=headers)
    assert res.status_code == 200
    assert res.json()["status"] == "opted_out"

    queue = client.get("/api/dashboard/next-calls?limit=50").json()
    due_ids = [item["id"] for item in queue["next_calls"]]
    upcoming_ids = [item["id"] for item in queue["upcoming_callbacks"]]
    assert 1 not in due_ids
    assert 1 not in upcoming_ids
