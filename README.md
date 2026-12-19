# Finequs Smart Call List 

I built **Finequs Smart Call List** to solve a very real daily problem for a lending telecaller: opening a messy spreadsheet of 30+ borrowers every morning, not knowing who was promised a callback yesterday, losing rough call notes when something goes wrong, or accidentally calling someone who already opted out.

My goal was to keep the product to **one focused working screen** that feels like a real lending CRM—fast, reliable, and impossible to lose notes in.

---

## 1. Architecture Overview

When designing the architecture, I wanted a clean separation between HTTP routing, business/ranking logic, database persistence, and AI assistance so that if any external service (like Gemini) goes down, the core calling workflow never breaks.

```mermaid
flowchart LR
    UI["Browser UI (Jinja2 + HTML/CSS/JS + HTMX)"] -->|Session Cookie + X-CSRF-Token| API["FastAPI Backend"]
    API --> Auth["PIN Auth & CSRF (itsdangerous)"]
    API --> Rank["Deterministic Priority Engine (P0-P5, IST)"]
    API --> ORM["SQLAlchemy ORM (SQLite / PostgreSQL)"]
    API --> AI["Google Gemini SDK (google-genai)"]
    AI -->|Pydantic CallSuggestion| API
    AI -.->|AI_MODE=mock| Mock["Explicitly Labelled Mock AI"]
```

### How I Structured the Flow
- **Database-first call logging:** Whenever a caller clicks **Save Call** (or **Save Call & Get AI Assist**), the backend commits the `CallLog` and updates the `Lead` in SQLite/PostgreSQL *first*. Only after that transaction succeeds does the frontend request an AI suggestion.
- **Keep AI out of lead ranking:** I intentionally kept Gemini completely separate from `priority_service.py`. A caller should always be able to trust and understand why Lead A is above Lead B without wondering what an LLM decided.
- **Separate raw notes from AI suggestions:** Original caller notes are stored in `CallLog.notes` and are never overwritten. AI output lives in its own columns (`ai_summary`, `ai_interest_level`, `ai_next_action`, `ai_suggested_follow_up_at`) and only updates the lead after the caller reviews and accepts it.

---

## 2. Priority Ranking Logic (`Asia/Kolkata`)

While thinking through how a telecaller actually works their list, I realized the biggest failure mode is missing a promised callback—followed by letting hot leads go cold while calling uncontacted or low-intent leads. Everything runs in `Asia/Kolkata` (IST) so day boundaries match the caller's actual workday.

### Who Gets Excluded Immediately
Leads marked `not_interested` or `opted_out` are filtered out before ranking. They never appear in **Who to Call Next** or **Upcoming Callbacks**.

### Priority Tiers
1. **P0 — Overdue Callback:** Any scheduled follow-up earlier than the current IST time (`follow_up_at < now`). Oldest overdue comes first so nobody slips through the cracks.
2. **P1 — Callback Due Today:** Follow-ups scheduled for later today (`now <= follow_up_at <= 23:59:59 IST`), ordered by earliest time first.
3. **P2 — Hot Interested Leads:** Leads with `interest_level = "hot"` that don't have a currently due or future callback.
4. **P3 — Warm Interested Leads:** Leads with `interest_level = "warm"` without a due/future callback.
5. **P4 — New Leads:** Fresh `new` leads waiting for their first qualification call.
6. **P5 — Cold Leads:** Remaining eligible `cold` leads.

*What about callbacks scheduled for tomorrow or next week?* I separated future-day callbacks (`follow_up_at > today 23:59:59 IST`) into a collapsible **Upcoming Callbacks** section. Mixing tomorrow's callbacks into today's overdue/due-now queue would either clutter the top of the list or falsely mark them as urgent.

### Deterministic Tie-Breaking
If two leads sit in the same tier, I break ties in this exact order:
1. Oldest overdue follow-up first.
2. Earliest scheduled follow-up first.
3. Interest level: `hot` > `warm` > `unknown` > `cold`.
4. Never-contacted leads before previously contacted leads.
5. Longest time since last contact first.
6. Older lead creation time first.
7. Lead `id` ascending as the final deterministic fallback.

Each ranked lead returns a plain-English `priority_reason` (e.g., *"Callback overdue by 2 days."* or *"Callback scheduled for today at 3:00 PM."*) so the caller immediately sees *why* they are calling that person next.

---

## 3. Gemini AI Integration & Failure Handling

I used the official `google-genai` SDK with `response_mime_type="application/json"` and a Pydantic `CallSuggestion` schema (`summary`, `interest_level`, `next_action`, `suggested_follow_up_at`).

