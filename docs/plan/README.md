# Scout — planning artifacts

> **Superseded by the agentic v2 plan in [`v2/`](v2/README.md).** The files below remain the market, source-compliance, and resource-model research that v2 reuses. The orchestrator in v2 is openjiuwen `ReActAgent` + DeepSeek, not the deterministic workflow described here.

This directory is the complete pre-build plan. It is deliberately more detailed than a typical README because the product's value is in its data model, evidence links, approvals, and source compliance — the parts that are easy to hand-wave and expensive to retrofit.

| # | Artifact | What it answers |
|---|---|---|
| 00 | [Executive summary](00-executive-summary.md) | What Scout is, the wedge, what ships, success criteria |
| 01 | [Product brief](01-product-brief.md) | Problem, principles, workflow, surfaces, trust model |
| 02 | [Target users and JTBD](02-users-jtbd.md) | Who it is for, a day in the life, non-goals, assumptions |
| 03 | [Competitor study](03-competitor-study.md) | Landscape, pricing, trust/legal posture, gaps, positioning |
| 04 | [Feature specification](04-feature-spec.md) | Full requirements with acceptance criteria and priorities |
| 05 | [UX flows and screen map](05-ux-flows-screen-map.md) | Screens, wireframes, flows, design system, accessibility |
| 06 | [Domain model and schema](06-domain-model.md) | Entities, enums, invariants, state machines, tables, indexes |
| 07 | [System architecture](07-architecture.md) | Layers, processes, storage, security, failure modes, ADRs |
| 08 | [API specification](08-api-spec.md) | Endpoints, shapes, errors, auth, pagination, examples |
| 09 | [Sources and country packs](09-sources-country-packs.md) | Adapter contract, compliance, Israel pack, dedupe, health |
| 10 | [Matching and tailoring](10-matching-tailoring.md) | Scoring, requirements, claim validation, diffs, model policy |
| 11 | [Evidence and approvals](11-evidence-approvals.md) | Fact→claim→approval→application chains, invariants, tests |
| 12 | [Security, privacy, legal](12-security-privacy-legal.md) | Threat model, secrets, PII, ToS, auto-apply, incident response |
| 13 | [Test strategy](13-test-strategy.md) | Pyramid, fixtures, goldens, CI, security/E2E, coverage |
| 14 | [Deployment and local ops](14-deployment-local-ops.md) | Install, worker, systemd/cron, Docker, backup, upgrades |
| 15 | [Roadmap and risks](15-roadmap-risks.md) | Milestones, definition of done, risk register, kill criteria |
| 16 | [Open questions](16-open-questions.md) | Decisions, defaults, remaining questions |

## Critique

The plan is reviewed before implementation by four adversarial reviewers:

- [Product critique](critique/product.md)
- [Architecture critique](critique/architecture.md)
- [Security/privacy/legal critique](critique/security.md)
- [UX critique](critique/ux.md)
- [What changed and why](critique/decisions.md)

## Reading order

For a quick review: 00 → 03 → 04 → 05 → 11 → 09 → 10 → 07.

For an implementation review: 06 → 07 → 08 → 09 → 10 → 11 → 13.

## Status

- Planning baseline: 2026-12-05
- Implementation starts only after the critique is incorporated.
- The repository README is the user-facing document; this directory is the design record.
