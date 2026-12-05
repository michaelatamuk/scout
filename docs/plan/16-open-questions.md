# 16 — Open questions

**Status:** planning baseline
**Rule:** every question has a proposed default so the build is not blocked. Decisions can change after the critique or user feedback.

## Product and positioning

1. **How narrow should the first user be?**
   *Default:* senior Israeli tech professionals, with English-friendly/remote roles as a second track. The workflow is general, but onboarding, fixtures, and the Israel pack target this user. Broader non-tech Israeli roles are supported through assisted sources and manual import, not tailored defaults.

2. **Is "Scout" the final name?**
   *Default:* yes. GitHub `scout` was available; the PyPI distribution will be `scout-career` to avoid a likely name collision, while the command is `scout`. Revisit if a trademark conflict appears.

3. **Free/MIT forever, or a future paid tier?**
   *Default:* MIT, local, no hosted tier in v1. A future hosted sync/team product would be separate and opt-in; no telemetry or data monetisation.

4. **Should the product generate PDFs directly?**
   *Default:* markdown + print-ready HTML + browser print/PDF; no headless Chromium dependency. Direct PDF (WeasyPrint/Playwright) is a P2 packaging decision. The first version must not require a browser engine on the server.

5. **How much interview "practice" is in scope?**
   *Default:* text-based questions, STAR stories, research notes, self-review, and optional grounded feedback. No live voice/video, no covert assistance, no "hireability" score.

6. **Should Scout support multiple users on a home server?**
   *Default:* no. One token, one profile, one database. Multi-user is a different product with different privacy boundaries.

## Matching

7. **Is a 0–100 score the right abstraction, or should it be bands only?**
   *Default:* score + bands + components. The score is useful for sorting; the bands prevent false precision. The UI always shows the arithmetic and the must-have cap.

8. **How aggressive should hard blocking be?**
   *Default:* block only clear constraint violations (location/relocation, authorization/visa, avoid-industry, unpaid). Salary/language are deductions/risks, not blocks. Unknowns are never blocks. Every job can be overridden with an audit note.

9. **How should feedback change weights?**
   *Default:* bounded ±25% component weight adjustments, normalized, visible and reset-able. No feedback can hide a must-have gap or change facts. Exact learning algorithm is P1; v1 records feedback and applies simple adjustments.

10. **Do we need embeddings for matching?**
    *Default:* no. Deterministic token/alias matching is explainable and testable. Embeddings may help dedupe/research later, not the core score.

11. **How do we handle cross-currency salary comparisons?**
    *Default:* no implicit FX. Compare only same currency; otherwise mark "not comparable" and neutral. The user can set a manual rate in settings (P2).

12. **What about seniority when the title is ambiguous?**
    *Default:* infer from title + years; if ambiguous, use `unknown` and neutral experience points, with a UI note. Do not overstate.

## Tailoring and models

13. **Should the default use a local LLM?**
    *Default:* no model by default. The deterministic composer is the product; an OpenAI-compatible endpoint (local or hosted) is opt-in. A future "recommended local model" profile can be documented, not bundled.

14. **How strict should the claim validator be?**
    *Default:* strict on numbers, entities, dates, and agency/negation; `needs_review` for unprovable but non-factual wording. Approval requires zero rejected claims and explicit confirmation for needs_review. False positives are fixed with rules, not by weakening the gate.

15. **Should users be able to approve a document with a `needs_review` claim?**
    *Default:* yes, with an explicit per-claim confirmation and note. Rejected claims cannot be approved. This balances truth and user control.

16. **Do we store model prompts/completions?**
    *Default:* no. Store provider/model/purpose/hash/tokens/latency only. The user can inspect the document and claims. A debug mode that stores content is out of scope for privacy.

17. **How do we handle a user who wants to write a claim manually that is true but not in a fact?**
    *Default:* add a fact (with source/evidence) first; the document then uses it. The UI offers "Add fact" inline. This keeps the invariant simple.

## Sources and compliance

18. **Should Scout ever scrape a board that allows it in robots but not in terms?**
    *Default:* no. Robots is necessary, not sufficient. Terms and API policy decide. If unclear, assisted. The registry has no generic HTML scraper.

19. **How do we cover Israeli boards if most are assisted?**
    *Default:* assisted search links + pasted URL import + optional email alerts. Comeet/ATS company boards provide automated coverage for tech employers. The product is honest that it is not a board crawler.

20. **Should we support LinkedIn/Indeed via browser automation if the user accepts the risk?**
    *Default:* no. It violates their terms, risks the user's account, and contradicts the trust posture. No hidden flag.

