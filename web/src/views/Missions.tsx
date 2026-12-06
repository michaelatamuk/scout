import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api, errorMessage } from "../api";
import { Button, Empty, Icon, InlineError, Markdown, Pill, SectionHead, Spinner, StatePill } from "../components";
import { date, time } from "../format";
import { href, navigate } from "../router";
import type { Mission } from "../types";

const TYPES = [
  ["application", "Application", "Tailor, approve, submit, and track a specific role."],
  ["role_evaluation", "Evaluate a role", "Investigate a job and decide whether it is worth applying."],
  ["market_scan", "Market scan", "Find and triage roles from configured sources."],
  ["positioning", "Positioning", "Build or update the profile, CV base, and target strategy."],
  ["interview_prep", "Interview prep", "Prepare questions, STAR stories, and research."],
  ["onboarding", "Onboarding", "Plan the first 30/60/90 days in a new role."],
  ["follow_up", "Follow-up", "Nudge applications and record outcomes."],
  ["source_repair", "Source repair", "Diagnose and fix source coverage."],
  ["outcome_learning", "Outcome learning", "Turn results into a better strategy."],
] as const;

export function MissionsView() {
  const queryClient = useQueryClient();
  const [open, setOpen] = useState(false);
  const [type, setType] = useState("application");
  const [title, setTitle] = useState("");
  const [goal, setGoal] = useState("");
  const [criteria, setCriteria] = useState("");
  const missions = useQuery<{ items: Mission[] }>({ queryKey: ["missions"], queryFn: () => api.get("/api/missions") });
  const create = useMutation({
    mutationFn: () => api.post<{ mission: Mission; run?: any }>("/api/missions", { type, title, goal, success_criteria: criteria, start: true }),
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ["missions"] });
      queryClient.invalidateQueries({ queryKey: ["today"] });
      setOpen(false);
      navigate(data.run ? `/agent/${data.run.id}` : `/missions/${data.mission.id}`);
    },
  });

  const items = missions.data?.items || [];
  return (
    <>
      <div className="page-head">
        <div>
          <div className="eyebrow">The unit of work</div>
          <h1>Missions</h1>
          <p>A mission is a durable career goal. Scout owns the plan, advances safe steps, and pauses when you need to decide.</p>
        </div>
        <Button variant="primary" onClick={() => setOpen(!open)}><Icon name="plus" size={16} /> New mission</Button>
      </div>

      {open && (
        <div className="card" style={{ marginBottom: 20 }}>
          <SectionHead eyebrow="Delegate a goal" title="What should Scout own?" />
          <div className="grid-form">
            <div className="field"><label>Mission type</label><select value={type} onChange={(e) => setType(e.target.value)}>{TYPES.map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></div>
            <div className="field"><label>Title</label><input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Land a senior backend role" /></div>
            <div className="field" style={{ gridColumn: "1 / -1" }}><label>Goal</label><textarea value={goal} onChange={(e) => setGoal(e.target.value)} placeholder="Find a senior backend role in Tel Aviv, hybrid, at least ₪40k, and apply carefully." /></div>
            <div className="field" style={{ gridColumn: "1 / -1" }}><label>Success criteria</label><input value={criteria} onChange={(e) => setCriteria(e.target.value)} placeholder="3 strong roles shortlisted; 1 tailored application approved." /></div>
          </div>
          <div className="actions" style={{ marginTop: 12 }}>
            <Button variant="primary" disabled={!title.trim() || !goal.trim() || create.isPending} onClick={() => create.mutate()}>{create.isPending ? "Starting…" : "Create and run"}</Button>
            <Button variant="quiet" onClick={() => setOpen(false)}>Cancel</Button>
          </div>
          <InlineError error={create.error} />
        </div>
      )}

      {missions.isLoading && <Spinner label="Loading missions" />}
      {missions.error && <InlineError error={missions.error} />}
      {items.length === 0 && !missions.isLoading && (
        <Empty title="No missions yet" action={<Button variant="primary" onClick={() => setOpen(true)}>Create the first one</Button>}>
          Delegate a goal. Scout will plan it, work the safe steps, and ask for approval before anything leaves the machine.
        </Empty>
      )}
      <div className="mission-list">
        {items.map((mission) => (
          <a key={mission.id} href={href(`/missions/${mission.id}`)} className="card mission-card" style={{ textDecoration: "none", color: "inherit" }}>
            <div>
              <div className="row wrap" style={{ marginBottom: 5 }}>
                <StatePill state={mission.status} />
                <span className="small muted">{mission.type.replace(/_/g, " ")}</span>
                {mission.pending_approvals ? <Pill tone="warn">{mission.pending_approvals} approval</Pill> : null}
              </div>
              <div className="mission-title">{mission.title}</div>
              <div className="mission-meta">{mission.goal}</div>
              <div className="row small muted" style={{ marginTop: 7 }}>
                <Icon name="route" size={14} />
                <span>{mission.step_counts?.done || 0} done · {mission.step_counts?.pending || 0} pending · {mission.step_counts?.waiting || 0} waiting</span>
                {mission.next_action && <><span>·</span><span>Next: {mission.next_action.title}</span></>}
              </div>
            </div>
            <Icon name="chevron" />
          </a>
        ))}
      </div>
    </>
  );
}

