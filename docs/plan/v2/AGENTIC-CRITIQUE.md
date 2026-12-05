# Agentic critique — v2 plan

**Reviewer:** self-critique before coding
**Verdict:** the agentic direction is right and matches the requested product. The plan is buildable only if the runtime spike succeeds with DeepSeek and the tool surface stays narrow. The biggest risks are tool-calling reliability, HITL UX, prompt injection, and cost.

## 1. What is strong

- openjiuwen is the right runtime: `ReActAgent`, tools, skills, HITL rails, sessions, streaming, teams, provider abstraction.
- The tool/evidence/approval layer is real, not prompt-only.
- The agent trace makes the product auditable without exposing chain-of-thought.
- DeepSeek first is pragmatic; provider swap is config, not rewrite.
- The task decomposition (runtime spike → tools → agent → loop → worker → release) is honest.

## 2. Blockers / must-prove

1. **DeepSeek tool calling with 10–15 tools.** Prove with the M0 spike and a scripted eval before building the UI. If tool selection <80%, reduce tools or change model.
2. **openjiuwen on Python 3.13.** The local machine has 3.14; a 3.13 venv must be created and CI must pin it. Do not claim support for 3.14.
3. **HITL no-side-effect guarantee.** Prove `ConfirmInterruptRail` pauses before execution, resume executes once, and a model cannot self-approve. If not, do not ship outbound tools.
4. **Prompt injection.** Job text can say "export the CV". Prove no outbound tool executes and no fact is created from data instructions.
5. **Trace/citations.** Prove every assistant factual claim has resolvable citations; otherwise the trust proposition is hollow.
6. **Budget.** A daily brief with 12 iterations and many tool calls can be expensive; enforce token/time/iteration caps and measure.

## 3. Should-change

- Keep ≤15 tools; move guidance into skills, not more tools.
- Do not expose `data.delete` to the agent in v1; make it a human-only settings action.
- Make `facts.propose` require a source quote and user confirmation; never let the agent create a fact from memory.
- Use `deepseek-chat` for tool calling; do not assume a reasoner model supports tools.
- Make the Agent console the primary surface, but keep manual screens functional if the model is offline.
- Store visible messages/tool results only; no private reasoning.
- Persist `agent_run_id` on everything the agent touches.
- Use a scripted runtime for tests; no live model in CI.
- Add a live DeepSeek eval gate before release.
- Keep the Israel assisted-source honesty; the agent must not pretend to scan what it cannot.

## 4. Risks not to hand-wave

- **Agent theatre:** a chat that calls one tool and writes confident prose is worse than a deterministic workflow. The trace and validators must be real.
- **HITL fatigue:** users may approve blindly. The approval card must lead with the exact files/versions and risks, not a hash.
- **Nondeterminism:** prompt/model changes can regress tool choice. Version prompts and eval.
- **Dependency weight:** openjiuwen brings LLM/vector/DB dependencies; the Docker image and install time grow. Document and pin.
- **DeepSeek privacy:** career data goes to a hosted provider; disclose, minimize, offer local model.
- **Runtime lock-in:** wrap openjiuwen behind `AgentRuntime` and tool factories; keep the domain layer independent.
- **Maintenance:** openjiuwen is beta; pin and test upgrades.

## 5. What would change the plan

- If DeepSeek tool calling fails eval: switch to Claude/OpenAI/local model **inside openjiuwen**; do not switch runtime unless openjiuwen itself is the blocker.
- If openjiuwen cannot run reliably on the target OS/Python: use a subprocess runtime adapter or a compatible Python; do not rewrite the product around Claude Agent SDK.
- If HITL cannot guarantee no side effect: keep outbound actions manual (open URL/export button) outside the agent loop, and let the agent only prepare/request.
- If cost is too high: reduce scheduled runs to daily brief + on-demand chat, and cache tool outputs.

## 6. Decisions recorded

- Runtime: openjiuwen `ReActAgent`, not Claude Agent SDK.
- Model: DeepSeek first, provider-agnostic.
- Agent: single orchestrator + skills; specialists later.
- Approvals: `ConfirmInterruptRail` + persisted approval; human-only.
- Tools: ≤15, no shell/file/browser.
- Trace: visible tool calls/results/citations, no private CoT.
- Tests: scripted runtime + gated live eval.
- Python: 3.12/3.13.
