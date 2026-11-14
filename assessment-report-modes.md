# Assessment Report Modes & Oral Q&A Integration Task Plan

**Branch:** `feat/assessment-report-modes` (DO NOT MERGE TO `main` UNTIL USER CONFIRMS)

---

## 1. Context & Completed Work So Far

1. **Two Assessor Modes Added:**
   - **Evidence-Only (Default):** Strictly bases narrative on assessor's observation notes. Maps only selected PCs directly supported by those notes. Unsupported selected PCs listed separately by code (not labeled as achieved).
   - **Criteria Guidance:** Preserves existing dashboard prompt rules, industrial logbook tone, opening/closing times, candidate name usage, chronology, trade terminology, and inline PC mappings.
2. **PC Code Truncation & Normalization:**
   - Added normalizers and hierarchical resolution (e.g., resolving `LO3:PC 1` / `LO3:PC 2` to `LO3:PC 3.1` / `LO3:PC 3.2`) in `file_utils.py`.
   - Prompt instructions inject exact copy-paste tags with no-renumbering rules in `prompt_builders.py`.
3. **Export & Portfolio Tracking Alignment:**
   - Word (.docx) export cleanses unsupported/summary blocks from narrative tables (`split_report_sections()`).
   - Portal history and `.txt` exports retain full details.
   - Portfolio tracking (`auto_track_portfolio_progress`) only counts evidenced criteria (`pcs_for_export_and_tracking`).
4. **Observation Notes Field Improvements:**
   - Added a collapsible writing guide in `dashboard.py` detailing physical action verbs vs. passive/verbal phrases to avoid.
   - Enhanced placeholder and tooltip with physical action formulas.
5. **Admin-only "Suggest PCs from Notes":**
   - Kept admin-only with enhanced NSQ-aligned evaluation prompt.
6. **Test Suite Status:**
   - All 44 tests in `tests/test_prompt_builders.py`, `tests/test_file_utils.py`, and `tests/test_database_fetch.py` pass.

---

## 2. Upcoming Task: Knowledge PC Tagging & Oral Q&A Integration

### Background & Strategy
Assessors observe practical physical demonstrations during sessions, but theoretical/knowledge-based PCs cannot be demonstrated physically (or were limited by equipment/environment). The student completes a separate Oral Q&A record based on standard form **ARF04A** (`Oral Q & A Template.pdf`).

### Agreed Design Decisions:
1. **Selection Option A (Assessor Tagging at Selection Time):**
   - In Step 2 (PC selector fragment in `components.py`), when a PC is checked, an inline toggle allows marking it as **📚 Knowledge** (Default is **🔧 Practical**).
   - Practical PCs are fed into the prompt for narrative observation mapping.
   - Knowledge PCs are excluded from practical narrative mapping and are **never** listed as "unsupported".
2. **Report Narrative Reference:**
   - When knowledge PCs are selected, the AI inserts a natural, paraphrased closing paragraph before the session closing time mark.
   - It references the accompanying Oral Questions & Answers record (**Ref: ARF04A**) attached to the report.
   - The paragraph does not list individual PC codes in the body text.
   - It appears in both the portal history/text and Word (.docx) export.
3. **Portfolio Tracking:**
   - Knowledge PCs are tracked as evidenced via **Oral Questioning (OQ)**.
4. **Oral Q&A Word Export (`.docx`) Generation (New Addition):**
   - Create an export feature to generate the **Oral Q&A Word document** matching the ARF04A structure.
   - The document will include:
     - Header: Candidate Name, Trainee Assessor Name, Counter Signing Assessor, Units and Elements counter checked, Date.
     - Questions & Answers table pre-populated with questions for each selected knowledge PC.
     - **Crucial requirement:** Each question must be prefixed with its identifier: `[Unit, LO, PC Number]` (e.g., `[ICT/CNT/007/L2 - LO3:PC 3.4] <Question text>`).
     - Blank Answer column / rows for the student to write their answers.
     - Form notes ("avoid close or leading questions").
     - Sign-off section: Learner's Signature & Date, Assessor's Signature & Date, IQAM's Signature & Date.

---

## 3. Implementation Blueprint for Resumption

### Step 1: `components.py`
- Update `render_nos_selection`:
  - Track PC types (`"practical"` vs `"knowledge"`) in session state (`f"{persistent_set_key}_types"` and `{prefix}type_{pc_val}`).
  - Display inline toggle (`📚 Knowledge`) next to selected checkboxes.
  - Sync types to `result_list_key + "_types"`.

### Step 2: `prompt_builders.py`
- Accept `knowledge_pcs` in `build_dashboard_prompt()`.
- Add prompt guidance directing the AI to insert a natural variation of the ARF04A oral questioning reference paragraph before the closing timestamp.

### Step 3: `dashboard.py`
- Retrieve `current_selected_pcs_types`.
- Split selected PCs into `practical_pcs` and `knowledge_pcs`.
- Exclude `knowledge_pcs` from narrative criteria tags.
- Update evidence-only categorization: `knowledge_pcs` are not labeled as unsupported.
- Update summary block with a dedicated Knowledge Criteria (Oral Q&A) section.
- Combine `supported_pcs + knowledge_pcs` into `pcs_for_export_and_tracking`.

### Step 4: Oral Q&A Word Export Generator (`file_utils.py` / `dashboard.py`)
- Implement function `generate_oral_qa_docx(student_name, assessor_name, date, knowledge_pcs, ...)`:
  - Produce a Word document modeled on `Oral Q & A Template.pdf` (Ref: ARF04A).
  - Format table questions with `[Unit, LO, PC Number] <Question/Prompt>`.
  - Add download button in UI alongside report export.

### Step 5: Verification & Tests
- Add unit tests for prompt building with knowledge PCs, PC categorization, and Oral Q&A docx generation.
- Run `pytest` to confirm 100% green test suite.

