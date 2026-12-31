# Transition NSQ Assessment to Freemium SaaS + BYOK Model

This document outlines the technical implementation plan to transition the NSQ Assessment Streamlit application into a scalable SaaS product. The plan introduces a Freemium model with a BYOK (Bring Your Own Key) upgrade path, while future-proofing the database to support B2B Enterprise organizations later.

> **Redesign is complete.** The single-origin PWA + worksheet-theme UI work (nginx reverse proxy, one domain, installable PWA) is tracked separately in `planRedising.md` and is shipped.

## Status Legend

- `[x]` — Completed.
- `[ ]` — Pending or deferred. All open items are consolidated in [Backlog](#backlog--future-work).

---

## Phase 1 — Infrastructure, Database & UI

> **Free Tier & Exemptions**
> - [x] New users get **5 free reports**.
> - [x] `admin` roles have unlimited generations.
>
> **Landing Page Platform**
> - [x] Pure **HTML/CSS** is used for the landing page.
>
> **Paywall UX**
> - [x] Use **`st.dialog`** when a user clicks "Generate" with 0 credits, so they don't lose typed text (via Session State persistence).
>
> **Payment Processor (Nigeria/Africa)**
> - Recommend **Paystack** (owned by Stripe) as the easiest to set up in Nigeria, accepting international cards. For strictly US/UK clients, **Lemon Squeezy** or **Paddle** (Merchant of Record) are alternatives.

### Database Architecture (Supabase)

- [x] **New Table: `organizations`** — `id`, `name`, `subscription_tier` (enum), `master_api_key`, `credits_balance` (default 5).
- [x] **Update Table: `user_profiles`** — add `org_id` and `org_role`.
- [x] **Database Triggers** — auto-create a personal organization on signup (`subscription_tier = 'free'`, 5 credits, linked `org_id`).
- [x] **Row Level Security (RLS)** — organizations readable only by linked members; updates restricted to org admins or app superadmins.

### Authentication & Onboarding

- [x] Refactor `login_form()` to use `st.tabs(["Login", "Sign Up"])`.
- [x] Implement `supabase.auth.sign_up()` in the "Sign Up" tab.
- [x] Auto-fetch `org_id` and role into session state to bypass admin approval.
- [x] Set `email_redirect_to` correctly for signup confirmation emails.
- [x] Add Organization Name, Marketing Source, and Sector segmentation fields.
- [x] Real-time password confirmation matching.
- [x] Real-time visual password strength meter with suggestions.
- [x] Mandatory Terms of Service consent checkbox.
- [x] Forgot Password flow via `supabase.auth.reset_password_for_email()`.

### Application Logic & UI

- [x] **Sidebar Billing Widget** — plan and remaining credits indicator.
- [x] **API Key Inheritance Logic** — hide "📡 AI Provider Settings" by default; free tier uses platform key; paid tier shows BYOK inputs; `org.master_api_key` overrides BYOK.
- [x] **Paywall / Generation Block** — intercept "Generate & Finalize"; query credits and tier; disable generation with a paywall prompt at 0 credits; deduct 1 credit on success.
- [x] **`subscription_page.py`** — plan/expiry/renewal/credit management page.

---

## Phase 2 — Production Readiness

- [x] **CLI Setup (Ubuntu)** — install Supabase CLI and authenticate.
- [x] **Project Linking** — link local repo to the Supabase project ref.
- [x] **Secret Management** — set `BRIDGE_SECRET` via `supabase secrets set`.
- [x] **Edge Function Deployment** — deploy `selar-webhook` (`--no-verify-jwt`).
- [x] **Real Selar Integration** — replace mock payment dialogs with hosted checkout and API.
- [x] **Vertex AI Transition** — support the Platform Tier via the GCP credit balance.
- [x] **Service Account Management** — parse GCP service-account JSON from secrets.
- [x] **API Key Rotation** — rotate platform keys to mitigate rate limits.
- [x] **Payment Automation Bridge** — Google Apps Script to monitor Gmail for Selar/Paystack "New Sale" emails.
- [x] **Webhook Relay Debugging** — refine GAS parsing and verify end-to-end fulfillment.
- [x] **Payment UX** — configure Selar redirect URL to return users to the app after purchase.
- [x] **Hybrid Provider Routing** — support both simple API keys (BYOK/Groq/OpenRouter) and IAM auth (Vertex AI).
- [x] **Credit Guard UX** — disable generation buttons and show contextual warnings at 0 credits.
- [x] **AI Router Stability & Vertex AI Scope Fixes** — robust routing and correct OAuth scopes.
- [x] **Database Indexing** — GIN trigram and B-tree indexes for search/sort.
- [x] **Lazy Loading & Caching** — metadata-first history fetch with session-state caching.
- [x] **Enhanced Progress UX** — use `st.status` for granular generation feedback.

### Landing Page & App Integration

- [x] **Feature Status** — mark Pro and Enterprise as "Coming Soon" and handle interim routing.
- [x] **DNS Configuration** — point DomainKing nameservers to Netlify; verify CNAME and TXT records.
- [x] **CTA Implementation** — link landing "Get Started" buttons to the Streamlit URL with `?intent=signup`.
- [x] **Deep Linking Logic** — handle `intent=signup` and `type=recovery` in `main.py`.
- [x] **Auth Synchronicity** — use Supabase JS on the landing page to toggle "Login" vs "Dashboard" based on session.
- [x] **SEO & Metadata** — align OpenGraph tags and canonical URLs across landing and app.

---

## Phase 3 — Output Refinement & Quality Assurance

Prompt engineering overhaul — shift the AI persona from "storytelling" to "process-documentation" for audit-ready, NSQ-compliant reports.

- [x] **Enforce the "HOW" (Physical Action Rule)** — every PC-mapped sentence contains a verb of physical action or a specific technical interaction.
- [x] **Eliminate Assessor Bias (Silent Observer Constraint)** — record only the candidate's independent decisions, actions, and corrections.
- [x] **Humanize Linguistic Patterns (Assessor Log Persona)** — industrial, professional, brief, factual; forbid AI transition words and flowery adjectives.
- [x] **Ground in "Trade Context" (Trade-First Anchoring)** — prioritize trade-specific nouns over generic pedagogical terms.
- [x] **Reverse-Engineer the PC (Compliance First)** — describe the minimum action needed to prove each specific criterion.

---

## Phase 3.1 — Super Admin UI & Controls

- [x] **System Overview Dashboard** — active users, organizations, total reports, aggregated API usage.
- [x] **Organization & User Management** — view tiers and credit balances; adjust credits, upgrade/downgrade tiers, manage access.
- [x] **API & Routing Controls** — monitor provider health and override global fallback models.
- [x] **Audit Logs & QA Viewer** — review recent generated reports to QA the Field Auditor prompt.
- [x] **Payment & Webhook Logs** — view incoming webhooks to diagnose stuck upgrades.

---

## Phase 3.2 — User Experience & Utility Updates

- [x] **Auto-Renewing Credits** — replenish 5 free credits every 7 days (lazy evaluation on login/generation).
- [x] **Bulk Report Download (ZIP)** — filter by date, select in bulk, download as ZIP.
- [x] **AI Disclaimer UI** — visible `⚠️ AI can make mistakes` caption below the Generate button.
- [x] **Refine Remaining System Prompts** — apply the Field Auditor persona to Personal and Witness Statements.
- [x] **Security & Data Integrity** — input sanitization, prompt-injection defenses, and DB CHECK constraints.
- [x] **NSQ Role Tracking** — QAA/IQA/EQA role dropdown on signup, linked to `user_profiles`.
- [x] **Product Feedback Widget** — 👍/👎 with optional comment after generation.
- [x] **Strict Pre-Generation Validation** — require Candidate Name, Timeline, Atmosphere, and Observation Notes.

---

## Phase 5 — Small & New Features

> **Design Notes:**
> - Keep DB indexes: `idx_reports_created_by` and `idx_reports_created_at`.
> - Prioritize lightweight queries, minimal `st.session_state`, explicit DB sorting/filtering, no large in-process caches.

- [x] Add assessor name to report expander titles for admin views.
- [x] Add a `Sort By` dropdown to History (Date, Student Name, Assessor) applied at the query level.
- [x] Add History filters for `Unit Code` and `Trade Name` without loading all records into memory.
- [x] Add a progress bar for the current unit showing selected vs. total PCs.
- [x] Add a subscription progress bar on "My Subscription" showing days remaining.
- [x] Refactor session-state initialization into a single helper and shared key manager.
- [x] Encapsulate top-level `main.py` UI logic in a single entrypoint function.
- [x] Add a stateless retry decorator for DB calls to handle transient connection resets.

---

## Security Verification

- [x] **IDOR Review — History Reads** — scoped list queries by `created_by = user_id`.
- [x] **IDOR Fix — Lazy Content Fetch** — ownership enforcement on lazy report content.
- [x] **IDOR Fix — Bulk ZIP Export** — ownership enforcement on bulk download.
- [x] **IDOR Review — Delete Operations** — scoped delete for non-admin users.
- [x] **RLS Fix — Witness Statement Inserts** — `WITH CHECK (auth.uid() = created_by)`.
- [x] **Login Page Security Review** — login, signup, reset, session finalization, and logout.
- [x] **Session Cross-Reference Fix** — removed caching from the user-scoped Supabase client.
- [x] **Session State Isolation** — clear old session state in `finalize_session()`.
- [x] **Auth Consistency Check** — valid auth requires matching `user_session` and `supabase_session`.
- [x] **Verification Command** — `python3 -m py_compile` across core modules.

---

## Phase 6 — QA Assessor Growth & Retention

### Tier 1 — High Impact

- [x] **Student Portfolio / Progress Tracker** — `student_portfolios` + `student_pc_progress` tables, portfolio dashboard, PC progress matrix, create/delete (admin-only).
- [x] **Voice Dictation for Observation Notes** — `st.audio_input` with Gemini transcription (admin-only).
- [x] **Evidence Matrix Auto-Mapper** — "Suggest PCs from Notes" returns a JSON array and pre-selects PCs (admin-only).
- [x] **Assessment Templates / Quick Start** — `assessment_templates` table; save/load PC selections (admin-only).

### Tier 2 — Medium Impact

- [x] **PWA / Mobile-Optimized Layout** — responsive mobile CSS in `main.py`; installable landing PWA (`manifest.json` + `sw.js` + icons). PWA scope is currently `nsqassessment.com.ng` only.
- [x] **Bulk CSV Import for Cohorts** — CSV upload, preview, batch-create student portfolios, per-row error reporting (admin-only).

---

## Phase 7 — Sustainable AI Monetization & Cost Recovery

> **Critical driver:** the Google Cloud $300 trial credit was exhausted, killing the Vertex AI platform key for free users.

### Tier 1 — Revenue Gate & Provider Cutover

- [x] **Decouple Free Tier from Vertex AI** — free tier routes through platform Gemini (`INTERNAL_AI_KEY`) with Groq/OpenRouter fallback; strict 5-credit cap.
- [x] **AI Credit Packs** — Selar products for 20/150/400 reports; "Buy AI Credits" buttons; admin top-up.
- [x] **Paywall Enforcement** — free credits at 0 → paywall with "Buy Credits" + "Upgrade" paths; `st.dialog` UX retained.

### Tier 2 — Paid Tier AI Quotas

- [x] **Attach AI quotas to paid tiers** — `platform_pass` BYOK-only; `lifetime`/`enterprise` unlimited platform fallback; `free` weekly credit balance.
- [x] **Unified consumption** — `consume_ai_credit(org_id, tier, using_byok)`.
- [x] **BYOK as the scalable path** — paid users paste their own key; platform fallback is tier-dependent.
- [x] **Quota tracking columns** — `ai_quota_used` + `ai_quota_reset_at`.
- [x] **Platform Pass entitlements** — BYOK only, no bundled quota, credit packs hidden.
- [x] **Credit pack visibility** — shown for Free and Lifetime; hidden for Platform Pass.

### Tier 3 — Landing Page & Pricing Alignment

- [x] **Update landing page** — cap the free tier, surface credit packs, update calculator and FAQ.
- [x] **Update subscription page** — separate AI balance/quota from platform access.
- [x] **Split free and purchased balances** — refill free to 5 weekly, consume free first, atomic RPCs.
- [x] **Provider cost documentation** — `gemini-3.5-flash` (platform) and `google/gemini-3.5-flash-lite` (OpenRouter fallback).

### Tier 4 — Automation (completed portion)

- [x] **Payment transaction storage** — `payment_transactions` table with unique `provider_reference`.
- [x] **Atomic credit fulfillment** — `grant_purchased_ai_credits` DB function (insert + credit update together).
- [x] **Selar edge function (credit packs)** — classify 20/150/400-report products and fulfill idempotently.

---

## Phase 8 — NOS Assessment Workbook & Instructor Guide Generator

Generate, from the sidebar-selected NOS trade and level, a **Student Workbook** (questions only) and an **Instructor Guide** (questions + ideal answers + marking schemes) as Word documents.

- [x] **Input** — read `selected_trade_id`/`selected_trade_level_id`; load NOS via cached `fetch_nested_nos`; show trade/level/unit/PC counts; keep data local to the request.
- [x] **Access rules** — hidden from free users; Platform Pass requires BYOK; Lifetime/Enterprise get BYOK or platform fallback.
- [x] **Generation** — one item per `pc_code`; varied question types; level-appropriate language; canonical structured item list; single source for both documents; consume one credit on success.
- [x] **Output documents** — Student Workbook (questions + 8-line answer space) and Instructor Guide (answers + rubrics), exported via `BytesIO` as `.docx`.
- [x] **Constraints** — never skip a PC; specific answers; identical question text across documents; validate JSON before creating documents.
- [x] **Persistence** — `workbooks` table + RLS; save/load/delete with owner checks; regenerate locally without AI.
- [x] **Implementation structure** — `workbook_generator.py`, `workbook_utils.py`, and `file_utils.py` export helpers.
- [x] **Verification** — PC count matches, questions identical, no answers leaked into the Student Workbook, no credit consumed on failed validation.

### Sample Generation Prompt

> You are an expert curriculum developer and instructional designer specializing in vocational and technical education. Ingest the selected National Occupational Standards (NOS) data and generate one canonical assessment-item list for two documents: a **Student Workbook (Questions Only)** and an **Instructor Guide (Questions, Answers, and Marking Schemes)**.
>
> For every `pc_code`, generate exactly one level-appropriate assessment item, varying type by competency nature (Direct, Scenario-Based, Step-by-Step, Diagrammatic, or Narrative), aligned to `level` (Level 2 foundational; Level 3 analytical).
>
> Never skip a PC; reference real-world technologies, standards, and safety laws; keep question text identical across documents. Return structured JSON with `unit_code`, `lo_num`, `pc_code`, `question_type`, `question`, `weight`, `ideal_answer`, and `marking_scheme` per item.

---

## Phase 9 — Assessment Report Modes & Oral Q&A Integration

- [x] **Report generation modes** — Criteria Guidance is the default; Evidence-only maps practical PCs supported by observation notes and separately lists unsupported practical PCs.
- [x] **Exact PC mapping** — normalize truncated or malformed AI tags to the selected PC's exact unit, LO, and PC code.
- [x] **Practical / Knowledge PC selection** — classify selected PCs in the NOS selector; keep knowledge PCs out of practical mapping and exclude them from unsupported lists.
- [x] **Knowledge-only observation report** — when no practical PCs are selected, generate the observation narrative only from raw observation notes without mapping knowledge PCs.
- [x] **Report output alignment** — add mode-appropriate PC summaries; retain full details in report history/text while excluding unsupported and summary blocks from the Word narrative table.
- [x] **ARF04A Oral Q&A report reference** — include the oral-questioning reference in the narrative when knowledge PCs are selected and save knowledge PC details with the assessment report.
- [x] **ARF04A Word form** — generate the Q&A document with assessor details, Unit N identifiers, one question row per knowledge PC, answer space, form guidance, and signature/date lines; provide downloads from generation and history.
- [x] **Observation note support** — provide physical-evidence writing guidance and the admin-only PC suggestion tool.
- [x] **Portfolio tracking integration** — include the mode-appropriate PCs in the existing tracker. Knowledge PCs use the generic `passed` status; a separate OQ tracking redesign remains deferred.
- [x] **Verification** — 25 targeted tests passed across report prompt, file utility, and source-wiring tests.

---

## Backlog — Future Work

### Payments & Billing

- [ ] **Real Monnify Integration** — transition from Selar to Monnify Web SDK/API once business registration is complete.
- [ ] **Selar webhook auto-credit (credit packs)** — currently relayed by the Gmail bridge; migrate to direct webhook.
- [ ] **Selar subscription transaction references** — record `payment_transactions` rows for subscription payments.
- [ ] **Refund/chargeback handling** — reversal path keyed by original provider reference.
- [ ] **Check Payment Status button** — refresh webhook/payment state from Supabase.

### Analytics & Monitoring

- [ ] **AI usage event tracking** — `ai_usage_events` table with provider, model, credential source, tokens, and cost.
- [ ] **Usage analytics & alerts** — per-org spend, quota-exhaustion alerts, provider rate-limit alerts (70/85/100% thresholds).

### Report Enhancements

- [ ] **Export to PDF** — via `reportlab` or headless browser, for orgs that mandate PDF.
- [ ] **Report status badge** — Draft/Finalized indicator in history.
- [ ] **Word Count / Paragraph Count** — report metadata in history results.
- [ ] **Photo & Video Evidence Attachments** — requires Supabase Storage setup.

### Workflows & Quality Assurance

- [ ] **IQA / EQA Review Workflow** — `report_reviews` table with reviewer, status, timestamp, comments (approve/reject).
- [ ] **QR Code Student ID Integration** — scan a badge to open the student portfolio and start an assessment.

### Offline & Mobile

- [ ] **Offline-First Mode** — IndexedDB + service worker for offline form filling with sync, for remote assessment centers.

### Workbook Enhancements

- [ ] **Upload/paste NOS JSON** — support JSON input beyond the existing database-backed workflow.
- [ ] **Visible question weights** — reintroduce weights and total marks when scoring is required.

### Miscellaneous

- [x] **Add 4 more OpenRouter models** — expanded the BYOK model dropdown with 4 premium OpenRouter models and added a premium fallback rotation for eligible users.
- [ ] **Sidebar Help button** — quick link to WhatsApp support.

---

## Completed Phases Summary

| Phase | Status | Description |
|-------|--------|-------------|
| Phase 1 | ✅ Complete | Infrastructure, database schema, auth, freemium model |
| Phase 2 | ✅ Complete | Production readiness, Selar integration, Vertex AI, credit guard |
| Phase 3 | ✅ Complete | Prompt engineering overhaul, Field Auditor persona |
| Phase 3.1 | ✅ Complete | Super Admin dashboard, org/user management, API controls |
| Phase 3.2 | ✅ Complete | Auto-renewing credits, bulk ZIP, AI disclaimers, feedback widget |
| Phase 5 | ✅ Complete | Small features: sorting, filters, progress bars, session refactor |
| Security | ✅ Complete | IDOR fixes, RLS policies, session isolation, auth consistency |
| Phase 6 | 🚧 Partial | Tier 1–2 complete; review workflow, PDF, offline, QR moved to backlog |
| Phase 7 | 🚧 Partial | Tiers 1–3 complete; Tier 4 automation moved to backlog |
| Phase 8 | ✅ Complete | Workbook Generator core; JSON upload + weights deferred |
| Phase 9 | ✅ Complete | Assessment report modes, knowledge-PC handling, and ARF04A Oral Q&A integration |
| Redesign | ✅ Complete | Single-origin PWA + worksheet-theme UI (see `planRedising.md`) |
| Backlog | ⏳ Open | Payments, analytics, report enhancements, workflows, offline |
