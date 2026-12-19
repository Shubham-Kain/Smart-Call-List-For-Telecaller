import os
import socket
import subprocess
import sys
import time
import httpx
import pytest
from playwright.sync_api import Page, expect


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def live_server(tmp_path_factory):
    """Start an isolated Uvicorn server against a temporary SQLite database."""
    tmp_dir = tmp_path_factory.mktemp("e2e_db")
    db_path = tmp_dir / "e2e_finequs.db"
    port = _free_port()
    base_url = f"http://127.0.0.1:{port}"

    env = os.environ.copy()
    env["DATABASE_URL"] = f"sqlite:///{db_path}"
    env["APP_PIN"] = "1234"
    env["SESSION_SECRET"] = "e2e-test-session-secret-key"
    env["AI_MODE"] = "mock"
    env["APP_ENV"] = "development"

    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
        ],
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    # Wait for server readiness
    deadline = time.time() + 15
    ready = False
    while time.time() < deadline:
        try:
            r = httpx.get(f"{base_url}/health", timeout=1.0)
            if r.status_code == 200:
                ready = True
                break
        except Exception:
            time.sleep(0.2)

    if not ready:
        proc.terminate()
        raise RuntimeError("Live Uvicorn server failed to start for Playwright E2E tests.")

    try:
        yield base_url
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


def _login(page: Page, base_url: str) -> None:
    page.goto(base_url, wait_until="domcontentloaded")
    expect(page).to_have_url(f"{base_url}/login")
    page.fill("#pinInput", "1234")
    page.click("#loginBtn")
    page.wait_for_url(f"{base_url}/")
    page.wait_for_selector("#nextCallsList .next-call-card")


def test_auth_login_logout_and_invalid_pin(page: Page, live_server: str):
    page.goto(live_server, wait_until="domcontentloaded")
    expect(page).to_have_url(f"{live_server}/login")

    # Wrong PIN (expected 401)
    page.fill("#pinInput", "9999")
    page.click("#loginBtn")
    expect(page.locator("#loginError")).to_be_visible()

    # Track console errors only during normal authenticated usage
    console_errors = []
    page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)

    # Valid PIN
    page.fill("#pinInput", "1234")
    page.click("#loginBtn")
    page.wait_for_url(f"{live_server}/")
    page.wait_for_selector("#nextCallsList .next-call-card")

    # Logout
    page.click("#logoutBtn")
    page.wait_for_url(f"{live_server}/login")
    assert console_errors == []


def test_dashboard_search_filters_pagination_and_priority(page: Page, live_server: str):
    console_errors = []
    page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)

    _login(page, live_server)

    # Summary cards populated from DB
    expect(page.locator("#statTotalLeads")).to_have_text("32")
    expect(page.locator("#statOverdue")).to_have_text("4")
    expect(page.locator("#statToday")).to_have_text("3")
    expect(page.locator("#statInterested")).to_have_text("12")

    # Priority: P0 first
    first_badge = page.locator("#nextCallsList .next-call-card").first.locator(".badge").first
    expect(first_badge).to_contain_text("P0")

    # Upcoming callbacks toggle
    page.click("#toggleUpcomingBtn")
    expect(page.locator("#upcomingList")).to_be_visible()
    expect(page.locator("#upcomingList .upcoming-item")).to_have_count(3)

    # Search
    page.fill("#globalSearch", "Priya")
    page.wait_for_timeout(400)
    expect(page.locator("#leadsTableBody tr")).to_have_count(1)
    expect(page.locator("#nextCallsList .next-call-card")).to_have_count(1)
    page.fill("#globalSearch", "")
    page.locator("#globalSearch").dispatch_event("search")
    page.wait_for_timeout(400)

    # Filters & pagination
    expect(page.locator("#paginationInfo")).to_contain_text("of 32 leads")
    page.click("#nextPageBtn")
    expect(page.locator("#pageIndicator")).to_contain_text("Page 2 of 3")
    page.click("#prevPageBtn")
    expect(page.locator("#pageIndicator")).to_contain_text("Page 1 of 3")

    page.select_option("#filterStatus", "not_interested")
    page.wait_for_timeout(300)
    expect(page.locator("#leadsTableBody tr")).to_have_count(2)
    page.select_option("#filterStatus", "all")
    page.wait_for_timeout(300)

    # Refresh button
    page.click("#refreshQueueBtn")
    expect(page.locator("#toastContainer .toast").last).to_contain_text("refreshed")

    # Call History nav
    page.click('.nav-item[data-nav="history"]')
    expect(page.locator("#historyView")).to_be_visible()
    page.wait_for_selector("#globalHistoryBody tr td:nth-child(2)")
    page.click('.nav-item[data-nav="dashboard"]')
    expect(page.locator("#dashboardView")).to_be_visible()

    assert console_errors == []


