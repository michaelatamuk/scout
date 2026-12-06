import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, errorMessage } from "../api";
import { Button, Empty, Icon, InlineError, Markdown, Pill, ScoreRing, SectionHead, Spinner, StatePill } from "../components";
import { time } from "../format";
import { href, navigate } from "../router";
import type { AgentDetail, AgentRun } from "../types";

export function AgentView() {
  const queryClient = useQueryClient();
  const [goal, setGoal] = useState("");
  const runs = useQuery<{ items: AgentRun[] }>({ queryKey: ["runs"], queryFn: () => api.get("/api/agent/runs?limit=30"), refetchInterval: 5000 });
  const health = useQuery<any>({ queryKey: ["health"], queryFn: () => api.get("/api/health") });
  const learning = useQuery<any>({ queryKey: ["learning"], queryFn: () => api.get("/api/learning") });
  const ask = useMutation({
    mutationFn: () => api.post<{ run: AgentRun }>("/api/agent/chat", { kind: "chat", goal }),
    onSuccess: (data) => { setGoal(""); queryClient.invalidateQueries({ queryKey: ["runs"] }); navigate(`/agent/${data.run.id}`); },
  });
  return (
    <>
      <div className="page-head">
        <div>
          <div className="eyebrow">openjiuwen · DeepSeek</div>
          <h1>Agent</h1>
          <p>Scout's run trace. Every tool call, result, citation, and approval is recorded. No hidden chain of thought.</p>
        </div>
        <Button variant="ghost" onClick={() => api.post("/api/agent/runs", { kind: "daily_brief", goal: "Run the daily chief-of-staff review." })}>
          <Icon name="sun" size={16} /> Run daily brief
        </Button>
      </div>

      <section className="agent-console">
        <div className="console-head"><span className="dot good" /><strong>Ask Scout</strong><span className="small muted">one goal → plan → tools → approval</span></div>
        <div className="console-body">
          <div className="goal-box">
            <textarea value={goal} onChange={(e) => setGoal(e.target.value)} placeholder="Find backend roles in Tel Aviv, explain the top three, and tailor my CV for the best one." />
            <Button variant="primary" disabled={!goal.trim() || ask.isPending} onClick={() => ask.mutate()}>{ask.isPending ? "Starting…" : "Run"}</Button>
          </div>
          <InlineError error={ask.error} />
          <div className="row small muted" style={{ marginTop: 10 }}>
            <Icon name="spark" size={14} />
            <span>{health.data?.ai?.model || "model not configured"} · {health.data?.coverage?.percent || 0}% agent-owned</span>
          </div>
        </div>
      </section>

      <SectionHead eyebrow="Run history" title="Recent agent work" aside={<span className="small muted">Runs can be paused for approval and resumed.</span>} />
      {runs.isLoading && <Spinner label="Loading runs" />}
      {runs.error && <InlineError error={runs.error} />}
      <div className="card flush">
        {(runs.data?.items || []).length === 0 ? <div className="list-row"><span className="muted">No agent runs yet. Ask Scout a question above.</span></div> :
          (runs.data?.items || []).map((run) => (
            <a key={run.id} href={href(`/agent/${run.id}`)} className="list-row" style={{ textDecoration: "none", color: "inherit" }}>
              <StatePill state={run.status} />
              <div className="grow">
                <div className="job-title">{run.kind.replace(/_/g, " ")}</div>
                <div className="job-meta">{run.goal.slice(0, 160)}</div>
              </div>
              <div className="right small faint">
                <div>{time(run.started_at)}</div>
                <div>{run.token_input || 0}+{run.token_output || 0} tok</div>
              </div>
              <Icon name="chevron" size={14} />
            </a>
          ))}
      </div>

      <SectionHead eyebrow="Learning" title="What Scout learned" aside={<span className="small muted">from your decisions</span>} />
      <div className="card">
        <div className="stat-strip" style={{ marginTop: 0 }}>
          <div className="stat"><strong>{learning.data?.feedback?.total ?? 0}</strong><span>signals</span></div>
          <div className="stat"><strong>{learning.data?.feedback?.good ?? 0}</strong><span>good fits</span></div>
          <div className="stat"><strong>{learning.data?.feedback?.bad ?? 0}</strong><span>rejected</span></div>
          <div className="stat"><strong>{learning.data?.funnel?.response_rate ?? 0}%</strong><span>response rate</span></div>
        </div>
        <div className="small muted" style={{ marginTop: 8 }}>
          submitted {learning.data?.funnel?.submitted ?? 0} · interviews {learning.data?.funnel?.interviews ?? 0} · offers {learning.data?.funnel?.offers ?? 0} · rejected {learning.data?.funnel?.rejections ?? 0}
        </div>
        <div className="stack small" style={{ marginTop: 12 }}>
          {(learning.data?.feedback?.top_reasons || []).slice(0, 3).map((item: any) => (
            <div className="row" key={item.reason}><Icon name="target" size={14} /><span>{item.reason} · {item.count}</span></div>
          ))}
          {(learning.data?.suggestions || []).map((item: string) => (
            <div className="row" key={item}><Icon name="spark" size={14} /><span>{item}</span></div>
          ))}
          {!learning.data?.suggestions?.length && <span className="muted">No signals yet. Mark a role good or bad on its page.</span>}
        </div>
      </div>
    </>
  );
}

