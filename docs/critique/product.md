# Product critique

**Reviewer role:** product
**Verdict:** build with changes. The workflow is real and differentiated; the "first full version" is over-scoped for one build session, and the Israel-first discovery story contradicts its own source research.

## What is strong

- The chain in `01-product-brief.md` §4 is a coherent workflow, not a feature list.
- The three evidence chains in `11-evidence-approvals.md` §1 (fact, job, action) are a genuine product architecture.
- Approval as a persisted aggregate, and the Today / tailor / diff / track loop, are credible.
- The persona and day-in-the-life (`02-users-jtbd.md` §1, §6) are specific and useful.
- The Israel source research is honest about access limits.

## Blockers

1. **Israel-first discovery is thin where the user lives.** AllJobs, Drushim, JobMaster, JobNet, Janglo and Nefesh B'Nefesh are assisted; GeekTime is a disabled news RSS; Comeet needs a per-company token. The first-run flow preselects sources that produce links, not jobs. Today can be empty. This must be resolved: assisted capture as the hero, demo-first, or a global-remote wedge.
2. **Scope is not buildable as specified.** ~113 requirements, ~25 tables, 8 screens, 10+ adapters, interviews, worker, Postgres, PWA, E2E, CI matrix. The definition of done reads as a multi-quarter product.
3. **Evidence/approval ceremony is weighted toward internal purity.** Hashing an export the user requested on their own laptop is not the user's benefit; the version record is. `submit_application` only opens a URL. Reframe the UI around "exact version + record", and keep heavyweight approval for outbound email/submission.
4. **Metrics are unmeasurable in a no-telemetry local tool and partly tautological.** 100% evidence coverage/approval integrity are design invariants, not user outcomes.
5. **The competitive claim is too broad.** Teal/Huntr already combine tracker + tailoring; "no one has all six" is a union argument. The switch case is technical users who value ownership/truth, not the general senior market.
6. **Cold start, CV import friction, retention/motivation, robotic prose, adapter maintenance, and local data loss are missing from the risk register.**

## Should-change

- Make "paste a job URL" a global, first-class action on Today, not a Sources sub-feature.
- Default to demo-first onboarding; label sources by what they do ("opens a search" vs "fetches jobs").
- Add a reminder channel or be explicit that Today is pull-only (no push habit).
- Provide a paste-text / guided-manual CV fallback; do not promise 10 minutes from any PDF.
- Show the score as "potential" and "ready" with must-have gaps; avoid a cap that silently inverts ranking.
- Make evidence a second layer (top 3 support + 2 gaps), not the default wall.
- Cut/defer P2 features only if time forces it; keep the mandated definition-of-done features.
- Add product metrics gathered by opt-in local export/user interviews, separate from eval goldens.

## What changed in the plan

- Today gets a global **Paste job link** capture action and a demo-first path.
- Assisted sources are presented honestly and are not counted as automated coverage.
- The UI shows **potential vs ready** scores and explains the cap.
- Export approval is one deliberate "Approve & export" action that still records a full approval; email/submission keep a second gate.
- Metrics are split into eval invariants and product outcomes.
- Risks added: cold start, import friction, prose quality, retention, adapter maintenance, local data loss.
- Positioning narrowed to technical, privacy-minded candidates who make few careful applications.

## Deferred (not cut from the user's mandate)

Full RTL UI, weekly review, target-company/VC source packs, mock model feedback, encrypted vault, direct PDF generation. These are documented as P2 after the first full version.
