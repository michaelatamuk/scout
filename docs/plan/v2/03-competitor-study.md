# 03 — Competitive study (agentic lens)

**Status:** v2 plan. Market research in `../03-competitor-study.md` remains valid; this file updates the positioning.

## 1. What changes with an agent

The competitor set splits differently when the product is agentic:

| Category | Examples | What they do | What they do not do |
|---|---|---|---|
| Job boards | LinkedIn, Indeed, WTTJ/Otta, AllJobs, Drushim | inventory, alerts, matching | operate the candidate's workflow; preserve evidence; approve outbound actions |
| Resume tools | Teal, Jobscan, Rezi, Careerflow | scoring, rewriting, templates | durable agent state, tool use, application follow-through |
| Trackers | Huntr, Teal, Simplify | record applications, reminders | decide what to investigate, ground claims, prepare interviews |
| Auto-appliers | Sonara, Simplify Autopilot, AIHawk | volume submission | truth, control, evidence, compliance |
| Interview copilots | Final Round | live assistance | pre-interview preparation grounded in the candidate's facts |
| Horizontal agents | ChatGPT, Claude, Copilot | general reasoning, writing, browsing | durable career schema, source registry, approvals, audit, local ownership |
| Agent frameworks | openjiuwen, LangGraph, Claude Agent SDK | runtime/tools | the career product, tools, data model, UX |

## 2. The real competitive gap

Not "AI". Not "all-in-one". The gap is:

> **An agent with durable career state, domain tools, evidence citations, and human approval — running locally, across the whole search.**

A generic chat can write a cover letter. It cannot reliably answer "which of these 40 roles should I apply to, what did I send, which source found it, what is due, and prove every claim in my CV?" without Scout's tools and schema.

## 3. Why openjiuwen + DeepSeek is a credible stack

- openjiuwen provides the agent loop, tools, skills, sessions, interrupts, streaming, tracing, and teams.
- DeepSeek provides a capable, lower-cost model for tool calling and drafting; the provider can change.
- The product owns the tools, evidence, approvals, and data; the model is replaceable.
- Local-first avoids the hosted-SaaS trust problem that dominates this category.

## 4. Where competitors are stronger

- Job boards have inventory and network effects.
- Teal/Huntr have polish and cheap onboarding.
- Simplify has autofill, which Scout deliberately does not do.
- Claude/ChatGPT have stronger general reasoning and a familiar chat UX.
- Final Round has live interview assistance, which Scout does not offer.

Scout should not pretend otherwise. It wins on **control, evidence, follow-through, and local ownership** for a technical user who makes careful applications.

## 5. Positioning statement

> For technical, privacy-minded candidates who make a small number of careful applications, Scout is a private agentic career operator. It runs the search with you: finds and explains roles, grounds every document claim in your real evidence, asks before anything leaves your machine, and carries the application through follow-up and interview prep. Unlike job boards, resume scanners, trackers, or auto-appliers, Scout shows its work and keeps you in control.

## 6. Lessons applied

- **Teal/Huntr:** the tracker is sticky; make Today and Applications excellent, not an afterthought.
- **Jobscan:** scores invite gaming; show two-sided evidence and never claim an employer ATS score.
- **Simplify:** autofill is valuable but Autopilot is the wrong trust boundary; keep approvals.
- **Sonara/AIHawk:** opaque auto-apply and platform automation destroy trust; refuse them.
- **WTTJ/Otta:** curation and company context matter; the agent should research with sources.
- **Final Round/Google Warmup:** interview prep is a real need; ground it in the candidate's facts, not covert live help.
- **ChatGPT/Claude:** chat is the right interaction model, but it needs durable state, tools, and approvals to be a product.

## 7. Pricing posture

Free, MIT-licensed local software. The user pays for model usage (DeepSeek tokens) and their own hosting. No subscription, no telemetry, no data monetisation. A future hosted/team product would be separate and opt-in.
