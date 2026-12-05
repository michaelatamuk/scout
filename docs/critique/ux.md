# UX critique

**Reviewer role:** UX/design
**Verdict:** strong conceptual spine, not build-ready UX. Fix six blockers before pixel work; prototype Today, onboarding, fit explanation, and tailoring.

## Blockers

1. **Onboarding ends in an empty Today.** The IL pack is mostly assisted, GeekTime is disabled news RSS, and Comeet needs a token. The first brief can be empty. Make demo-first default, label sources by behavior, and make "paste a job URL" the primary CTA.
2. **Score semantics contradict themselves.** The mock shows 82 strong with a must-have gap; the rule caps at 49 stretch. Show "potential" and "ready" scores, rank must-have-pass first, and allow correcting a false must-have.
3. **Today is a dashboard.** Source health, counts, and card grids dominate. Make it a page-of-the-day: 3–5 items, effort estimate, a session counter, a done state, deferral; source health in a quiet footer.
4. **Approval friction is excessive.** Four confirmations for one application, a payload hash as headline. Use one review + one deliberate Approve & export for exports; keep the second gate for send/submit; move the hash into details.
5. **Hebrew/RTL is P1 but core.** Bundled/system Hebrew-capable fonts, RTL-correct posting/diff/export are P0; UI chrome can stay English. Test a real Hebrew CV.
6. **Contrast failures.** Clay text on paper ≈4.2:1, ochre ≈2.5:1. Split accent tokens from text-safe tokens; warnings use ink + icon + clay rule; add token-contrast tests.

## Should-change

- Onboarding: accept the confident 80%, review the 3 lowest-confidence items; show "check this" instead of `0.82`; support multiple CVs; paste-text fallback; pre-flight model data preview.
- Evidence: top 3 support + 2 gaps by default; collapse the rest; deduplicate quotes.
- Tailoring: full-bleed single rail, Draft/Diff toggle; avoid two navigation systems; width-starved split view.
- Applications: rename `approved` → `ready_to_apply` in the UI; ship table first, kanban later; add "needs me this week".
- IA: five primary destinations (Today, Jobs, Applications, Interviews, Profile), fold Documents/Sources into context/settings where possible; keep all required screens reachable.
- Terminology: plain causes ("This sentence names Stripe, which isn't in your CV"), not `grounded`/`F-12`.
- Mobile approval gets its own summary/confirm layout; offline screen gives per-OS start instructions.
- Evidence margin as the visual signature; interview questions capped at 8–10 with show-more.

## What changed in the plan

- Demo-first onboarding; global Paste job link; source labels by behavior.
- Potential vs ready score; corrected mock/API; false must-have correction.
- Today session model, effort estimates, done state, source health downgraded.
- One-click export approval (still records full approval); hash in details.
- Hebrew content/RTL and font fallback P0 for posting/diff/export; UI English.
- Contrast-safe tokens and automated checks.
- Onboarding confidence bands, paste-text fallback, multiple CV bases.
- Evidence collapsed by default, plain-language causes.
- Applications table first; `ready_to_apply` label.
- Interview questions capped; mobile approval layout.

## Deferred

Full RTL UI, crowd-sourced evidence, animated score rings, kanban drag-and-drop, weekly review. These are not required to prove the loop.
