from app.services import gemini_service
from tests.conftest import login_and_get_csrf


def test_gemini_failure_does_not_lose_call_notes(client, monkeypatch):
    csrf = login_and_get_csrf(client)
    headers = {"X-CSRF-Token": csrf}

    # 1. Save call first (database-first)
    call_res = client.post(
        "/api/leads/2/calls",
        headers=headers,
        json={
            "outcome": "answered",
            "notes": "Customer wants 4.5L loan, asked for ROI breakdown.",
        },
    )
    assert call_res.status_code == 201
    call_id = call_res.json()["call"]["id"]

    # 2. Simulate Gemini API failure
    def fake_fail(*args, **kwargs):
        raise gemini_service.AIServiceError("Simulated Gemini timeout", status_code=502)

    monkeypatch.setattr("app.routes.ai.generate_call_suggestion", fake_fail)

    ai_res = client.post(f"/api/calls/{call_id}/ai-suggestion", headers=headers)
    assert ai_res.status_code == 502
    assert "timeout" in ai_res.json()["detail"].lower()

    # 3. Verify original call notes are still intact in DB
    saved_call = client.get(f"/api/calls/{call_id}").json()
    assert saved_call["notes"] == "Customer wants 4.5L loan, asked for ROI breakdown."
    assert saved_call["ai_summary"] is None


def test_invalid_gemini_json_handled_gracefully(client, monkeypatch):
    csrf = login_and_get_csrf(client)
    headers = {"X-CSRF-Token": csrf}

    call_res = client.post(
        "/api/leads/2/calls",
        headers=headers,
        json={"outcome": "answered", "notes": "Discussed tenure options."},
    )
    call_id = call_res.json()["call"]["id"]

    class DummyResponse:
        text = "{not valid json"

    class DummyModels:
        def generate_content(self, **kwargs):
            return DummyResponse()

    class DummyClient:
        def __init__(self, **kwargs):
            self.models = DummyModels()

    monkeypatch.setattr("app.services.gemini_service.genai.Client", DummyClient)

    ai_res = client.post(f"/api/calls/{call_id}/ai-suggestion", headers=headers)
    assert ai_res.status_code == 502
    assert "invalid structured response" in ai_res.json()["detail"].lower()

    # Notes preserved
    assert client.get(f"/api/calls/{call_id}").json()["notes"] == "Discussed tenure options."


def test_ai_suggestion_is_editable_before_approval(client, monkeypatch):
    csrf = login_and_get_csrf(client)
    headers = {"X-CSRF-Token": csrf}

    call_res = client.post(
        "/api/leads/3/calls",
        headers=headers,
        json={"outcome": "answered", "notes": "Customer requested callback tomorrow at 3 PM."},
    )
    call_id = call_res.json()["call"]["id"]

    monkeypatch.setenv("AI_MODE", "mock")
    from app.config import get_settings
    get_settings.cache_clear()

    try:
        ai_res = client.post(f"/api/calls/{call_id}/ai-suggestion", headers=headers)
        assert ai_res.status_code == 200
        assert ai_res.json()["mode"] == "mock"

        # Before approval, suggestion_reviewed is False
        pre_review = client.get(f"/api/calls/{call_id}").json()
        assert pre_review["suggestion_reviewed"] is False

        # Caller edits the AI summary and interest level before accepting
        review_res = client.patch(
            f"/api/calls/{call_id}/ai-suggestion",
            headers=headers,
            json={
                "action": "accept",
                "summary": "Caller-edited summary: ready with KYC docs.",
                "interest_level": "hot",
                "next_action": "Call tomorrow at 3:00 PM with final quote.",
                "suggested_follow_up_at": "2026-12-20T15:00:00+05:30",
                "apply_to_lead": True,
            },
        )
        assert review_res.status_code == 200
        reviewed_call = review_res.json()["call"]
        updated_lead = review_res.json()["lead"]

        assert reviewed_call["suggestion_reviewed"] is True
        assert reviewed_call["suggestion_status"] == "accepted"
        assert reviewed_call["ai_summary"] == "Caller-edited summary: ready with KYC docs."
        assert reviewed_call["notes"] == "Customer requested callback tomorrow at 3 PM."
        assert updated_lead["interest_level"] == "hot"
        assert updated_lead["status"] == "callback"
    finally:
        monkeypatch.setenv("AI_MODE", "gemini")
        get_settings.cache_clear()