export function RunView({ id }: { id: string }) {
  const queryClient = useQueryClient();
  const [answer, setAnswer] = useState("");
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [feedback, setFeedback] = useState("");
  const detail = useQuery<AgentDetail>({
    queryKey: ["run", id],
    queryFn: () => api.get(`/api/agent/runs/${id}`),
    refetchInterval: (query) => {
      const status = query.state.data?.run?.status;
      return status === "running" || status === "queued" || status === "waiting" ? 2000 : false;
    },
  });
  const resume = useMutation({
    mutationFn: ({ interruptId, response }: { interruptId: string; response: any }) => api.post(`/api/agent/runs/${id}/resume`, { interrupt_id: interruptId, response }),
    onSuccess: () => { setAnswer(""); setFeedback(""); queryClient.invalidateQueries({ queryKey: ["run", id] }); queryClient.invalidateQueries({ queryKey: ["today"] }); },
  });
  const cancel = useMutation({
    mutationFn: () => api.post(`/api/agent/runs/${id}/cancel`),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["run", id] }),
  });
  if (detail.isLoading) return <Spinner label="Reading trace" />;
  if (detail.error || !detail.data) return <Empty title="Run not found"><a href={href("/agent")}>Back to agent</a></Empty>;
  const { run, messages, tool_calls, interrupts } = detail.data;
  const open = interrupts.filter((i: any) => i.status === "open");
  const lastActivity = lastActivityAt(run, messages, tool_calls);
  const idleMs = Math.max(0, Date.now() - new Date(lastActivity).getTime());
  const stale = run.status === "running" && idleMs > 120_000;
  const activeTool = [...tool_calls].reverse().find((tool: any) => tool.status === "running");
  const live = ["running", "queued", "waiting"].includes(run.status);
  const liveLabel = stale
    ? `No progress for ${Math.floor(idleMs / 60_000)} min`
    : activeTool
      ? `Running ${activeTool.tool_name}`
      : run.status === "running"
        ? "Waiting for the model"
        : run.status === "waiting"
          ? "Waiting for you"
          : "Queued";
  return (
    <>
      <div className="page-head">
        <div>
          <div className="row wrap" style={{ marginBottom: 6 }}><StatePill state={run.status} /><span className="small muted">{run.kind.replace(/_/g, " ")} · {run.model_provider}/{run.model_name}</span></div>
          <h1>Agent run</h1>
          <p>{run.goal}</p>
        </div>
        <div className="actions">
          {(["running", "queued", "waiting"].includes(run.status)) && <Button variant="ghost" onClick={() => cancel.mutate()}><Icon name="pause" size={15} /> Cancel</Button>}
          {run.mission_id && <Button variant="ghost" href={`/missions/${run.mission_id}`}>Open mission</Button>}
          <Button variant="quiet" href="/agent">All runs</Button>
        </div>
      </div>

      {live && (
        <div className={`run-live ${stale ? "stale" : ""}`}>
          <div className="row" style={{ gap: 10 }}>
            {stale ? <Icon name="alert" size={16} /> : <span className="spinner" />}
            <div>
              <strong className="small">{liveLabel}</strong>
              <div className="small muted">{tool_calls.length} tool calls · last activity {ago(idleMs)} ago{latestTool(tool_calls) ? ` · ${latestTool(tool_calls)}` : ""}</div>
            </div>
          </div>
          <div className="row" style={{ gap: 8 }}>
            <a className="small" href="#tool-trace" onClick={(event) => { event.preventDefault(); document.getElementById("tool-trace")?.scrollIntoView({ behavior: "smooth", block: "start" }); }}>Trace ↓</a>
            {run.status === "running" && <Button variant="quiet" onClick={() => cancel.mutate()}>Cancel</Button>}
          </div>
        </div>
      )}

      {stale && (
        <div className="inline-error" style={{ marginBottom: 12 }}>
          <Icon name="alert" size={15} />
          No new tool call or model output for {Math.floor(idleMs / 60_000)} min. This run looks stuck — cancel it and retry.
        </div>
      )}

      <div className="stat-strip">
        <div className="stat"><strong>{run.token_input || "—"}</strong><span>input tokens</span></div>
        <div className="stat"><strong>{run.token_output || "—"}</strong><span>output tokens</span></div>
        <div className="stat"><strong>{tool_calls.length}</strong><span>tool calls</span></div>
        <div className="stat"><strong>{open.length}</strong><span>open interrupts</span></div>
        <div className="stat"><strong>{ago(idleMs)}</strong><span>last activity</span></div>
      </div>
      {run.status === "running" && !run.token_input && !run.token_output && (
        <p className="small muted" style={{ marginTop: -6 }}>Token counters update after a model reply. Tool calls are local and do not use tokens, so “—” while running is normal.</p>
      )}

      {open.map((interrupt: any) => (
        <section className="approval-card" key={interrupt.id} style={{ marginTop: 18 }}>
          <div className="between"><Pill tone="warn">{interrupt.kind}</Pill><span className="small faint">tool call {interrupt.tool_call_id}</span></div>
          <h3>Scout paused. It needs you.</h3>
          <p className="small muted">The tool has not executed. Review the request, then approve, reject, or answer.</p>
          {interrupt.kind === "question" ? (
            <details className="small muted" style={{ margin: "8px 0" }}>
              <summary>Raw request</summary>
              <pre style={{ maxHeight: 220, overflow: "auto" }}>{JSON.stringify(interrupt.payload, null, 2)}</pre>
            </details>
          ) : (
            <pre style={{ maxHeight: 220, overflow: "auto" }}>{JSON.stringify(interrupt.payload, null, 2)}</pre>
          )}
          {interrupt.kind === "question" ? (
            (() => {
              const questions = findQuestions(interrupt.payload);
              return (
                <>
                  {questions.length > 0 ? questions.map((q: any) => (
                    <div className="field" key={q.question} style={{ marginTop: 10 }}>
                      <label>{q.header || "Question"}: {q.question}</label>
                      <input value={answers[q.question] || ""} onChange={(e) => setAnswers({ ...answers, [q.question]: e.target.value })} placeholder="Type your answer" />
                      <div className="row wrap" style={{ marginTop: 4 }}>{(q.options || []).map((o: any) => <button type="button" className="pill plain" key={o.label} onClick={() => setAnswers({ ...answers, [q.question]: o.label })}>{o.label}</button>)}</div>
                    </div>
                  )) : <div className="field"><label>Your answer(s) — JSON map of question → answer</label><textarea value={answer} onChange={(e) => setAnswer(e.target.value)} placeholder='{"Which city?": "Tel Aviv"}' /></div>}
                  <div className="actions" style={{ marginTop: 10 }}>
                    <Button variant="primary" onClick={() => {
                      if (questions.length > 0) resume.mutate({ interruptId: interrupt.id, response: { answers } });
                      else {
                        try { resume.mutate({ interruptId: interrupt.id, response: { answers: JSON.parse(answer || "{}") } }); }
                        catch { resume.mutate({ interruptId: interrupt.id, response: { answers: {} } }); }
                      }
                    }}>Send answers</Button>
                  </div>
                </>
              );
            })()
          ) : (
            <>
              <div className="field"><label>Feedback (optional)</label><input value={feedback} onChange={(e) => setFeedback(e.target.value)} placeholder="Rejected because…" /></div>
              <div className="actions">
                <Button variant="primary" onClick={() => resume.mutate({ interruptId: interrupt.id, response: { approved: true, feedback } })}>Approve & continue</Button>
                <Button variant="ghost" onClick={() => resume.mutate({ interruptId: interrupt.id, response: { approved: false, feedback: feedback || "Rejected" } })}>Reject</Button>
              </div>
            </>
          )}
          <InlineError error={resume.error} />
        </section>
      ))}

      <div className="grid sidebar" style={{ marginTop: 18 }}>
        <div className="stack">
          <section className="card">
            <SectionHead eyebrow="Conversation" title="What the agent said" />
            {messages.length === 0 ? <p className="muted">No messages yet.</p> : messages.filter((m: any) => m.visible).map((message: any) => (
              <div key={message.id} style={{ marginBottom: 14 }}>
                <div className="eyebrow" style={{ marginBottom: 3 }}>{message.role}</div>
                {message.role === "assistant" ? <Markdown text={message.content} /> : <p>{message.content}</p>}
              </div>
            ))}
            {run.status === "running" && (
              <div className="thinking">
                <span className="thinking-dot" /><span className="thinking-dot" /><span className="thinking-dot" />
                <span className="small muted">{stale ? `no progress for ${Math.floor(idleMs / 60_000)} min` : `working · last activity ${ago(idleMs)} ago`}</span>
              </div>
            )}
          </section>

          <section className="card" id="tool-trace">
            <SectionHead eyebrow="Tool trace" title={`${tool_calls.length} calls`} aside={<span className="small muted">one row per call</span>} />
            {tool_calls.length === 0 ? <p className="muted">No tools were called.</p> : (
              <div className="trace">
                {tool_calls.map((tool: any) => (
                  <div className="trace-row" key={tool.id}>
                    <span className={`dot ${tool.status === "ok" ? "good" : tool.status === "error" ? "bad" : "warn"}`} style={{ marginTop: 5 }} />
                    <div>
                      <div className="trace-tool">{tool.tool_name}</div>
                      <div className="trace-result">{JSON.stringify(tool.arguments)} → {JSON.stringify(tool.result).slice(0, 500)}</div>
                    </div>
                    <div className="trace-time">{tool.status}<br />{time(tool.started_at)}</div>
                  </div>
                ))}
              </div>
            )}
          </section>
        </div>

        <aside className="stack">
          <section className="card">
            <SectionHead eyebrow="Provenance" title="Run details" />
            <div className="small stack">
              <div className="between"><span className="muted">run id</span><span className="mono">{run.id}</span></div>
              <div className="between"><span className="muted">model</span><span>{run.model_provider}/{run.model_name}</span></div>
              <div className="between"><span className="muted">started</span><span>{time(run.started_at)}</span></div>
              <div className="between"><span className="muted">finished</span><span>{time(run.finished_at) || "—"}</span></div>
              <div className="between"><span className="muted">cost</span><span>${(run.cost_usd || 0).toFixed(4)}</span></div>
            </div>
            {run.error && <div className="inline-error" style={{ marginTop: 10 }}><Icon name="alert" size={14} />{run.error}</div>}
          </section>
          <section className="card soft">
            <div className="eyebrow">What you are seeing</div>
            <p className="small" style={{ margin: 0 }}>Tool calls and results, not private reasoning. If a claim has no citation or tool result, treat it as unverified.</p>
          </section>
        </aside>
      </div>
    </>
  );
}

