---
version: 1
slug: "dashboard-py"
primary_target: "dashboard.py"
related_targets: ["main.py","witness_statement.py","personal_statement.py"]
---

## Surface brief

Mode: Operate. Scope: the shared sidebar and the dashboard, witness statement, and personal statement forms. Assessors, witnesses, and students use these distinct workflows to select criteria, record role-specific evidence, generate drafts, and review or save outputs. Preserve each workflow's data meaning, copy, role permissions, Streamlit behavior, and lazy data loading. The unmeasured runtime and Railway baseline remains unverified; this styling-led change must add no database work.

## Direction contract

THESIS: Keep the three distinct forms coherent through one visible work sequence, without turning them into a locked wizard or a generic dashboard.

OWN-WORLD: Use the existing QAApal paper, white work surface, ink, ruled borders, blue actions, and Archivo/Public Sans/JetBrains Mono tokens. Navigation and section labels should feel like an assessment worksheet.

STORY: Users recognize the active workflow, understand its sequence from context through criteria and evidence to output, and retain control over review and save/download.

FIRST VIEWPORT: Keep task-grouped navigation and existing context controls in the left sidebar. On each page, place a narrow vertical section rail beside the page title and working form; keep the first task section and its primary action visible without implying completion.

FORM: “Section spine,” option 1 of 3; seed: 28249bce0137f414 (Operate).

FINISH: "unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance"
