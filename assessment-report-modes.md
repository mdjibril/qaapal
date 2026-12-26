# Assessment Report Modes & Oral Q&A Integration Task Plan

**Branch:** `feat/assessment-report-modes` (DO NOT MERGE TO `main` UNTIL USER CONFIRMS)

---

## 1. Context & Completed Work So Far

1. **Two Assessor Modes Added:**
   - **Criteria Guidance (Default):** Preserves dashboard prompt rules, industrial logbook tone, opening/closing times, candidate name usage, chronology, trade terminology, and inline PC mappings.
   - **Evidence-Only:** Strictly bases narrative on assessor's observation notes. Maps only selected practical PCs directly supported by those notes. Unsupported selected practical PCs are listed separately by code (not labeled as achieved).
2. **PC Code Truncation & Normalization:**
   - Added normalizers and hierarchical resolution (e.g., resolving `LO3:PC 1` / `LO3:PC 2` to `LO3:PC 3.1` / `LO3:PC 3.2`) in `file_utils.py`.
   - Prompt instructions inject exact copy-paste tags with no-renumbering rules in `prompt_builders.py`.
3. **Export & Portfolio Tracking Alignment:**
   - Word (.docx) export cleanses unsupported/summary blocks from narrative tables (`split_report_sections()`).
   - Portal history and `.txt` exports retain full details.
   - The report-mode-specific PC set is passed to `auto_track_portfolio_progress`; Evidence-only includes supported practical and knowledge PCs, while Criteria Guidance uses the selected PCs.
4. **Observation Notes Field Improvements:**
   - Added a collapsible writing guide in `dashboard.py` detailing physical action verbs vs. passive/verbal phrases to avoid.
   - Enhanced placeholder and tooltip with physical action formulas.
5. **Admin-only "Suggest PCs from Notes":**
   - Kept admin-only with enhanced NSQ-aligned evaluation prompt.
6. **Test Suite Status:**
   - Latest targeted validation: 25 tests pass across `test_prompt_builders.py`, `test_file_utils.py`, and `test_source_wiring.py`.

---

## 2. Completed: Knowledge PC Tagging & Oral Q&A Integration

### Background & Strategy
Assessors observe practical physical demonstrations during sessions, but theoretical/knowledge-based PCs cannot be demonstrated physically (or were limited by equipment/environment). The student completes a separate Oral Q&A record based on standard form **ARF04A** (`Oral Q & A Template.pdf`).

### Delivered Scope:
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
   - Knowledge PCs are included with the supported PCs passed to the existing portfolio tracker and linked to the assessment report.
   - The tracker currently records the existing generic `passed` status; a separate OQ assessment-method redesign remains deferred.
4. **Oral Q&A Word Export (`.docx`):**
   - The dashboard and report history generate and offer the **Oral Q&A Word document** modeled on ARF04A.
   - The form includes Candidate Name, Trainee Assessor Name, Counter Signing Assessor, and checked unit labels. The date appears with each signature line, as preferred.
   - Questions are pre-populated from each selected knowledge PC and use the preferred shortened identifier, such as `[Unit 7 - LO3:PC 3.4]`.
   - The Answer column is blank for written responses.
   - The form includes the note to avoid close or leading questions and signature lines for the learner, assessor, and IQAM, each with a date.

---

## 3. Implementation & Verification

### PC Selection — `components.py`
- `render_nos_selection` tracks PC types (`"practical"` vs `"knowledge"`) in session state (`f"{persistent_set_key}_types"` and `{prefix}type_{pc_val}`).
- Selected PCs show an inline **📚 Oral Q&A** toggle; practical remains the default.
- PC types sync to `result_list_key + "_types"`.

### Prompt Building — `prompt_builders.py`
- `build_dashboard_prompt()` accepts `knowledge_pcs`.
- With knowledge PCs selected, prompt guidance requests a natural ARF04A oral-questioning reference before the closing timestamp.
- Knowledge PCs are excluded from practical mapping; with no practical PCs, the narrative uses only the raw observation notes.

### Report Generation — `dashboard.py`
- Reads `current_selected_pcs_types` and splits selected PCs into practical and knowledge criteria.
- Sends only practical PCs for narrative mapping; knowledge PCs are never categorized as unsupported.
- Adds a separate Knowledge Criteria (Oral Q&A) summary section.
- In Evidence-only mode, combines supported practical PCs and knowledge PCs for export and tracking; Criteria Guidance uses the selected PC set.

### ARF04A Word Export — `file_utils.py`, `dashboard.py`, and `history.py`
- `export_oral_qa_to_word()` generates the ARF04A-style Word form.
- Each question includes its `Unit N - LO#:PC #` identifier and criterion text, with blank space for the answer.
- The form includes candidate and trainee assessor names, checked unit labels, the non-leading-question note, and signature/date lines.
- The dashboard and report history provide the Oral Q&A document download.

### Verification
- Tests cover knowledge-PC prompt behavior, dashboard mode/default wiring, and ARF04A document generation.
- Targeted validation: 25 tests passed across `test_prompt_builders.py`, `test_file_utils.py`, and `test_source_wiring.py`.

