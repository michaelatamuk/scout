# Scout v2 — agentic plan index

**Status:** implemented prototype, 2026-12-05
**Runtime:** openjiuwen `0.1.21` `ReActAgent`
**Initial model:** DeepSeek `deepseek-v4-flash` (tool calling)
**Python:** 3.12/3.13 (openjiuwen `<3.14`)

This plan supersedes the deterministic-orchestration plan in the parent directory. The v1 market/source research and detailed resource schema remain useful; v2 changes the **orchestrator**, **UX**, **API**, **data model**, **prompts/skills**, and **tests**.

## Read in this order

1. [00 — Executive summary](00-executive-summary.md)
2. [01 — Product brief](01-product-brief.md)
3. [05 — UX and agent experience](05-ux-agent-experience.md)
4. [06 — Agent runtime](06-agent-runtime.md)
5. [07 — Tool contracts](07-tool-contracts.md)
6. [10 — Evidence, approvals, HITL](10-evidence-approvals-hitl.md)
7. [08 — Domain model](08-domain-model.md)
8. [09 — API](09-api.md)
9. [11 — Skills and prompts](11-skills-prompts.md)
10. [12 — Sources and country packs](12-sources-country-packs.md)
11. [13 — Security, privacy, legal](13-security-privacy-legal.md)
12. [14 — Test strategy](14-test-strategy.md)
13. [15 — Deployment and ops](15-deployment-ops.md)
14. [16 — Roadmap, risks, open questions](16-roadmap-risks-open-questions.md)
15. [17 — Agentic boundary: where agency earns its keep](17-agentic-boundary.md)
16. [18 — Mission-driven Scout: making ~75% of the product agent-owned](18-mission-driven-agent.md)

Supporting:

- [02 — Users and JTBD](02-users-jtbd.md)
- [03 — Competitive study](03-competitor-study.md)
- [04 — Feature spec](04-feature-spec.md)
- [Agentic critique](AGENTIC-CRITIQUE.md)

## What is unchanged from v1

- Market research and competitor pricing (`../03-competitor-study.md`).
- Source registry, Israel pack, compliance matrix, assisted-source policy (`../09-sources-country-packs.md`).
- Resource schema: profile, facts, jobs, matches, documents, approvals, applications, interviews, audit (`../06-domain-model.md`), plus the agent tables in `08-domain-model.md`.
- The evidence/approval invariants, now enforced through tool contracts and HITL rails.

## What changed

- The agent owns the loop; deterministic code is a tool layer.
- openjiuwen `ReActAgent` replaces the hand-written orchestrator.
- DeepSeek is the first model; Claude/OpenAI/local are provider swaps.
- Agent runs, messages, tool calls, interrupts, artifacts, and memory are first-class.
- Today is an agent brief; a new Agent console and trace are primary surfaces.
- Approvals are runtime interrupts (`ConfirmInterruptRail`) plus persisted approvals.
- Tests use a scripted runtime; live model tests are gated.
- Python 3.12/3.13 is required.

## Implementation status

The plan is implemented as a working prototype. The deterministic foundation
(domain/store/evidence/approval) is the tool and guardrail layer; the openjiuwen
agent owns the career loop. See the top-level [README](../../../README.md) for
what works and what is intentionally deferred.
