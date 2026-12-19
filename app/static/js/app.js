(() => {
    "use strict";

    const state = {
        page: 1,
        pageSize: 12,
        totalPages: 1,
        q: "",
        status: "all",
        interest: "all",
        sortBy: "id",
        sortDir: "asc",
        activeLeadId: null,
        activeCallIdForAi: null,
    };

    // --- Helpers ---
    function getCookie(name) {
        const prefix = name + "=";
        const parts = document.cookie.split(";");
        for (const part of parts) {
            const trimmed = part.trim();
            if (trimmed.startsWith(prefix)) {
                return decodeURIComponent(trimmed.substring(prefix.length));
            }
        }
        return "";
    }

    function escapeHtml(str) {
        if (str === null || str === undefined) return "";
        return String(str)
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#39;");
    }

    function formatINR(amount) {
        if (amount === null || amount === undefined) return "-";
        return "₹" + Number(amount).toLocaleString("en-IN");
    }

    function formatDateTimeIST(isoStr) {
        if (!isoStr) return "—";
        const dt = new Date(isoStr);
        if (Number.isNaN(dt.getTime())) return isoStr;
        return dt.toLocaleString("en-IN", {
            timeZone: "Asia/Kolkata",
            day: "2-digit",
            month: "short",
            hour: "2-digit",
            minute: "2-digit",
            hour12: true,
        });
    }

    function toDateInputValue(isoStr) {
        if (!isoStr) return "";
        const dt = new Date(isoStr);
        if (Number.isNaN(dt.getTime())) return "";
        const parts = new Intl.DateTimeFormat("en-CA", {
            timeZone: "Asia/Kolkata",
            year: "numeric",
            month: "2-digit",
            day: "2-digit",
        }).format(dt);
        return parts; // YYYY-MM-DD
    }

    function toTimeInputValue(isoStr) {
        if (!isoStr) return "";
        const dt = new Date(isoStr);
        if (Number.isNaN(dt.getTime())) return "";
        const parts = new Intl.DateTimeFormat("en-GB", {
            timeZone: "Asia/Kolkata",
            hour: "2-digit",
            minute: "2-digit",
            hour12: false,
        }).format(dt);
        return parts; // HH:MM
    }

    function combineISTDateTime(dateStr, timeStr) {
        if (!dateStr) return null;
        const safeTime = timeStr || "10:00";
        return `${dateStr}T${safeTime}:00+05:30`;
    }

    function showToast(message, type = "info") {
        const container = document.getElementById("toastContainer");
        const toast = document.createElement("div");
        toast.className = `toast ${type === "error" ? "toast-error" : type === "success" ? "toast-success" : ""}`;
        toast.textContent = message;
        container.appendChild(toast);
        setTimeout(() => toast.remove(), 4000);
    }

    async function apiFetch(url, options = {}) {
        const method = (options.method || "GET").toUpperCase();
        const headers = new Headers(options.headers || {});
        if (!headers.has("Content-Type") && options.body) {
            headers.set("Content-Type", "application/json");
        }
        if (["POST", "PATCH", "PUT", "DELETE"].includes(method)) {
            headers.set("X-CSRF-Token", getCookie("finequs_csrf"));
        }

        const res = await fetch(url, {
            ...options,
            method,
            headers,
            credentials: "same-origin",
            cache: options.cache || "no-store",
        });

        if (res.status === 401) {
            window.location.href = "/login";
            throw new Error("Session expired. Redirecting to login...");
        }

        const data = await res.json().catch(() => ({}));
        if (!res.ok) {
            throw new Error(data.detail || `Request failed (${res.status})`);
        }
        return data;
    }

    function statusBadge(status) {
        const label = (status || "").replace(/_/g, " ");
        return `<span class="badge badge-${escapeHtml(status)}">${escapeHtml(label)}</span>`;
    }

    function interestBadge(level) {
        return `<span class="badge badge-${escapeHtml(level)}">${escapeHtml(level)}</span>`;
    }

    function priorityBadge(tier, label) {
        const cls = tier ? `badge-${tier.toLowerCase()}` : "badge-neutral";
        return `<span class="badge ${cls}">${escapeHtml(tier)} &middot; ${escapeHtml(label)}</span>`;
    }

    // --- Dashboard Data Loaders ---
    async function loadSummary() {
        try {
            const data = await apiFetch("/api/dashboard/summary");
            document.getElementById("statTotalLeads").textContent = data.total_leads;
            document.getElementById("statOverdue").textContent = data.overdue_callbacks;
            document.getElementById("statToday").textContent = data.follow_ups_today;
            document.getElementById("statInterested").textContent = data.interested_leads;
        } catch (err) {
            showToast(err.message, "error");
        }
    }

    async function loadNextCalls() {
        const container = document.getElementById("nextCallsList");
        try {
            const params = new URLSearchParams({ limit: "9" });
            if (state.q) params.set("q", state.q);
            const data = await apiFetch(`/api/dashboard/next-calls?${params.toString()}`);
            document.getElementById("eligibleQueueBadge").textContent = `${data.total_eligible} eligible`;
            document.getElementById("upcomingCount").textContent = data.upcoming_callbacks.length;

            if (!data.next_calls.length) {
                container.innerHTML = `<div class="empty-state">No eligible leads due right now. Great job!</div>`;
            } else {
                container.innerHTML = data.next_calls
                    .map((lead, idx) => `
                        <article class="next-call-card ${idx === 0 && lead.is_overdue ? "is-top-priority" : ""}">
                            <div class="next-call-top">
                                <div>
                                    <h3 class="next-call-name">${escapeHtml(lead.name)}</h3>
                                    <span class="next-call-phone">${escapeHtml(lead.phone_masked)}</span>
                                </div>
                                ${priorityBadge(lead.priority_tier, lead.priority_label)}
                            </div>
                            <div class="next-call-meta">
                                <strong>${formatINR(lead.loan_amount)}</strong>
                                <span>&middot;</span>
                                ${interestBadge(lead.interest_level)}
                                ${lead.follow_up_at ? `<span>&middot; Due ${escapeHtml(formatDateTimeIST(lead.follow_up_at))}</span>` : ""}
                            </div>
                            <p class="next-call-reason">${escapeHtml(lead.priority_reason)}</p>
                            <div class="next-call-footer">
                                <span class="next-call-phone">Lead #${lead.id} &middot; ${escapeHtml(lead.source)}</span>
                                <button type="button" class="btn btn-primary btn-sm" data-open-lead="${lead.id}">
                                    Log Call
                                </button>
                            </div>
                        </article>
                    `)
                    .join("");
            }

            const upcomingEl = document.getElementById("upcomingList");
            if (!data.upcoming_callbacks.length) {
                upcomingEl.innerHTML = `<p class="empty-state">No upcoming future-day callbacks scheduled.</p>`;
            } else {
                upcomingEl.innerHTML = data.upcoming_callbacks
                    .map((lead) => `
                        <div class="upcoming-item">
                            <div>
                                <strong>${escapeHtml(lead.name)}</strong>
                                <div class="next-call-phone">${escapeHtml(formatDateTimeIST(lead.follow_up_at))}</div>
                            </div>
                            <button type="button" class="btn btn-secondary btn-sm" data-open-lead="${lead.id}">View</button>
                        </div>
                    `)
                    .join("");
            }
        } catch (err) {
            container.innerHTML = `<div class="alert alert-error">${escapeHtml(err.message)}</div>`;
        }
    }

    async function loadLeadsTable() {
        const tbody = document.getElementById("leadsTableBody");
        const params = new URLSearchParams({
            page: String(state.page),
            page_size: String(state.pageSize),
            sort_by: state.sortBy,
            sort_dir: state.sortDir,
        });
        if (state.q) params.set("q", state.q);
        if (state.status !== "all") params.set("status", state.status);
        if (state.interest !== "all") params.set("interest_level", state.interest);

        try {
            const data = await apiFetch(`/api/leads?${params.toString()}`);
            state.totalPages = data.total_pages;

            if (!data.items.length) {
                tbody.innerHTML = `<tr><td colspan="10" class="empty-state">No leads match your current filters.</td></tr>`;
            } else {
                tbody.innerHTML = data.items
                    .map((lead) => `
                        <tr>
                            <td>#${lead.id}</td>
                            <td><strong>${escapeHtml(lead.name)}</strong></td>
                            <td class="next-call-phone">${escapeHtml(lead.phone_masked)}</td>
                            <td>${formatINR(lead.loan_amount)}</td>
                            <td>${escapeHtml(lead.source)}</td>
                            <td>${statusBadge(lead.status)}</td>
                            <td>${interestBadge(lead.interest_level)}</td>
                            <td>${escapeHtml(formatDateTimeIST(lead.follow_up_at))}</td>
                            <td>${escapeHtml(formatDateTimeIST(lead.last_contacted_at))}</td>
                            <td>
                                <button type="button" class="btn btn-secondary btn-sm" data-open-lead="${lead.id}">
                                    Select
                                </button>
                            </td>
                        </tr>
                    `)
                    .join("");
            }

            document.getElementById("paginationInfo").textContent =
                `Showing ${data.items.length} of ${data.total} leads`;
            document.getElementById("pageIndicator").textContent =
                `Page ${data.page} of ${data.total_pages}`;
            document.getElementById("prevPageBtn").disabled = data.page <= 1;
            document.getElementById("nextPageBtn").disabled = data.page >= data.total_pages;
        } catch (err) {
            tbody.innerHTML = `<tr><td colspan="10" class="alert alert-error">${escapeHtml(err.message)}</td></tr>`;
        }
    }

    async function loadGlobalHistory() {
        const tbody = document.getElementById("globalHistoryBody");
        try {
            let calls = await apiFetch("/api/calls?limit=100");
            if (state.q) {
                const needle = state.q.toLowerCase();
                calls = calls.filter(
                    (c) =>
                        (c.lead_name && c.lead_name.toLowerCase().includes(needle)) ||
                        (c.notes && c.notes.toLowerCase().includes(needle)) ||
                        String(c.lead_id) === needle.replace(/^#/, "")
                );
            }
            if (!calls.length) {
                tbody.innerHTML = `<tr><td colspan="7" class="empty-state">No calls logged yet.</td></tr>`;
                return;
            }
            tbody.innerHTML = calls
                .map((c) => `
                    <tr>
                        <td>#${c.id}</td>
                        <td>${escapeHtml(formatDateTimeIST(c.called_at))}</td>
                        <td>
                            <strong>${escapeHtml(c.lead_name)}</strong>
                            <div class="next-call-phone">${escapeHtml(c.lead_phone_masked)}</div>
                        </td>
                        <td>${statusBadge(c.outcome)}</td>
                        <td>${escapeHtml(c.notes)}</td>
                        <td>${c.ai_summary ? escapeHtml(c.ai_summary) : '<span class="next-call-phone">—</span>'}</td>
                        <td>
                            <button type="button" class="btn btn-secondary btn-sm" data-open-lead="${c.lead_id}">
                                Open Lead
                            </button>
                        </td>
                    </tr>
                `)
                .join("");
        } catch (err) {
            tbody.innerHTML = `<tr><td colspan="7" class="alert alert-error">${escapeHtml(err.message)}</td></tr>`;
        }
    }

    async function refreshAllDashboard() {
        await Promise.all([loadSummary(), loadNextCalls(), loadLeadsTable()]);
    }

    // --- Lead Drawer & Call Logging ---
    async function openLeadDrawer(leadId) {
        state.activeLeadId = leadId;
        state.activeCallIdForAi = null;

        document.getElementById("drawerBackdrop").classList.remove("hidden");
        document.getElementById("leadDrawer").classList.remove("hidden");
        document.getElementById("callFormError").classList.add("hidden");
        document.getElementById("callFormSuccess").classList.add("hidden");
        document.getElementById("aiSection").classList.add("hidden");
        document.getElementById("logCallForm").reset();

        try {
            const data = await apiFetch(`/api/leads/${leadId}`);
            renderLeadDrawer(data);
        } catch (err) {
            showToast(err.message, "error");
        }
    }

    function renderLeadDrawer(data) {
        const { lead, priority, calls } = data;
        document.getElementById("drawerLeadName").textContent = lead.name;
        document.getElementById("drawerLeadId").textContent = `#${lead.id}`;
        document.getElementById("drawerLeadMeta").textContent =
            `${lead.phone_masked} · Created ${formatDateTimeIST(lead.created_at)}`;
        document.getElementById("drawerLoanAmount").textContent = formatINR(lead.loan_amount);
        document.getElementById("drawerSource").textContent = lead.source;

        const statusEl = document.getElementById("drawerStatusBadge");
        statusEl.className = `badge badge-${lead.status}`;
        statusEl.textContent = lead.status.replace(/_/g, " ");

        const intEl = document.getElementById("drawerInterestBadge");
        intEl.className = `badge badge-${lead.interest_level}`;
        intEl.textContent = lead.interest_level;

        const tierEl = document.getElementById("drawerPriorityTier");
        tierEl.className = `badge badge-${(priority.priority_tier || "neutral").toLowerCase()}`;
        tierEl.textContent = priority.priority_tier;
        document.getElementById("drawerPriorityReason").textContent = priority.priority_reason;

        const optOutBtn = document.getElementById("optOutBtn");
        optOutBtn.disabled = lead.status === "opted_out";
        optOutBtn.querySelector("span").textContent =
            lead.status === "opted_out" ? "Already Opted Out" : "Mark Opted Out (DND)";

        const historyEl = document.getElementById("leadCallHistory");
        if (!calls.length) {
            historyEl.innerHTML = `<p class="empty-state">No previous calls recorded for this lead.</p>`;
        } else {
            historyEl.innerHTML = calls
                .map((c) => `
                    <div class="history-item">
                        <div class="history-item-head">
                            ${statusBadge(c.outcome)}
                            <span class="next-call-phone">${escapeHtml(formatDateTimeIST(c.called_at))}</span>
                        </div>
                        <p class="history-notes">${escapeHtml(c.notes)}</p>
                        ${c.follow_up_at ? `<div class="next-call-phone" style="margin-top:6px;">Follow-up: ${escapeHtml(formatDateTimeIST(c.follow_up_at))}</div>` : ""}
                        ${c.ai_summary ? `
                            <div class="history-ai-box">
                                <strong>AI Summary (${escapeHtml(c.suggestion_status || "pending")}):</strong>
                                ${escapeHtml(c.ai_summary)}
                                ${c.ai_next_action ? `<div><em>Next:</em> ${escapeHtml(c.ai_next_action)}</div>` : ""}
                            </div>
                        ` : `
                            <div style="margin-top:8px;">
                                <button type="button" class="btn btn-secondary btn-sm" data-analyze-call="${c.id}">
                                    Analyze with AI
                                </button>
                            </div>
                        `}
                    </div>
                `)
                .join("");
        }
    }

    function closeDrawer() {
        document.getElementById("drawerBackdrop").classList.add("hidden");
        document.getElementById("leadDrawer").classList.add("hidden");
        state.activeLeadId = null;
    }

    async function saveCall(triggerAi = false) {
        if (!state.activeLeadId) return;
        const errBox = document.getElementById("callFormError");
        const okBox = document.getElementById("callFormSuccess");
        errBox.classList.add("hidden");
        okBox.classList.add("hidden");

        const outcome = document.getElementById("callOutcome").value;
        const notes = document.getElementById("callNotes").value.trim();
        const interestOverride = document.getElementById("callInterestOverride").value || null;
        const dateVal = document.getElementById("followUpDate").value;
        const timeVal = document.getElementById("followUpTime").value;
        const followUpAt = combineISTDateTime(dateVal, timeVal);

        if (!notes) {
            errBox.textContent = "Please enter call notes before saving.";
            errBox.classList.remove("hidden");
            return;
        }
        if (outcome === "callback" && !followUpAt) {
            errBox.textContent = "Please select a follow-up date and time for a Callback outcome.";
            errBox.classList.remove("hidden");
            return;
        }

        const saveBtn = document.getElementById("saveCallBtn");
        const aiBtn = document.getElementById("saveAndAiBtn");
        saveBtn.disabled = true;
        aiBtn.disabled = true;

        try {
            // Step 1-4: Database-first save and confirmation
            const res = await apiFetch(`/api/leads/${state.activeLeadId}/calls`, {
                method: "POST",
                body: JSON.stringify({
                    outcome,
                    notes,
                    follow_up_at: followUpAt,
                    interest_level: interestOverride,
                }),
            });

            okBox.textContent = "Call saved to database. Call notes are preserved.";
            okBox.classList.remove("hidden");
            document.getElementById("logCallForm").reset();
            showToast("Call logged successfully.", "success");

            // Refresh dashboard and drawer history immediately
            const detail = await apiFetch(`/api/leads/${state.activeLeadId}`);
            renderLeadDrawer(detail);
            await refreshAllDashboard();

            // Step 5: Request Gemini suggestion separately if requested
            if (triggerAi && res.call && res.call.id) {
                await requestAiSuggestion(res.call.id);
            }
        } catch (err) {
            errBox.textContent = err.message;
            errBox.classList.remove("hidden");
        } finally {
            saveBtn.disabled = false;
            aiBtn.disabled = false;
        }
    }

    async function requestAiSuggestion(callId) {
        state.activeCallIdForAi = callId;
        const aiSection = document.getElementById("aiSection");
        const aiLoading = document.getElementById("aiLoading");
        const aiErrorBox = document.getElementById("aiErrorBox");
        const aiReviewForm = document.getElementById("aiReviewForm");
        const aiModeBadge = document.getElementById("aiModeBadge");

        aiSection.classList.remove("hidden");
        aiLoading.classList.remove("hidden");
        aiErrorBox.classList.add("hidden");
        aiReviewForm.classList.add("hidden");

        try {
            const data = await apiFetch(`/api/calls/${callId}/ai-suggestion`, {
                method: "POST",
            });
            aiLoading.classList.add("hidden");
            aiReviewForm.classList.remove("hidden");

            aiModeBadge.textContent = data.mode === "mock" ? "MOCK AI" : "Gemini AI";
            aiModeBadge.className = `badge ${data.mode === "mock" ? "badge-p1" : "badge-info"}`;

            const s = data.suggestion;
            document.getElementById("aiSummaryInput").value = s.summary || "";
            document.getElementById("aiInterestSelect").value = s.interest_level || "warm";
            document.getElementById("aiNextActionInput").value = s.next_action || "";
            document.getElementById("aiFollowUpDate").value = toDateInputValue(s.suggested_follow_up_at);
            document.getElementById("aiFollowUpTime").value = toTimeInputValue(s.suggested_follow_up_at);
        } catch (err) {
            aiLoading.classList.add("hidden");
            aiErrorBox.classList.remove("hidden");
            document.getElementById("aiErrorText").textContent = err.message;
        }
    }

    async function submitAiReview(action) {
        if (!state.activeCallIdForAi) return;
        const body =
            action === "reject"
                ? { action: "reject" }
                : {
                      action: "accept",
                      summary: document.getElementById("aiSummaryInput").value.trim(),
                      interest_level: document.getElementById("aiInterestSelect").value,
                      next_action: document.getElementById("aiNextActionInput").value.trim(),
                      suggested_follow_up_at: combineISTDateTime(
                          document.getElementById("aiFollowUpDate").value,
                          document.getElementById("aiFollowUpTime").value
                      ),
                      apply_to_lead: true,
                  };

        try {
            const res = await apiFetch(`/api/calls/${state.activeCallIdForAi}/ai-suggestion`, {
                method: "PATCH",
                body: JSON.stringify(body),
            });
            document.getElementById("aiSection").classList.add("hidden");
            showToast(res.message || "AI review saved.", "success");

            if (state.activeLeadId) {
                const detail = await apiFetch(`/api/leads/${state.activeLeadId}`);
                renderLeadDrawer(detail);
            }
            await refreshAllDashboard();
        } catch (err) {
            showToast(err.message, "error");
        }
    }

    // --- Event Listeners ---
    document.addEventListener("DOMContentLoaded", () => {
        if (window.lucide) {
            window.lucide.createIcons();
        }

        // Initial load
        refreshAllDashboard();

        // Navigation
        document.querySelectorAll(".nav-item[data-nav]").forEach((btn) => {
            btn.addEventListener("click", () => {
                document.querySelectorAll(".nav-item[data-nav]").forEach((b) => b.classList.remove("active"));
                btn.classList.add("active");
                const target = btn.dataset.nav;
                const dashView = document.getElementById("dashboardView");
                const histView = document.getElementById("historyView");

                if (target === "history") {
                    dashView.classList.add("hidden");
                    histView.classList.remove("hidden");
                    document.getElementById("pageTitle").textContent = "Call History";
                    loadGlobalHistory();
                } else {
                    histView.classList.add("hidden");
                    dashView.classList.remove("hidden");
                    document.getElementById("pageTitle").textContent =
                        target === "leads" ? "All Leads" : "Smart Call List";
                    if (target === "leads") {
                        document.getElementById("leadsTableSection").scrollIntoView({ behavior: "smooth" });
                    }
                }
                document.getElementById("sidebar").classList.remove("open");
            });
        });

        document.getElementById("mobileMenuBtn").addEventListener("click", () => {
            document.getElementById("sidebar").classList.toggle("open");
        });

        // Logout
        document.getElementById("logoutBtn").addEventListener("click", async () => {
            try {
                await apiFetch("/auth/logout", { method: "POST" });
            } finally {
                window.location.href = "/login";
            }
        });

        // Search & Filters
        let searchTimer = null;
        const globalSearchInput = document.getElementById("globalSearch");

        function applySearch() {
            state.q = globalSearchInput.value.trim();
            state.page = 1;
            const histView = document.getElementById("historyView");
            if (!histView.classList.contains("hidden")) {
                loadGlobalHistory();
            } else {
                loadNextCalls();
                loadLeadsTable();
            }
        }

        globalSearchInput.addEventListener("input", () => {
            clearTimeout(searchTimer);
            searchTimer = setTimeout(applySearch, 200);
        });

        globalSearchInput.addEventListener("search", () => {
            clearTimeout(searchTimer);
            applySearch();
        });

        globalSearchInput.addEventListener("keydown", (e) => {
            if (e.key === "Enter") {
                e.preventDefault();
                clearTimeout(searchTimer);
                applySearch();
                const histView = document.getElementById("historyView");
                if (histView.classList.contains("hidden")) {
                    document.getElementById("leadsTableSection").scrollIntoView({ behavior: "smooth" });
                }
            }
        });

        document.getElementById("filterStatus").addEventListener("change", (e) => {
            state.status = e.target.value;
            state.page = 1;
            loadLeadsTable();
        });

        document.getElementById("filterInterest").addEventListener("change", (e) => {
            state.interest = e.target.value;
            state.page = 1;
            loadLeadsTable();
        });

        // Sorting
        document.querySelectorAll("th.sortable").forEach((th) => {
            th.addEventListener("click", () => {
                const col = th.dataset.sort;
                if (state.sortBy === col) {
                    state.sortDir = state.sortDir === "asc" ? "desc" : "asc";
                } else {
                    state.sortBy = col;
                    state.sortDir = "asc";
                }
                loadLeadsTable();
            });
        });

        // Pagination
        document.getElementById("prevPageBtn").addEventListener("click", () => {
            if (state.page > 1) {
                state.page -= 1;
                loadLeadsTable();
            }
        });
        document.getElementById("nextPageBtn").addEventListener("click", () => {
            if (state.page < state.totalPages) {
                state.page += 1;
                loadLeadsTable();
            }
        });

        // Queue & History refresh
        document.getElementById("refreshQueueBtn").addEventListener("click", async (e) => {
            const btn = e.currentTarget;
            const label = btn.querySelector("span");
            btn.disabled = true;
            if (label) label.textContent = "Refreshing...";
            try {
                await refreshAllDashboard();
                showToast("Call queue and dashboard refreshed.", "success");
            } finally {
                btn.disabled = false;
                if (label) label.textContent = "Refresh";
            }
        });
        document.getElementById("refreshHistoryBtn").addEventListener("click", async (e) => {
            const btn = e.currentTarget;
            const label = btn.querySelector("span");
            btn.disabled = true;
            if (label) label.textContent = "Refreshing...";
            try {
                await loadGlobalHistory();
                showToast("Call history refreshed.", "success");
            } finally {
                btn.disabled = false;
                if (label) label.textContent = "Refresh";
            }
        });
        document.getElementById("toggleUpcomingBtn").addEventListener("click", () => {
            document.getElementById("upcomingList").classList.toggle("hidden");
        });

        // Delegate open-lead and analyze-call clicks
        document.body.addEventListener("click", (e) => {
            const leadBtn = e.target.closest("[data-open-lead]");
            if (leadBtn) {
                openLeadDrawer(Number(leadBtn.dataset.openLead));
                return;
            }
            const aiCallBtn = e.target.closest("[data-analyze-call]");
            if (aiCallBtn) {
                requestAiSuggestion(Number(aiCallBtn.dataset.analyzeCall));
            }
        });

        // Drawer controls
        document.getElementById("closeDrawerBtn").addEventListener("click", closeDrawer);
        document.getElementById("drawerBackdrop").addEventListener("click", closeDrawer);

        document.getElementById("optOutBtn").addEventListener("click", async () => {
            if (!state.activeLeadId) return;
            if (!confirm("Mark this lead as Opted Out (DND)? They will be permanently excluded from the calling queue.")) {
                return;
            }
            try {
                await apiFetch(`/api/leads/${state.activeLeadId}/opt-out`, { method: "POST" });
                showToast("Lead marked as Opted Out and removed from queue.", "success");
                const detail = await apiFetch(`/api/leads/${state.activeLeadId}`);
                renderLeadDrawer(detail);
                await refreshAllDashboard();
            } catch (err) {
                showToast(err.message, "error");
            }
        });

        document.getElementById("logCallForm").addEventListener("submit", (e) => {
            e.preventDefault();
            saveCall(false);
        });
        document.getElementById("saveAndAiBtn").addEventListener("click", () => saveCall(true));
        document.getElementById("retryAiBtn").addEventListener("click", () => {
            if (state.activeCallIdForAi) requestAiSuggestion(state.activeCallIdForAi);
        });

        document.getElementById("aiReviewForm").addEventListener("submit", (e) => {
            e.preventDefault();
            submitAiReview("accept");
        });
        document.getElementById("rejectAiBtn").addEventListener("click", () => submitAiReview("reject"));
        document.getElementById("clearAiDateBtn").addEventListener("click", () => {
            document.getElementById("aiFollowUpDate").value = "";
            document.getElementById("aiFollowUpTime").value = "";
        });
    });
})();
