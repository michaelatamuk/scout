import { useMutation, useQueryClient } from "@tanstack/react-query";
import { api, errorMessage } from "../api";
import { Button, Empty, Icon, Markdown, Pill, ScoreRing, SectionHead, Spinner, StatePill } from "../components";
import { href } from "../router";
import type { Today } from "../types";
import { salary, time } from "../format";

export function TodayView({ today, loading, error }: { today?: Today; loading: boolean; error: unknown }) {
  const queryClient = useQueryClient();
  const decide = useMutation({
    mutationFn: ({ id, decision }: { id: string; decision: string }) => api.post(`/api/approvals/${id}/decide`, { decision, note: "" }),
    onSuccess: () => queryClient.invalidateQueries(),
  });
  const execute = useMutation({
    mutationFn: (id: string) => api.post(`/api/approvals/${id}/execute`, { confirm: true }),
    onSuccess: () => queryClient.invalidateQueries(),
  });
  const weeklyReview = useMutation({
    mutationFn: () => api.post<any>("/api/review", {}),
    onSuccess: () => queryClient.invalidateQueries(),
  });

  if (loading) return <Spinner label="Reading today's plan" />;
  if (error) return <Empty title="Scout is not reachable">Start the local server with <code>scout serve</code>. {String(error)}</Empty>;
  if (!today) return null;

  const activeMissions = today.missions.filter((m) => ["active", "waiting", "blocked"].includes(m.status));
  const done = today.missions.filter((m) => m.status === "done").length;
  const strong = today.brief?.data?.data?.strong_matches || 0;

  return (
    <>
      <div className="page-head">
        <div>
          <div className="eyebrow">{new Date(today.date + "T12:00:00").toLocaleDateString(undefined, { weekday: "long", month: "long", day: "numeric" })}</div>
          <h1>Scout's plan for today.</h1>
          <p>Not a feed. The agent read your missions, sources, approvals, and follow-ups and decided what deserves your attention.</p>
        </div>
        <div className="actions">
          <Button href="/agent" variant="ghost"><Icon name="spark" size={16} /> Agent console</Button>
          <Button href="/missions" variant="primary"><Icon name="route" size={16} /> New mission</Button>
        </div>
      </div>

      <div className="stat-strip">
        <div className="stat"><strong>{activeMissions.length}</strong><span>active missions</span></div>
        <div className="stat"><strong>{today.approvals.length}</strong><span>waiting for you</span></div>
        <div className="stat"><strong>{today.followups.length}</strong><span>follow-ups due</span></div>
        <div className="stat"><strong>{today.coverage.percent}%</strong><span>agent-owned</span></div>
      </div>

      <div className="grid sidebar" style={{ marginTop: 20 }}>
        <div className="stack">
          <section className="card">
            <div className="between">
              <div className="eyebrow" style={{ margin: 0 }}>Daily brief · agent run</div>
              <a className="small" href={href("/agent")}>Open trace →</a>
            </div>
            {today.brief ? <Markdown text={today.brief.content_md} /> : <p className="muted">No brief yet. Ask Scout to run the daily review.</p>}
            <div className="divider" />
            <div className="row wrap">
              <Button variant="primary" onClick={() => api.post("/api/agent/runs", { kind: "daily_brief", goal: "Run the daily chief-of-staff review." })}>
                <Icon name="refresh" size={15} /> Run daily brief
              </Button>
              <Button variant="ghost" href="/jobs">Review matches</Button>
            </div>
          </section>

          <section>
            <SectionHead eyebrow="Agent-owned" title="Missions in motion" aside={<a className="small" href={href("/missions")}>All missions →</a>} />
            {activeMissions.length === 0 ? (
              <Empty title="No active missions" action={<Button href="/missions" variant="primary">Start one</Button>}>
                Scout works best when you delegate a goal. Tell it what you want to land.
              </Empty>
            ) : (
              <div className="mission-list">
                {activeMissions.slice(0, 5).map((mission) => (
                  <a key={mission.id} href={href(`/missions/${mission.id}`)} className="card mission-card" style={{ textDecoration: "none", color: "inherit" }}>
                    <div>
                      <div className="row" style={{ marginBottom: 4 }}>
                        <Pill tone={mission.status === "waiting" ? "warn" : mission.status === "blocked" ? "bad" : "good"}>{mission.status}</Pill>
                        <span className="small muted">{mission.type.replace(/_/g, " ")}</span>
                      </div>
                      <div className="mission-title">{mission.title}</div>
                      <div className="mission-meta">{mission.goal}</div>
                      <div className="row small muted" style={{ marginTop: 8 }}>
                        <Icon name="route" size={14} />
                        <span>{mission.step_counts?.done || 0} done · {mission.step_counts?.pending || 0} pending · {mission.step_counts?.waiting || 0} waiting</span>
                      </div>
                    </div>
                    <Icon name="chevron" />
                  </a>
                ))}
              </div>
            )}
          </section>

          <section>
            <SectionHead eyebrow="Your evidence" title="Recent jobs" aside={<a className="small" href={href("/jobs")}>All jobs →</a>} />
            <div className="card flush">
              <div className="list-row">
                <div className="grow">
                  <div className="job-title">The job list is a view of Scout's missions.</div>
                  <div className="job-why">Scout evaluates roles inside a market scan, explains the fit with posting and CV evidence, and proposes what to do next.</div>
                </div>
                <Button href="/jobs" variant="ghost">Open jobs</Button>
              </div>
            </div>
          </section>
        </div>

        <aside className="stack">
          <section>
            <SectionHead
              eyebrow="Weekly review"
              title={today.weekly?.week_start ? `Week of ${today.weekly.week_start}` : "This week"}
              aside={<Button variant="quiet" onClick={() => weeklyReview.mutate()} disabled={weeklyReview.isPending}>{weeklyReview.isPending ? "Building…" : today.weekly?.priorities?.length ? "Refresh" : "Build"}</Button>}
            />
            <div className="card soft">
              {(today.weekly?.priorities || []).length === 0 ? (
                <p className="small muted" style={{ margin: 0 }}>Build a short review of the pipeline and this week's priorities.</p>
              ) : (
                <div className="stack" style={{ gap: 8 }}>
                  {(today.weekly.priorities || []).slice(0, 4).map((item: any) => (
                    <a key={item.title} href={href(item.href || "/")} className="small" style={{ textDecoration: "none" }}>
                      <strong>{item.title}</strong>
                      <div className="muted">{item.detail}</div>
                    </a>
                  ))}
                </div>
              )}
              {today.weekly?.summary && (
                <details style={{ marginTop: 8 }}>
                  <summary className="small muted">Full review</summary>
                  <Markdown text={today.weekly.summary} />
                </details>
              )}
            </div>
            {weeklyReview.error && <div className="inline-error"><Icon name="alert" size={14} />{errorMessage(weeklyReview.error)}</div>}
          </section>

          <section>
            <SectionHead eyebrow="Needs you" title="Decisions" />
            {today.approvals.length === 0 ? (
              <div className="card soft"><p className="muted" style={{ margin: 0 }}>Nothing needs approval. Scout will pause here when an outbound action is ready.</p></div>
            ) : (
              <div className="stack">
                {today.approvals.slice(0, 4).map((approval) => (
                  <div key={approval.id} className="approval-card">
                    <div className="between">
                      <Pill tone="warn">{approval.kind.replace(/_/g, " ")}</Pill>
                      <span className="small faint">{approval.expires_at ? `expires ${time(approval.expires_at)}` : ""}</span>
                    </div>
                    <h3>{approval.title}</h3>
                    <p className="small muted">{approval.summary}</p>
                    {(approval.risk_notes || []).slice(0, 3).map((note) => (
                      <div className="risk" key={note}><Icon name="alert" size={14} /><span>{note}</span></div>
                    ))}
                    <div className="row wrap" style={{ marginTop: 10 }}>
                      <Button variant="primary" onClick={() => decide.mutate({ id: approval.id, decision: "approve" })} disabled={decide.isPending}>Approve</Button>
                      <Button variant="ghost" onClick={() => execute.mutate(approval.id)} disabled={execute.isPending}>Approve & export</Button>
                      <Button variant="quiet" onClick={() => decide.mutate({ id: approval.id, decision: "reject" })}>Reject</Button>
                    </div>
                    {(decide.error || execute.error) && <div className="inline-error"><Icon name="alert" size={14} />{errorMessage(decide.error || execute.error)}</div>}
                  </div>
                ))}
              </div>
            )}
          </section>

          <section>
            <SectionHead eyebrow="Study next" title="Interview prep" />
            <div className="card flush">
              {(today.study_next || []).length === 0 ? <div className="list-row"><span className="muted">No study topics yet. Open an interview and build a plan.</span></div> :
                (today.study_next || []).map((item: any) => (
                  <a className="list-row" key={`${item.interview_id}-${item.topic_id}`} href={href(`/interviews/${item.interview_id}`)} style={{ textDecoration: "none", color: "inherit" }}>
                    <Icon name="target" size={16} />
                    <div className="grow">
                      <div className="job-title">{item.topic}</div>
                      <div className="job-meta">{item.company || item.interview_title} · {item.status} · {item.confidence || 0}%</div>
                    </div>
                    <Icon name="chevron" size={14} />
                  </a>
                ))}
            </div>
          </section>

          {(today.offers || []).length > 0 && (
            <section>
              <SectionHead eyebrow="Endgame" title="Offers" aside={<a className="small" href={href("/offers")}>Compare →</a>} />
              <div className="card flush">
                {(today.offers || []).map((offer: any) => (
                  <a className="list-row" key={offer.id} href={href("/offers")} style={{ textDecoration: "none", color: "inherit" }}>
                    <Icon name="star" size={16} />
                    <div className="grow">
                      <div className="job-title">{offer.company} {offer.rank === 1 ? "· best package" : ""}</div>
                      <div className="job-meta">{offer.title} · {offer.currency} {Number(offer.base_salary).toLocaleString()} / {offer.period} · score {offer.score}{offer.decision_by ? ` · decide by ${offer.decision_by}` : ""}</div>
                    </div>
                    <Icon name="chevron" size={14} />
                  </a>
                ))}
              </div>
            </section>
          )}

          <section>
            <SectionHead eyebrow="Next actions" title="Follow-ups" />
            <div className="card flush">
              {today.followups.length === 0 ? <div className="list-row"><span className="muted">No follow-ups due.</span></div> :
                today.followups.slice(0, 4).map((followup) => (
                  <div className="list-row" key={followup.id}>
                    <Icon name="clock" size={16} />
                    <div className="grow">
                      <div className="job-title">{followup.job_title || "Application"}</div>
                      <div className="job-meta">{followup.note || followup.kind} · due {time(followup.due_at)}</div>
                    </div>
                    <a className="small" href={href(`/applications/${followup.application_id}`)}>Open</a>
                  </div>
                ))}
            </div>
          </section>

          <section>
            <SectionHead eyebrow="Upcoming" title="Interviews" />
            <div className="card flush">
              {today.interviews.length === 0 ? <div className="list-row"><span className="muted">No interviews scheduled.</span></div> :
                today.interviews.slice(0, 3).map((interview) => (
                  <a className="list-row" key={interview.id} href={href(`/interviews/${interview.id}`)} style={{ textDecoration: "none", color: "inherit" }}>
                    <Icon name="mic" size={16} />
                    <div className="grow">
                      <div className="job-title">{interview.job_company || interview.stage}</div>
                      <div className="job-meta">{interview.stage} · {time(interview.scheduled_at)}</div>
                    </div>
                    <Icon name="chevron" size={14} />
                  </a>
                ))}
            </div>
          </section>

          <section>
            <SectionHead eyebrow="Trust" title="Agent coverage" />
            <div className="card">
              <div className="between" style={{ marginBottom: 10 }}>
                <span className="small muted">Core journeys owned by the agent</span>
                <strong>{today.coverage.percent}%</strong>
              </div>
              <div className="coverage">
                {today.coverage.items.map((item) => (
                  <div className={`coverage-item ${item.agent ? "agent" : ""}`} key={item.journey}>
                    <span className={`dot ${item.agent ? "good" : ""}`} />
                    <span>{item.label}</span>
                  </div>
                ))}
              </div>
              <div className="divider" />
              <div className="small muted">Source health: {today.sources.filter((s) => s.health === "ok").length} okay · {today.sources.filter((s) => s.health === "assisted").length} assisted · <a href={href("/sources")}>manage</a></div>
            </div>
          </section>
        </aside>
      </div>
    </>
  );
}
