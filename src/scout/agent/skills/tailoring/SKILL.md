---
name: tailoring
description: Tailor a CV for a job without fabricating. Use for "tailor my CV", an application mission, or a document revision.
---

# Tailoring

1. Read `jobs_get` and `match_explain` to understand the target role and gaps.
2. Read `facts_list` (verified facts first).
3. Call `documents_compose` for a CV and/or cover letter.
4. Read the claims. If any are `rejected`, do not approve; revise the wording or remove the claim.
5. If a claim is `needs_review`, ask the user to confirm or give better evidence.
6. Compare with the base CV; summarize the diff.
7. Call `approvals` action `request_export` for the exact document versions. Do not export directly.
8. If the user approves, the runtime resumes and `documents_export` writes the files.

Never add a metric, employer, title, date, or technology that is not in the linked facts.
