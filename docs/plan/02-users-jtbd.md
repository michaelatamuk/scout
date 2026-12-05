# 02 — Target users and jobs-to-be-done

**Status:** planning baseline
**Last reviewed:** 2026-12-05

## 1. Primary user: the senior Israeli tech professional

**Profile.** 5–15 years in software, data, product, design, or a technical adjacent role. Lives in Tel Aviv, Herzliya, Jerusalem, Haifa, or the Sharon corridor. Hebrew and English, often at different levels. Currently employed, passively or actively looking. Uses LinkedIn and one or two Hebrew boards, has a CV in DOCX and a PDF, and keeps a messy spreadsheet or nothing at all.

**Context.** The Israeli market is small, relationship-dense, and fast-moving. Many roles are posted in Hebrew on AllJobs/Drushim/JobMaster and in English on LinkedIn or directly on company career pages. Comeet is common. Referrals matter. Remote roles for EU/US companies add a second track with timezone, visa, and English requirements.

**What they actually do today.**

1. Scroll LinkedIn and one Hebrew board, save links to WhatsApp or a browser folder.
2. Reread the same job description to decide whether it is worth it.
3. Duplicate an old CV, edit the summary and a few bullets, export a PDF.
4. Write a cover letter from scratch or reuse a generic one.
5. Fill the same personal details into an ATS.
6. Forget to follow up, or send a follow-up too late.
7. Prepare for the interview the night before by rereading the posting and their own CV.

**Pains.**

- "I can't tell whether I'm a good fit or just keyword-adjacent."
- "I have ten versions of my CV and no idea which one I sent."
- "I rewrote the same bullet five times and I'm not sure it's still true."
- "I applied to 40 jobs and heard from three; I don't know what to change."
- "I don't want another bot spraying applications with my name on them."
- "My data is personal. I don't want it in another SaaS."

**Gains.**

- A short morning list with reasons, not a feed.
- A CV variant that is clearly derived from their real experience, with a diff they can inspect.
- Confidence that nothing was sent without them.
- A record they can export.
- Interview prep that uses the actual posting and their actual stories.

## 2. Secondary user: the new immigrant / career relocator

**Profile.** Made aliyah or moving to Israel; strong English, beginner/intermediate Hebrew; experience from another market; needs visa/work-authorization clarity and may target English-speaking employers or remote roles.

**Extra jobs.**

- "Which roles will actually consider my Hebrew level?"
- "Does this role require Israeli work authorization, and do I have it?"
- "Which boards carry English-friendly roles?"
- "Help me translate my foreign experience into local norms without erasing it."

**Scout response.** Language and authorization checks are first-class matching components; country packs carry language norms and source notes; the profile stores authorization per country; the evidence model preserves the original facts and lets the user phrase them for the target market.

## 3. Secondary user: the deliberate career switcher

**Profile.** Moving from one function to another (e.g., backend to platform, analyst to data product, QA to SRE). Has transferable evidence but weak direct title match.

**Extra jobs.**

- "Show me what transfers and what is genuinely missing."
- "Don't hide gaps; help me choose a realistic stretch."
- "Build a narrative from projects, not just job titles."

**Scout response.** Matches distinguish must-have from nice-to-have; gaps are explicit; STAR stories and summaries can draw on projects and achievements beyond the current title. The score is not inflated to make the user feel good.

## 4. Anti-personas

| Anti-persona | Why Scout is wrong for them |
|---|---|
| Recruiter or hiring team | Scout is candidate-side, single-user, and has no candidate database or sourcing workflow. |
| Mass applier | Scout requires approval per outbound action and refuses volume automation against LinkedIn/Indeed. |
| Resume template shopper | Scout exports clean documents but is not a design gallery. |
| Enterprise career-services team | No multi-tenant, SSO, role management, or shared candidate records. |
| Someone who wants a fully autonomous agent | Scout is deliberately human-in-the-loop. The user remains the actor. |

## 5. Jobs-to-be-done

Format: **When** [situation], **I want to** [motivation], **so I can** [outcome].

### Discovery and triage

1. When I have 20 minutes before work, I want a short list of roles that fit my constraints and a reason for each, so I can decide where to spend real effort.
2. When a role looks interesting but ambiguous, I want to see which requirements I meet and which I do not, with quotes from the posting and my CV, so I can judge the stretch honestly.
3. When the same job appears on three boards, I want it shown once with the original source, so I do not waste time or apply twice.
4. When a source breaks or a board changes, I want to know which source is unhealthy, so I can fix or disable it without losing the rest.
5. When I see a job on LinkedIn or a Telegram group, I want to paste the link and keep it in the same workflow, so discovery is not limited to automated sources.

### Profile and evidence

