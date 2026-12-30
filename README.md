# NSQ Portal v1.1.0

A professional AI-powered assessment report generator for the National Skills Qualification (NSQ) framework. This application allows assessors to select Performance Criteria (PC) from a structured database and use Generative AI (Gemini, Groq, or OpenRouter) to synthesize professional technical narratives..

## 🚀 Features

- **Multi-Provider AI Integration:** Support for Google Gemini, Groq (Llama), and OpenRouter models.
- **Structured NOS Management:** Hierarchical selection of Trades, Units, Learning Outcomes, and Performance Criteria.
- **Automated Report Generation:** Real-time synthesis of observation narratives with mapped criteria summaries.
- **History & Export:** Full history of generated reports with one-click export to professional Word (.docx) documents.
- **Role-Based Access Control (RBAC):** Distinct views and permissions for Admin and Assessor roles via Supabase Auth.
- **Installable PWA:** One origin (`nsqassessment.com.ng` + `/app`) served behind nginx, installable to the home screen on mobile and desktop.

### 🛠️ Assessment Tools
- **Observation Reports:** Synthesis of professional technical narratives from assessor notes and selected Performance Criteria (PC).
- **Personal Statements:** Student-focused tool to convert self-reflections into formal first-person statements of competence.
- **Witness Testimonies:** Formal validation tool for supervisors and expert witnesses to provide evidence of candidate performance.
- **Workbook Generator:** Generates level-appropriate assessment workbooks — one question per performance criterion, with ideal answers and marking schemes.
- **Word Export:** One-click generation of standardized NSQ forms (CPN-ARF-02) using `python-docx`.

### 🤖 AI Intelligence & Routing
- **Hybrid AI Engine:** Seamlessly switches between **Google Vertex AI** (Platform tier) and **BYOK (Bring Your Own Key)** for Pro users.
- **Multi-Provider Support:** Native integration with Gemini 2.0/1.5, Groq (Llama 3.3), and OpenRouter.
- **Smart Mapping:** Proprietary prompting logic ensures inline mapping of Unit codes and PCs within the narrative.

### 💳 SaaS & Billing Logic
- **Freemium Model:** New users start with 5 free credits.
- **Platform Pass:** Monthly subscription via **Selar** integration for unlimited generations.
- **Credit Guard:** Automatic credit deduction and paywall intercepts to prevent data loss.
- **Automated Provisioning:** Webhook-driven (Edge Functions) subscription upgrades upon successful payment.

### 🔐 Security & Management
- **RBAC (Role-Based Access Control):** Granular permissions for Admins, Assessors, and Students.
- **Self-Healing Profiles:** Automatic initialization of user profiles and organization workspaces during first-time login.
- **Session Persistence:** Intelligent session restoration that recovers user roles and organization data even after server restarts.

## 🏷️ Release Notes

- **Current version:** `v1.1.0`
- **Highlights:** Fish farming NOS export parsing now supports mixed-case codes like `AqCS/FFA/007/L3`, the seed script supports `--file`, `--trade`, and `--level`, and history rows now display the report level next to the trade name. The new Workbook Generator produces level-appropriate assessment workbooks, the seed script now updates changed text and supports `--delete-missing`, and NOS hierarchy deletes cascade through levels, units, LOs, and PCs.

## 🛠️ Tech Stack

