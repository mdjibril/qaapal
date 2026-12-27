# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

- Assessors preparing NSQ reports from candidate observation notes and selected performance criteria.
- Students creating personal statements mapped to competency standards.
- Supervisors or expert witnesses preparing testimony about observed candidate competence.

These audiences and workflows are documented in the current Streamlit page copy and role-filtered navigation.

## Product Purpose

QAApal supports NSQ assessment reporting and related competency statements. Users select performance criteria, provide role-specific evidence or notes, generate a draft with AI, and can save or download the result where the workflow supports it.

## Operating Context

The internal app is a Streamlit tool used to prepare candidate assessment reports, student statements, and witness statements. Dashboard inputs include candidate/session details and observation notes; the student and witness flows collect their respective identity, date, and reflection/observation information.

## Capabilities and Constraints

- The dashboard, personal statement, and witness statement are separate workflows with different inputs, generation behavior, and output handling.
- The app uses Streamlit and Supabase. Preserve existing authentication, role permissions, session state, and query semantics.
- Keep criteria data user-scoped where applicable and preserve existing filtering, lazy loading, and caching. Styling changes must not add database work.
- The dashboard includes admin-only assessment template controls. Navigation entries are role- and tier-dependent.
- Generated text requires human verification; preserve the current factual and evidence requirements.
- Do not run production load tests or mutate production data without explicit approval.

## Brand Commitments

- The internal app may be visually related to the landing and auth experience, but remains a practical assessment tool.
- The light palette and type tokens in `landing/style.css` are authoritative. Dark mode remains optional and is not the default.
- Preserve existing product copy, workflow meaning, and separate landing/app origins unless the user approves a change.

## Evidence on Hand

- Real UI copy and workflows in `dashboard.py`, `personal_statement.py`, and `witness_statement.py`.
- Shared role-filtered navigation and trade/level context in `main.py`.
- Current design tokens in `landing/style.css`.
- Product and performance constraints in `AGENTS.md` and `planRedising.md`.

## Product Principles

- Keep the three output workflows distinct while making their shared assessment context easy to recognize.
- Keep selected criteria and generated evidence grounded in the current assessment task.
- Keep AI output reviewable and preserve user control over saving and downloading.
