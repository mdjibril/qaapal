# QAApal Agent Instructions

## Project and scope

- QAApal is an internal assessment app built with Streamlit and Supabase, alongside a static landing site in `landing/`.
- Preserve the existing stack and user workflows. Do not migrate frameworks or redesign unrelated areas as part of a scoped UI task.
- Treat the internal app as a practical assessment tool. It may share the landing and login/signup brand, but its layout should prioritize assessors’ work.
- Check the current implementation and existing design tokens before proposing changes. Do not assume plans or screenshots exactly match the current code.

## Brand design tokens

- `landing/style.css` is the source of truth for the QAApal/NSQAssessment visual tokens. Keep the existing light palette as the default across the landing page and auth screens.
- Light palette: paper `#f4f6f8`, paper tint `#eef1f5`, surface `#ffffff`, ink `#131a26`, soft ink `#49525f`, muted ink `#707b88`, rules `#dbe1e8` / `#b9c2cd`, blue `#1c4fd6` / `#143ca6`, stamp `#c0392b`, success `#1e7f43`, and manila `#efe8d9`.
- Use Archivo for display text, Public Sans for body text, and JetBrains Mono for technical codes. Do not substitute a new palette or font system without approval.
- Dark mode is an optional user preference, not the default. It must preserve semantic contrast and brand roles; it must not redefine the light palette or create a separate visual identity.
- Keep auth token mirrors in `auth_utils.py` aligned with the landing tokens. Preserve its darker muted-text value (`#596574`) on light surfaces for small-text contrast; use semantic variables instead of one-off literals when extending either theme.
- Landing and app auth run on separate subdomains. Preserve the `theme=light|dark` link handoff; do not add cookies, external storage, or database work for theme preference.

## Performance and data loading — required

The production app runs on a limited Railway resource budget. UI improvements must preserve lightweight production behavior.

- Preserve the existing Streamlit, Supabase, authentication/session, and query structure unless a change is separately justified and approved.
- Do not add eager loading, polling, N+1 queries, full-table reads, or repeated database calls on Streamlit reruns.
- Keep data user-scoped. Preserve existing lazy-loading, filtering, and caching patterns; never introduce a global cache for user-specific data.
- Load only the minimum auth-critical data during login. Defer dashboard and history queries until the authenticated user needs that screen.
- Styling-only changes must not add database work.
- Before changing behavior, record a comparable baseline for login and key screens: database calls, elapsed load time, data fetched, and Railway resource use. Verify the redesign does not regress it.
- Treat production logout as an observed issue, not proof that database load or UI is the cause. Investigate evidence; do not hide the issue with caching or change auth behavior without identifying and testing the cause.
- Do not run load tests or mutate production data without explicit approval.
- If a design appears to require heavier loading or more queries, stop and explain the tradeoff before implementing it.

## UI design and implementation

- Improve one agreed screen or workflow at a time. Preserve its behavior, data meaning, and existing product copy unless a change is approved.
- Prefer the project’s existing tokens and components over new one-off styles. Verify current brand tokens in `landing/style.css` before extending them.
- Use real product content and realistic data states. Do not invent metrics, testimonials, logos, or product claims.
- Keep UI changes compatible with Streamlit. Recommendations or examples for React or another stack do not authorize a framework migration.
- Design and verify responsive, keyboard-accessible states, including loading, empty, error, success, and permission states where applicable.
- Avoid brittle global CSS selectors when a narrower, reusable approach is available.
- Do not change database schemas, query semantics, authentication, payment behavior, or deployment architecture as a side effect of visual work.

## Using design skills

Use relevant skills in distinct stages; do not combine every skill in one undifferentiated pass or let conflicting skill defaults silently change the approved direction.

- `/impeccable`: UX/UI brief, critique, and final polish.
- `/ui-ux-pro-max`: research-backed design-system and UX options; treat results as recommendations to review.
- `/frontend-design`: develop a distinctive visual direction grounded in QAApal’s users and subject matter.
- `/hallmark redesign <target>`: only for a specifically named existing screen when requested; preserve its Streamlit implementation and surface conflicts before acting.
- `/dashboard-design`: dashboard-specific design and QA, not a mandate to redesign every app screen.
- `/frontend-ui-engineering`: implementation quality, accessibility, responsive behavior, and verification within the existing stack.
- `/better-interface`: post-change review. Report any unavailable companion review skills as “Not reviewed”; do not claim coverage that was not performed.

Use only skills actually available in the current agent session. If a needed skill cannot be loaded, say so and continue only with an approved fallback.

## Workflow and verification

1. Inspect the target screen, its user flow, relevant instructions, design tokens, and data-loading path.
2. For redesign work, establish the performance baseline and present a scoped design brief before implementation.
3. Implement an approved vertical slice; keep unrelated files and behaviors unchanged.
4. Run relevant project tests and inspect rendered results at desktop and mobile sizes. Report what passed and what could not be verified.
5. Update the detailed redesign plan in [planRedising.md](./planRedising.md) and the official roadmap in [plan.md](./plan.md) when the user asks for those documentation changes.