21. **Should we add a "company career page" HTML adapter?**
    *Default:* only for explicit user URLs with robots/JSON-LD, not site-wide crawling. A per-company RSS/ATS config is preferred. A generic crawl is out of scope.

22. **How do we handle email alerts?**
    *Default:* optional IMAP read-only, user-configured folder/label, parse only job-like messages, never mark read/delete, disabled by default. No OAuth/Gmail integration in v1.

23. **What is the source health policy for stale jobs?**
    *Default:* a successful full scan marks origins not seen for 21 days stale (configurable); jobs with no live origins become `stale`, not deleted. Assisted/manual jobs never auto-stale.

## Security and operations

24. **Is localhost-only enough for the first version?**
    *Default:* yes, with a documented token + reverse proxy path for a home server. No built-in TLS; the proxy terminates TLS. Direct public exposure is refused/documented as unsafe.

25. **Should the database be encrypted at rest by default?**
    *Default:* no (SQLite portability and recoverability), but secrets are encrypted and the docs recommend full-disk encryption. App-level vault encryption is a post-v1 option; do not claim it until implemented.

26. **How much Postgres support is required?**
    *Default:* the same portable schema, a connection-string path, optional tests, and docs. SQLite is the supported default. If Postgres cannot be tested in CI, label it "experimental" until it is.

27. **What is the backup/restore guarantee?**
    *Default:* SQLite online backup + file manifest + hashes. Restore is documented and tested manually; full JSON import/restore is P1. Delete-all is irreversible; backups are listed and separately deletable.

28. **How do we handle Windows file permissions for the key?**
    *Default:* best-effort ACL; document that full-disk encryption/OS account security is the real control. Do not pretend `chmod` works on Windows.

## UX

29. **Is the Today screen enough to run the search?**
    *Default:* yes for triage/approval/follow-up; deep work (profile editing, source setup, interview prep) lives in dedicated screens. Today must never become a generic dashboard.

30. **Should the app be light-first or dark-first?**
    *Default:* light-first "field notebook", with a dark theme that preserves contrast. Follow system preference initially; remember the user's choice.

31. **How much RTL support is required for Hebrew?**
    *Default:* content-level RTL (`dir="auto"`), logical CSS properties, correct punctuation; full UI translation/RTL is P1. The first version must not break Hebrew text in documents.

32. **How do we present uncertainty?**
    *Default:* explicit "unknown/not stated" labels, never a failed check; confidence is shown as a neutral note, not a fake precise number. Scores are internal and explained.

33. **What is the approval UX for a user in a hurry?**
    *Default:* one approval card with exact files/versions, risk notes, and a single deliberate approve action; no "remember this approval" for submissions/emails. Exports can be re-approved quickly but still require a decision.

## Delivery

34. **How much can be built in the first session?**
    *Default:* the full P0 spine plus a working GUI/CLI/worker and tests, with P2 items explicitly deferred. The definition of done is the gate; polish can continue after the public repo is live.

35. **What is the commit/release strategy?**
    *Default:* small commits by milestone, tests/docs with each; tag `v0.1.0` when the definition of done is met; keep the plan and critique in the initial history.

36. **How do we handle live demos without leaking personal data?**
    *Default:* demo fixtures are fictional, clearly labelled, and removable. No real CVs, emails, or tokens in the repo, screenshots, or CI.

37. **What happens when a source or model changes after release?**
    *Default:* adapter contracts + health + docs; a broken source degrades, never corrupts. Model output is validated; a broken model falls back to rules. A release note documents known source changes.

## Decisions already made (for traceability)

- Repo/package: GitHub `scout`, distribution `scout-career`, CLI `scout`, MIT.
- Stack: Python 3.12+, FastAPI, raw SQL, SQLite default, React 19 + Vite + TypeScript.
- Local-first, no telemetry, no accounts.
- Deterministic matching/tailoring by default; optional OpenAI-compatible model.
- LinkedIn/Indeed assisted only; no auto-apply.
- Israel pack first; global registry; country is data.
- Approval is a first-class aggregate with payload hash and human actor.
- Evidence claims must link to facts; approval blocks ungrounded claims.
- Demo mode is part of the product.

## Questions for the user (nice to have, not blocking)

1. Do you want the public repo named `scout`, or a more explicit `scout-career`?
2. Should the first demo profile be fictional, or based on a sanitized version of your real CV (provided outside the repo)?
3. Is a light-first "field notebook" aesthetic right, or do you prefer a darker, more technical look?
4. Do you want a local model recommendation (e.g., Ollama) documented, or keep the model adapter generic?
5. Should the default worker scan interval be 6 hours or daily at 07:00?
6. Do you want Hebrew UI labels in v1, or English UI with Hebrew content support?