def test_call_logging_ai_edit_persistence_optout_and_ai_failure(page: Page, live_server: str):
    _login(page, live_server)

    # Open lead #18 (Ishita Bose - New lead)
    page.fill("#globalSearch", "Ishita")
    page.wait_for_timeout(400)
    page.locator("#leadsTableBody button[data-open-lead]").first.click()
    expect(page.locator("#leadDrawer")).to_be_visible()
    expect(page.locator("#drawerLeadName")).to_have_text("Ishita Bose")
    expect(page.locator("#drawerLeadMeta")).to_contain_text("9000X XX118")

    # Verify all 4 outcomes exist
    options = page.locator("#callOutcome option").all_inner_texts()
    assert options == ["Answered", "No Answer", "Callback", "Not Interested"]

    # Log call with AI Assist
    page.select_option("#callOutcome", "callback")
    page.fill("#callNotes", "Customer wants 3.2L loan urgently, call tomorrow at 4:00 PM.")
    page.fill("#followUpDate", "2026-12-20")
    page.fill("#followUpTime", "16:00")
    page.click("#saveAndAiBtn")

    # AI Review form appears, edit summary, accept & save
    expect(page.locator("#aiReviewForm")).to_be_visible(timeout=10000)
    page.fill("#aiSummaryInput", "Caller-edited: Ishita urgent 3.2L loan.")
    page.select_option("#aiInterestSelect", "hot")
    page.click("#acceptAiBtn")
    expect(page.locator("#aiSection")).to_be_hidden()

    # Reload browser and verify persistence in call history
    page.reload(wait_until="networkidle")
    page.fill("#globalSearch", "Ishita")
    page.wait_for_timeout(400)
    page.locator("#leadsTableBody button[data-open-lead]").first.click()
    expect(page.locator("#leadCallHistory")).to_contain_text("Customer wants 3.2L loan urgently")
    expect(page.locator("#leadCallHistory")).to_contain_text("Caller-edited: Ishita urgent 3.2L loan.")

    # Test AI failure does NOT lose saved call notes
    page.route(
        "**/ai-suggestion",
        lambda route: route.fulfill(
            status=502,
            content_type="application/json",
            body='{"detail":"Simulated Gemini outage"}',
        ),
    )
    page.select_option("#callOutcome", "answered")
    page.fill("#callNotes", "Second call note that must survive AI outage.")
    page.click("#saveAndAiBtn")
    expect(page.locator("#aiErrorBox")).to_be_visible()
    expect(page.locator("#retryAiBtn")).to_be_visible()
    expect(page.locator("#leadCallHistory")).to_contain_text("Second call note that must survive AI outage.")
    page.unroute("**/ai-suggestion")

    # Opt-out lead and verify exclusion
    page.once("dialog", lambda dialog: dialog.accept())
    page.click("#optOutBtn")
    expect(page.locator("#drawerStatusBadge")).to_have_text("opted out")
    page.click("#closeDrawerBtn")


@pytest.mark.parametrize(
    "viewport",
    [
        {"width": 1280, "height": 800},
        {"width": 768, "height": 1024},
        {"width": 375, "height": 812},
    ],
)
def test_responsive_layout_no_horizontal_overflow(page: Page, live_server: str, viewport: dict):
    page.set_viewport_size(viewport)
    _login(page, live_server)

    overflow = page.evaluate(
        "() => document.documentElement.scrollWidth > window.innerWidth"
    )
    assert not overflow, f"Horizontal overflow detected at viewport {viewport}"

    if viewport["width"] <= 768:
        expect(page.locator("#mobileMenuBtn")).to_be_visible()
        page.click("#mobileMenuBtn")
        expect(page.locator("#sidebar")).to_have_class(re_class := __import__("re").compile(r"open"))
        page.click('.nav-item[data-nav="history"]')
        expect(page.locator("#historyView")).to_be_visible()
