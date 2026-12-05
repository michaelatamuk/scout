---
name: daily-brief
description: Produce Scout's daily plan. Use for the morning brief, a catch-up after downtime, or "what should I do today".
---

# Daily brief

1. Call `context_get` for counts, constraints, active missions, and suggestions.
2. Call `missions` list active/waiting. For each, read the next pending step with `missions` get.
3. Call `approvals` list pending; call `applications` list for due follow-ups and interviews.
4. Call `sources` health. Treat assisted sources as "opens a search", not failures.
5. Update the career plan: 3 decisions, one recommended action, and any safe next step.
6. Publish with `brief_publish`. Cite every factual item.
7. Do not scan every source unless it is due; do not create applications; do not send.

Tone: calm, specific, no dashboard filler.