- **Frontend:** [Streamlit](https://streamlit.io/)
- **Backend/DB:** Supabase (PostgreSQL, Edge Functions, Auth)
- **Document Generation:** [python-docx](https://python-docx.readthedocs.io/)
- **AI Engines:** Google Vertex AI, Gemini API, Groq SDK, OpenRouter

## 📁 Project Structure

- `main.py`: Central orchestration and navigation.
- `dashboard.py`: Assessor observation workspace.
- `personal_statement.py` / `witness_statement.py`: Specialized statement generation modules.
- `account_settings.py`: User profile settings for name, phone number, and password updates.
- `subscription_page.py`: Billing and plan management UI.
- `history.py`: Database retrieval and document re-exporting.
- `auth_utils.py`: Authentication, session finalization, and secret management.
- `database.py`: Data access layer for trade and NOS data.
- `ai_utils.py`: Modular router for different AI providers.
- `file_utils.py`: Standardized Word document formatting logic.

## ⚙️ Setup

1. **Clone the repository:**
   ```bash
   git clone https://github.com/mdjibril/qaapal.git
   ```
2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```
3. **Configure Secrets:**
   Create a `.streamlit/secrets.toml` file with your Supabase credentials:
   ```toml
   [connections.supabase]
   PROJECT_URL = "https://your-project-id.supabase.co"
   ANON_KEY = "your_supabase_anon_key"
   SERVICE_ROLE_KEY = "your_supabase_service_role_key"
   
   [vertex_ai]
   service_account_json = '{"your": "json_here"}'
   
   [payments]
   selar_link = "https://selar.co/your-link"
   selar_lifetime_link = "https://selar.co/your-lifetime-link"
   
   [SITE_URL]
   "https://nsqassessment.com.ng/app"
   ```
4. **Initialize Database:**
   - Copy the contents of `setup_full_db.sql` and run them in the **SQL Editor** of your Supabase dashboard.
   - Enable RLS or set up policies as required.
5. **Seed Data:**
   Set your database environment variables and run the seed script to populate the NOS criteria:
   ```bash
   python seed.py
   ```
   Useful targeted seeding commands:
   ```bash
   python3 seed.py --file "data/level-3/NOS ICT Web Development L3.json"  # Seed one exact NOS file
   python3 seed.py --file "data/level-3/"  # Seed every NOS JSON file in a level folder
   python3 seed.py --trade "ICT Web Development"  # Seed every NOS file for one trade
   python3 seed.py --trade "ICT Web Development, Autobody Works, Fish Farming"  # Seed multiple trades
   python3 seed.py --trade "ICT Web Development" --level 3  # Seed only Level 3 for that trade
   python3 seed.py --trade "ICT Web Development, Autobody Works" --level 3  # Seed Level 3 for multiple trades
   ```

   The seed script syncs existing records too: if a unit title, learning outcome description, or performance criterion description changed in the JSON, re-running it updates the matching row in Supabase.
   To also delete records that no longer exist in the JSON, add `--delete-missing` to the same command:
   ```bash
   python seed.py --delete-missing                                                        # Sync the whole data directory
   python seed.py --file "data/level-3/NOS ICT Web Development L3.json" --delete-missing  # One NOS file
   python seed.py --file "data/level-3/" --delete-missing                                 # Every NOS JSON file in a level folder
   python seed.py --trade "ICT Web Development" --delete-missing                           # Every level of one trade/course
   python seed.py --trade "ICT Web Development, Autobody Works, Fish Farming" --delete-missing  # Multiple trades/courses
   python seed.py --trade "ICT Web Development" --level 3 --delete-missing                 # One level of one trade/course
   python seed.py --trade "ICT Web Development, Autobody Works" --level 3 --delete-missing  # One level of multiple trades/courses
   ```
6. **Run the app (local dev):**
   ```bash
   streamlit run main.py
   ```

   Or run the full production stack (nginx + Streamlit) locally with Docker:
   ```bash
   docker build -t nsq .
   docker run -p 8080:8080 \
     -v "$(pwd)/.streamlit/secrets.toml:/app/.streamlit/secrets.toml:ro" \
     nsq
   # Landing:  http://localhost:8080/
   # App:      http://localhost:8080/app
   # Health:   http://localhost:8080/healthz
   ```

## 🧪 Running Tests

Tests live in the `tests/` directory and are collected by `pytest`. The `pytest.ini` file already sets `testpaths = tests` and adds the repository root to the Python path, so you can run the commands below from the repository root.

### Run everything

```bash
pytest
```

or

```bash
python3 -m pytest
```

### Run one test file

```bash
python3 -m pytest tests/test_ai_policy.py
python3 -m pytest tests/test_prompt_builders.py
python3 -m pytest tests/test_file_utils.py
```

### Run a single test

```bash
python3 -m pytest tests/test_ai_policy.py::AiPolicyTest::test_free_tier_policy
```

### Filter tests by name

```bash
python3 -m pytest -k prompt
```

### Useful flags

- `-v` — verbose output, one line per test.
- `-q` — quiet output, summary only.
- `--lf` — re-run only the tests that failed in the last run.
- `-k <substring>` — run only tests whose names contain the substring.

### Manual API connectivity check

The API verifier is a standalone script and is **not** part of the pytest suite, because it needs live credentials and network access:

```bash
python3 scripts/verify_api_connections.py
```

### Test layout

- `tests/helpers.py` — shared NOS fixture loader and fake Supabase client.
- `tests/test_ai_policy.py` — AI access-policy rules.
- `tests/test_prompt_builders.py` — prompt content rules for dashboard, personal, and witness flows.
- `tests/test_file_utils.py` — report parsing and unit-code helpers.
- `tests/test_workbook_utils.py` — workbook normalization and validation.
- `tests/test_workbook_access.py` — workbook generation access rules.
- `tests/test_workbook_documents.py` — Word document export.
- `tests/test_database_fetch.py` — database NOS and trade-level fetching (mocked).
- `tests/test_source_wiring.py` — source-level wiring checks.

## 🛠️ Database Maintenance

- Apply `supabase/migrations/20261124_ai_credit_buckets.sql` before deploying the split credit-balance code. The old combined amount cannot be split exactly, so migration assigns up to five existing credits to the free bucket and the remainder to purchased credits while preserving the visible total. Enterprise rows with the legacy `999999` unlimited marker and no recorded purchases are reset to five free credits and zero purchased credits; Enterprise access itself remains unlimited. Depleted accounts retain their existing seven-day refill schedule. The migration creates the atomic credit and payment RPCs.
- The old `credits_balance` column remains a synchronized total for compatibility. Free reports refill to five every seven days independently; generation consumes free reports first, then purchased reports.
- The Selar bridge must forward a stable payment reference as `transaction_id`, `transaction_reference`, `reference`, or `order_id` for credit-pack fulfillment. The webhook returns an error if a successful credit-pack payment has no reference; duplicate references are only granted once.
- If signup marketing fields are not showing up in `user_profiles`, verify the `on_auth_user_created` trigger in the Supabase SQL Editor.
- The trigger function should store `marketing_source`, `primary_trade`, `monthly_report_volume`, and `assessor_role` from `auth.users.raw_user_meta_data`.
- If the trigger looks outdated, re-run the patched function and trigger definition from the SQL Editor instead of re-running the full database setup script.
- User profile updates now live in **Account Settings**. Use that page to change your display name, phone number, or login password.
- When seeding a specific NOS file, use `--file`; when you want a whole trade, use `--trade`; when you want one level, add `--level`.
- Deleting a trade cascades through `trade_levels` → `units` → `learning_outcomes` → `performance_criteria` when the NOS foreign keys use `ON DELETE CASCADE`. If deletion fails with a `23503` foreign key error, run the migration-safe cascade block in `setup_full_db.sql` (the `ALTER TABLE public.units ...` section).

## 🚂 Deployment on Railway.io

1. **Create a new Project:** Link your GitHub repository to Railway.
2. **Configure Variables:** Add the following environment variables in the Railway dashboard. Note the use of `__` to match Streamlit's secrets structure:
   - `connections__supabase__PROJECT_URL`
   - `connections__supabase__ANON_KEY`
   - `connections__supabase__SERVICE_ROLE_KEY`
   - `vertex_ai__service_account_json`
   - `payments__selar_link`
   - `payments__selar_lifetime_link`
   - `BRIDGE_SECRET` (For webhook security)
3. **Build & Start:** Railway detects the `Dockerfile` and runs `CMD ["/app/start.sh"]` (nginx reverse proxy + Streamlit). Leave the **Custom Start Command** empty — startup is already defined in the Dockerfile.
4. **Healthcheck:** Set the healthcheck path to `/healthz`.
5. **Networking:** expose port **8080** (nginx). Add your custom domain(s) (e.g. `nsqassessment.com.ng`) and create the DNS CNAME record Railway provides.

### 💡 Tips for Production
- Ensure the `SERVICE_ROLE_KEY` is kept private and only used on the server side.
- Configure the `SITE_URL` in Supabase Auth settings to match your production domain for correct password reset and email confirmation redirects.
- Keep the `BRIDGE_SECRET` synced between Railway and your Payment Webhook (GAS or Supabase Edge Function).