### Guardrails I Put in Place
- **Strict system instructions:** Gemini is instructed to use *only* what is written in the caller's notes—never inventing loan amounts, customer details, or exact callback times. If a note says *"call sometime tomorrow"*, Gemini must return `null` for `suggested_follow_up_at` rather than guessing an hour.
- **Human review before saving:** Suggestions open in an editable form where the caller can rewrite the summary, change `hot`/`warm`/`cold`, adjust or clear the follow-up date, and click **Accept & Save Review** or **Dismiss**.

### Handling Failures Gracefully
- External AI APIs can time out, hit rate/quota limits, or return malformed output. In `gemini_service.py`, any exception, 20-second timeout, missing key, or Pydantic validation error raises `AIServiceError` (HTTP `502`/`503`).
- Because the call is already committed to the database before AI runs, **zero call notes are ever lost**. The UI displays a clear error message with a **Retry AI Analysis** button.
- For offline testing or quota-restricted environments, setting `AI_MODE=mock` switches to an explicitly labelled `[MOCK]` response mode so it is never confused with real Gemini output.

---

## 4. Security Decisions

Even for a single-telecaller MVP, customer lending data should never be exposed on unprotected routes or leaked in client-side code:
- **Single-PIN login:** Compared in constant time (`hmac.compare_digest`) against `APP_PIN` in `.env` (no hardcoded PIN or API key in JavaScript or Git).
- **Signed session cookies:** Built with `itsdangerous.URLSafeTimedSerializer`, marked `HttpOnly` and `SameSite=Lax` (plus `Secure` when `APP_ENV=production`).
- **CSRF protection:** Every state-changing request (`POST`, `PATCH`, `DELETE`) validates the `X-CSRF-Token` header against the `finequs_csrf` cookie.
- **Server-side route protection:** Every `/api/*` endpoint enforces `get_current_session` on the server.

---

## 5. Technology Trade-offs

| Decision | Why I Chose It | The Trade-off |
|---|---|---|
| **FastAPI + Jinja2 + Vanilla JS/HTMX** | Lets me ship a single, fast Python service with strict Pydantic schemas and zero frontend build tooling. | Managing complex multi-page client state would be harder than React, though for a single-screen CRM it keeps the code clean and fast. |
| **SQLite locally / PostgreSQL ready** | Zero setup for local development and testing via SQLAlchemy ORM, while `DATABASE_URL` makes Postgres deployment a config change. | SQLite strips timezone offsets on read, so I added a `to_ist()` helper to ensure all timestamps stay timezone-aware in `Asia/Kolkata`. |
| **Rule-based ranking over ML/LLM ranking** | Fast, zero-cost, 100% predictable, and easy to explain to telecallers. | Doesn't automatically adapt priority weights based on historical conversion rates. |

---

## 6. What I Would Improve Next

1. **Alembic Migrations:** Add formal database migrations before deploying to a multi-worker PostgreSQL environment.
2. **Telecaller Daily Metrics:** Add a lightweight end-of-day summary (calls attempted, connect rate, callbacks completed).
3. **Login Rate Limiting:** Add brute-force throttling on `/auth/login` for public internet deployments.
4. **Telephony / WhatsApp Hooks:** Connect click-to-call logging or compliant follow-up message templates once real telephony is introduced.

---

## 7. Setup, Run & Test Commands

### 1. Environment Variables (`.env`)
Copy `.env.example` to `.env` and fill in your values:
- `APP_PIN`: Single telecaller access PIN
- `SESSION_SECRET`: Random secret string for signing session cookies
- `GEMINI_API_KEY`: Your Google Gemini API key
- `GEMINI_MODEL`: e.g. `gemini-2.5-flash`
- `DATABASE_URL`: `sqlite:///./finequs.db` (or a PostgreSQL URL for hosting)
- `AI_MODE`: `gemini` or `mock`
- `APP_ENV`: `development` or `production`

### 2. Run Locally & Execute Tests
```powershell
pip install -r requirements.txt
python seed.py
uvicorn app.main:app --reload --port 8000
pytest -v
```

---

## 8. Deployment (Render + Neon PostgreSQL)

For hosted deployment, I paired **Render** (Web Service) with **Neon** (serverless PostgreSQL) so call logs and lead updates persist across restarts:

1. **Database (Neon):** Create a PostgreSQL project on Neon and copy the `postgresql://...` connection string. (`app/database.py` automatically normalizes it to `postgresql+psycopg://` for SQLAlchemy.)
2. **Web Service (Render):** Connect the GitHub repository and configure:
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
3. **Environment Variables on Render:** Set `APP_PIN`, `SESSION_SECRET`, `GEMINI_API_KEY`, `GEMINI_MODEL`, `DATABASE_URL` (Neon URL), `AI_MODE=gemini`, and `APP_ENV=production`.
4. **First Boot:** On startup, FastAPI automatically creates the PostgreSQL tables and seeds the 32 synthetic leads if the database is empty.