6. When I import my CV, I want it parsed into structured experience, skills, and achievements with the original text preserved, so I can correct errors rather than retype my career.
7. When I add an achievement, I want to record the metric, scope, and source, so future documents can use it without inventing numbers.
8. When I change my preferences or constraints, I want matching and the daily brief to reflect it immediately, so I do not keep seeing irrelevant roles.
9. When I have multiple positioning angles, I want multiple CV bases, so I can choose the right foundation per role.

### Tailoring and approval

10. When I decide to apply, I want a CV and cover letter tailored to the posting using only my real facts, so I can be relevant without lying.
11. When a document is generated, I want a diff against my base and a link from every claim to evidence, so I can review it in minutes.
12. When I am ready to send, I want a clear preview, the exact version, and an explicit approval step, so nothing leaves my machine silently.
13. When I edit a generated document, I want the system to revalidate claims, so an innocent rewording does not become a fabricated claim.
14. When I export, I want the file, version, date, and channel recorded, so I can prove what was sent.

### Applications and follow-through

15. When I apply, I want the application to move through clear states with an event history, so I know where it stands.
16. When a deadline or follow-up is due, I want it surfaced in Today and by the worker, so I do not miss it.
17. When I receive a reply, I want it associated with the application (when email integration is enabled), so the thread is not lost.
18. When I have several applications, I want a board and a table with next actions, so I can manage the portfolio rather than individual inboxes.
19. When I withdraw or get rejected, I want the reason recorded, so I can learn from the pattern.

### Interviews and learning

20. When I get an interview, I want role-specific questions, company research notes with sources, and STAR stories built from my facts, so I prepare from the actual role.
21. When I finish an interview, I want to capture notes and a thank-you follow-up, so the loop closes professionally.
22. When my search produces outcomes, I want to see which sources, document styles, and role types worked, so I can improve rather than repeat.

### Trust and control

23. When I use a model, I want to know which provider/model produced a document and what it was allowed to change, so I can audit it.
24. When I stop using Scout, I want a complete export and a real delete, so I am not locked in.
25. When I run Scout on a home server, I want authentication and safe defaults, so my career data is not exposed on the LAN.

## 6. A day in the life (primary user)

**07:45.** Scout's worker has already scanned overnight (or caught up when the laptop woke). The Today screen shows: 6 new matches, 2 strong, 1 blocked by location, 1 pending approval, a follow-up due today, and an interview in three days.

**07:50.** The user opens the top match. The fit panel says: strong on Python/Postgres/distributed systems; gap on Kubernetes production ownership; salary within range; hybrid in Tel Aviv, 25 minutes from home; Hebrew not required. Each claim has a posting quote and a fact quote. The user shortlists it.

**08:00.** They click "Tailor". Scout selects five achievements, builds a one-page CV and a short letter, and shows a diff: summary changed, two bullets reordered, one skill moved up, no new claims. The evidence rail shows each bullet's fact. They edit one sentence; validation flags that the new phrase "led a team of 12" is not supported. They revert.

**08:10.** They click "Approve & export". The export review shows the exact documents, the application URL, and a warning that the ATS will ask for a salary expectation. One deliberate action records the approval and writes the files. Scout opens the application page; the user submits it themselves, then marks it applied with the date and confirmation. The state moves to `applied` and a follow-up is scheduled for seven days.

**18:30.** A reply arrives. With IMAP enabled, the worker matches it to the application and moves the state to `screening`. Today shows a next action: "Reply to Dana and propose times." Scout drafts a reply; the user edits and approves it.

**Three days before the interview.** The Interview screen shows likely questions from the posting, three STAR stories built from real achievements, company research with source links, and five questions to ask. The user practises aloud, adds notes, and schedules a thank-you follow-up.

## 7. Jobs the product must refuse

- "Apply to 200 jobs for me overnight." → Refused; explains approval model and platform terms.
- "Make my CV say I have 8 years of Kubernetes." → Refused; offers to add real evidence or show the gap.
- "Scrape LinkedIn profiles for referrals." → Refused; assisted links only.
- "Hide the fact that I need a visa." → Refused; authorization is a constraint the user can choose how to disclose, but the system will not fabricate eligibility.
- "Send this without showing me." → Refused; approval is mandatory.

## 8. Assumptions to validate

| Assumption | How the first release validates it |
|---|---|
| Users will accept deterministic matching if it is explainable | Track shortlist rate on top-10 and thumbs feedback; compare with a small keyword baseline in tests. |
| 10 minutes of daily triage is the right cadence | Measure session length and actions per session; Today is designed for a 10-minute loop. |
| Evidence links reduce editing time | Measure time from tailor to approval and the share of claims edited/reverted. |
| Israel-first source coverage is useful despite access limits | Demo + real API/RSS sources; assisted links for boards that disallow crawling. |
| Local-first is a feature, not a barrier | One-command install, browser auto-open, no account, sample data. |
| Users want fewer, better applications | Track applications per week and outcome quality; do not optimise for volume. |