export function MissionView({ id }: { id: string }) {
  const queryClient = useQueryClient();
  const [goal, setGoal] = useState("");
  const mission = useQuery<Mission>({ queryKey: ["mission", id], queryFn: () => api.get(`/api/missions/${id}`), refetchInterval: 8000 });
  const run = useMutation({
    mutationFn: (stepId?: string) => api.post<{ id: string }>(`/api/missions/${id}/run${stepId ? `?step_id=${stepId}` : ""}`),
    onSuccess: (data) => { queryClient.invalidateQueries({ queryKey: ["mission", id] }); navigate(`/agent/${data.id}`); },
  });
  const complete = useMutation({
    mutationFn: (stepId: string) => api.post(`/api/missions/${id}/steps/${stepId}/complete`, { note: "Done in the UI" }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["mission", id] }),
  });
  const ask = useMutation({
    mutationFn: () => api.post<{ run: any }>("/api/agent/chat", { kind: "chat", goal, mission_id: id }),
    onSuccess: (data) => { setGoal(""); queryClient.invalidateQueries({ queryKey: ["mission", id] }); navigate(`/agent/${data.run.id}`); },
  });
  const patch = useMutation({
    mutationFn: (fields: any) => api.patch(`/api/missions/${id}`, fields),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["mission", id] }),
  });

  if (mission.isLoading) return <Spinner label="Reading mission" />;
  if (mission.error || !mission.data) return <Empty title="Mission not found">It may have been removed. <a href={href("/missions")}>Back to missions</a></Empty>;
  const m = mission.data;
  const steps = m.steps || [];
  const running = steps.find((step: any) => step.status === "running");
  const nextPending = steps.find((step: any) => step.owner === "agent" && ["pending", "failed"].includes(step.status));
  return (
    <>
      <div className="page-head">
        <div>
          <div className="row wrap" style={{ marginBottom: 6 }}><StatePill state={m.status} /><span className="small muted">{m.type.replace(/_/g, " ")} · priority {m.priority}</span></div>
          <h1>{m.title}</h1>
          <p>{m.goal}</p>
          {m.success_criteria && <p className="small muted">Success: {m.success_criteria}</p>}
        </div>
        <div className="actions">
          {running ? (
            <Button variant="primary" href={running.agent_run_id ? `/agent/${running.agent_run_id}` : undefined} disabled={!running.agent_run_id}><Icon name="play" size={15} /> {running.agent_run_id ? "View running step" : `Step ${running.seq} running…`}</Button>
          ) : (
            <Button variant="primary" onClick={() => run.mutate(nextPending?.id)} disabled={run.isPending || m.status === "done" || !nextPending}><Icon name="play" size={15} /> {nextPending ? "Run next step" : "No queued steps"}</Button>
          )}
          {m.status === "active" && <Button variant="ghost" onClick={() => patch.mutate({ status: "waiting" })}><Icon name="pause" size={15} /> Pause</Button>}
          {m.status === "waiting" && <Button variant="ghost" onClick={() => patch.mutate({ status: "active" })}>Resume</Button>}
          <Button variant="quiet" onClick={() => patch.mutate({ status: "abandoned" })}>Abandon</Button>
        </div>
      </div>

      {m.outcome && (
        <section className="card soft" style={{ marginBottom: 18 }}>
          <SectionHead eyebrow="Outcome" title="What Scout found" aside={<Button variant="quiet" href={`/agent/${m.outcome.run_id}`}>Full run</Button>} />
          {(m.outcome.jobs || []).length > 0 ? (
            <div className="stack" style={{ gap: 10 }}>
              <p className="small muted" style={{ margin: 0 }}>
                Scout found {(m.outcome.jobs || []).length} roles. The first is the recommended starting point.
              </p>
              {(m.outcome.jobs || []).map((job: any, index: number) => (
                <div key={job.id} className="card" style={{ boxShadow: "none", margin: 0 }}>
                  <div className="between">
                    <div>
                      <div className="row wrap" style={{ marginBottom: 3 }}>
                        <Pill tone={index === 0 ? "good" : ""}>{index === 0 ? "Primary pick" : `Option ${index + 1}`}</Pill>
                        <strong>{job.title}</strong>
                      </div>
                      <div className="small muted">{job.company} · {job.location || "location not stated"}{job.remote_mode ? ` · ${job.remote_mode}` : ""}</div>
                    </div>
                    <div className="right">
                      <strong>{job.score ?? "—"}</strong>
                      <div className="small muted">{job.verdict || "unrated"}</div>
                    </div>
                  </div>
                  {((job.strengths || []).length > 0 || (job.gaps || []).length > 0) && (
                    <div className="stack small" style={{ gap: 5, marginTop: 8 }}>
                      {(job.strengths || []).length > 0 && (
                        <div className="row wrap"><span className="muted">Strong:</span>{(job.strengths || []).map((item: string) => <Pill tone="good" key={item}>{item}</Pill>)}</div>
                      )}
                      {(job.gaps || []).length > 0 && (
                        <div className="row wrap"><span className="muted">Gaps:</span>{(job.gaps || []).map((item: string) => <Pill key={item}>{item}</Pill>)}</div>
                      )}
                    </div>
                  )}
                  <div className="actions" style={{ marginTop: 8 }}>
                    <Button variant="quiet" href={`/jobs/${job.id}`}>Open role</Button>
                    {job.url && <a className="btn btn-quiet" href={job.url} target="_blank" rel="noreferrer noopener">Posting ↗</a>}
                  </div>
                </div>
              ))}
            </div>
          ) : (
            <p className="muted">No structured roles were found in this outcome.</p>
          )}
          <details style={{ marginTop: 12 }}>
            <summary className="small muted">Full analysis</summary>
            <Markdown text={m.outcome.content} />
          </details>
        </section>
      )}

      <div className="grid sidebar">
        <div className="stack">
          <section className="card">
            <SectionHead eyebrow="Agent plan" title="Steps" aside={<span className="small muted">The agent can replan</span>} />
            <div className="steps">
              {steps.map((step: any) => (
                <div className={`step ${step.status} owner-${step.owner}`} key={step.id}>
                  <div className="step-dot">{step.status === "done" ? <Icon name="check" size={10} /> : step.status === "failed" ? <Icon name="x" size={10} /> : step.seq}</div>
                  <div>
                    <div className="step-title">{step.title}</div>
                    <div className="step-note">{step.status === "running" ? "Running now" : step.status === "waiting" ? "Waiting for you" : step.owner === "human" ? "Needs you" : step.agent_run_id ? "Agent run" : "Queued"}{step.due_at ? ` · ${date(step.due_at)}` : ""}</div>
                  </div>
                  <div className="row">
                    {step.agent_run_id && ["done", "running", "waiting"].includes(step.status) && <Button variant="quiet" href={`/agent/${step.agent_run_id}`}>View run</Button>}
                    {["pending", "failed"].includes(step.status) && step.owner === "human" && <Button variant="quiet" onClick={() => complete.mutate(step.id)}>Mark done</Button>}
                    {["pending", "failed"].includes(step.status) && step.owner === "agent" && <Button variant="quiet" onClick={() => run.mutate(step.id)}>{step.status === "failed" ? "Retry" : "Run"}</Button>}
                    {step.status === "done" && step.owner === "agent" && (
                      <Button variant="quiet" disabled={!!running} onClick={() => { if (window.confirm("Rerun this step? Scout will create a new run and keep the old trace.")) run.mutate(step.id); }}>Rerun</Button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </section>

          {(m.links || []).length > 0 && (
            <section className="card">
              <SectionHead eyebrow="Next" title="Follow-up missions" />
              <div className="nav-list">
                {(m.links || []).map((item: any) => (
                  <a key={item.id} href={href(`/missions/${item.id}`)} className="list-row" style={{ textDecoration: "none", color: "inherit", borderRadius: 8 }}>
                    <StatePill state={item.status} />
                    <div className="grow">
                      <div className="job-title">{item.title}</div>
                      <div className="job-meta">{item.goal}</div>
                    </div>
                    <Icon name="chevron" size={14} />
                  </a>
                ))}
              </div>
            </section>
          )}

          <section className="card">
            <SectionHead eyebrow="Ask Scout" title="Steer the mission" />
            <div className="goal-box">
              <textarea value={goal} onChange={(e) => setGoal(e.target.value)} placeholder="Change the target, explain a step, or ask Scout to revise the plan…" />
              <Button variant="primary" onClick={() => ask.mutate()} disabled={!goal.trim() || ask.isPending}><Icon name="arrow" size={16} /></Button>
            </div>
            <InlineError error={ask.error || run.error} />
          </section>

          <section className="card">
            <SectionHead eyebrow="Trace" title="Recent runs" />
            {(m.runs || []).length === 0 ? <p className="muted">No runs yet.</p> : (
              <div className="nav-list">
                {(m.runs || []).map((r) => (
                  <a key={r.id} href={href(`/agent/${r.id}`)} className="list-row" style={{ textDecoration: "none", color: "inherit", borderRadius: 8 }}>
                    <StatePill state={r.status} />
                    <div className="grow"><div className="job-title">{r.kind.replace(/_/g, " ")}</div><div className="job-meta">{r.goal.slice(0, 120)}</div></div>
                    <span className="small faint">{time(r.started_at)}</span>
                    <Icon name="chevron" size={14} />
                  </a>
                ))}
              </div>
            )}
          </section>
        </div>

        <aside className="stack">
          <section className="card">
            <SectionHead eyebrow="Timeline" title="Events" />
            {(m.events || []).slice().reverse().slice(0, 8).map((event: any) => (
              <div key={event.id} style={{ padding: "8px 0", borderBottom: "1px dashed var(--line)" }}>
                <div className="small">{event.summary}</div>
                <div className="small faint">{event.type} · {time(event.at)}</div>
              </div>
            ))}
          </section>
          <section className="card">
            <SectionHead eyebrow="Artifacts" title="Produced" />
            {(m.artifacts || []).length === 0 ? <p className="muted small">Nothing yet.</p> : (m.artifacts || []).map((a: any) => (
              <div key={a.id} className="row small" style={{ padding: "5px 0" }}><Icon name="file" size={14} /><span>{a.kind}: {a.entity_id}</span></div>
            ))}
          </section>
          <section className="card soft">
            <div className="eyebrow">Agent ownership</div>
            <p className="small" style={{ margin: 0 }}>Scout advances safe steps. It pauses for approvals and asks when information is missing. You can pause, steer, or abandon at any time.</p>
          </section>
        </aside>
      </div>
    </>
  );
}