function latestTool(tools: any[]): string {
  const tool = tools[tools.length - 1];
  return tool ? String(tool.tool_name || "") : "";
}

function lastActivityAt(run: any, messages: any[], tools: any[]): string {
  const values = [
    run.started_at,
    ...tools.flatMap((tool) => [tool.finished_at, tool.started_at]),
    ...messages.map((message) => message.created_at),
  ]
    .filter(Boolean)
    .map((value) => new Date(value).getTime())
    .filter((value) => Number.isFinite(value));
  return new Date(values.length ? Math.max(...values) : Date.now()).toISOString();
}

function ago(ms: number): string {
  if (ms < 60_000) return `${Math.max(0, Math.round(ms / 1000))}s`;
  if (ms < 3_600_000) return `${Math.floor(ms / 60_000)}m`;
  return `${Math.floor(ms / 3_600_000)}h`;
}

function findQuestions(value: any): any[] {
  if (!value) return [];
  if (Array.isArray(value)) {
    for (const item of value) {
      const found = findQuestions(item);
      if (found.length) return found;
    }
    return [];
  }
  if (typeof value === "object") {
    if (Array.isArray(value.questions) && value.questions.length) return value.questions;
    for (const item of Object.values(value)) {
      const found = findQuestions(item);
      if (found.length) return found;
    }
  }
  return [];
}
