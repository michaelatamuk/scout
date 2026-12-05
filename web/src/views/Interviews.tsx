import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api";
import { Button, Empty, Icon, InlineError, Markdown, Pill, SectionHead, Spinner, StatePill } from "../components";
import { date, time } from "../format";
import { href, navigate } from "../router";
import type { Interview } from "../types";

export function InterviewsView() {
  const interviews = useQuery<{ items: Interview[] }>({ queryKey: ["interviews"], queryFn: () => api.get("/api/interviews") });
  return (
    <>
      <div className="page-head">
        <div>
          <div className="eyebrow">Mission: interview prep</div>
          <h1>Interviews</h1>
          <p>Preparation grounded in the role and your facts. Missing results are marked, not invented.</p>
        </div>
        <Button variant="ghost" href="/agent"><Icon name="spark" size={16} /> Ask Scout to prepare</Button>
      </div>
      {interviews.isLoading && <Spinner label="Loading interviews" />}
      {interviews.error && <InlineError error={interviews.error} />}
      {(interviews.data?.items || []).length === 0 && !interviews.isLoading ? (
        <Empty title="No interviews yet" action={<Button variant="primary" href="/applications">Open an application</Button>}>
          When an application reaches an interview, Scout can build the prep mission.
        </Empty>
      ) : (
        <div className="mission-list">
          {(interviews.data?.items || []).map((interview) => (
            <a key={interview.id} href={href(`/interviews/${interview.id}`)} className="card mission-card" style={{ textDecoration: "none", color: "inherit" }}>
              <div>
                <div className="row wrap"><StatePill state={interview.status} /><span className="small muted">{interview.stage}</span></div>
                <div className="mission-title">{interview.job_title || interview.job_company || "Interview"}</div>
                <div className="mission-meta">{interview.job_company || ""} · {interview.format} · {time(interview.scheduled_at) || "not scheduled"}</div>
              </div>
              <Icon name="chevron" />
            </a>
          ))}
        </div>
      )}
    </>
  );
}

export function InterviewView({ id }: { id: string }) {
  const queryClient = useQueryClient();
  const interview = useQuery<Interview>({ queryKey: ["interview", id], queryFn: () => api.get(`/api/interviews/${id}`) });
  const prepare = useMutation({
    mutationFn: () => api.post(`/api/interviews/${id}/prepare`),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["interview", id] }),
  });
  const practice = useMutation({
    mutationFn: () => api.post<{ id: string }>(`/api/interviews/${id}/practice`),
    onSuccess: (run) => navigate(`/agent/${run.id}`),
  });
  const study = useMutation({
    mutationFn: () => api.post(`/api/interviews/${id}/study`),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["interview", id] }),
  });
  const topic = useMutation({
    mutationFn: ({ topicId, status, confidence }: { topicId: string; status: string; confidence?: number }) =>
      api.patch(`/api/interviews/study/${topicId}`, { status, confidence }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["interview", id] }),
  });
  const [wentWell, setWentWell] = useState("");
  const [wentPoorly, setWentPoorly] = useState("");
  const [questionsAsked, setQuestionsAsked] = useState("");
  const [nextStep, setNextStep] = useState("");
  const [thankYou, setThankYou] = useState<{ subject: string; body: string } | null>(null);
  const [session, setSession] = useState<string[]>([]);
  const review = useMutation({
    mutationFn: ({ topicId, result }: { topicId: string; result: string }) =>
      api.post(`/api/interviews/study/${topicId}/review`, { result }),
    onSuccess: () => {
      setSession((queue) => queue.slice(1));
      queryClient.invalidateQueries({ queryKey: ["interview", id] });
    },
  });
  const debrief = useMutation({
    mutationFn: () => api.post(`/api/interviews/${id}/debrief`, {
      went_well: wentWell,
      went_poorly: wentPoorly,
      questions: questionsAsked.split("\n").map((item) => item.trim()).filter(Boolean),
      next_step: nextStep,
    }),
    onSuccess: () => {
      setWentWell("");
      setWentPoorly("");
      setQuestionsAsked("");
      setNextStep("");
      queryClient.invalidateQueries({ queryKey: ["interview", id] });
    },
  });
  const thank = useMutation({
    mutationFn: () => api.get<{ subject: string; body: string }>(`/api/interviews/${id}/thank-you`),
    onSuccess: (data) => setThankYou(data),
  });
  const research = useMutation({
    mutationFn: () => {
      const jobId = interview.data?.job_id;
      if (!jobId) throw new Error("This interview has no job to research.");
      return api.post(`/api/jobs/${jobId}/research`);
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["interview", id] }),
  });
  if (interview.isLoading) return <Spinner label="Reading interview" />;
  if (interview.error || !interview.data) return <Empty title="Interview not found"><a href={href("/interviews")}>Back</a></Empty>;
  const i = interview.data;
  const questions = i.questions || [];
  const groups = Array.from(new Set(questions.map((q: any) => q.category)));
  const studyTopics = i.study || [];
  const sessionTopic = studyTopics.find((item: any) => item.id === session[0]);
  return (
    <>
      <div className="page-head">
        <div>
          <div className="row wrap" style={{ marginBottom: 6 }}><StatePill state={i.status} /><span className="small muted">{i.stage} · {time(i.scheduled_at)}</span></div>
          <h1>{i.job_title || i.job_company || "Interview"}</h1>
          <p>{i.job_company} · {i.format} · {i.location || "location not stated"}</p>
        </div>
        <div className="actions">
          <Button variant="primary" onClick={() => prepare.mutate()} disabled={prepare.isPending}>{prepare.isPending ? "Preparing…" : "Prepare with Scout"}</Button>
          <Button variant="ghost" onClick={() => practice.mutate()} disabled={practice.isPending}><Icon name="mic" size={16} /> {practice.isPending ? "Starting…" : "Practice"}</Button>
          {i.scheduled_at && <a className="btn btn-ghost" href={`/api/interviews/${id}/calendar.ics`}><Icon name="download" size={15} /> Add to calendar</a>}
        </div>
      </div>
      <InlineError error={prepare.error || practice.error} />
      <div className="grid sidebar">
        <div className="stack">
          <section className="card">
            <SectionHead eyebrow="Questions" title={`${questions.length} prepared`} />
            {questions.length === 0 ? <p className="muted">No questions yet. Use “Prepare with Scout”.</p> : groups.map((group) => (
              <div key={String(group)} style={{ marginBottom: 14 }}>
                <Pill>{String(group)}</Pill>
                {(questions.filter((q: any) => q.category === group)).map((q: any) => (
                  <div className="claim" key={q.id} style={{ marginTop: 7 }}>
                    <div className="claim-text">{q.question}</div>
                    {q.why && <div className="claim-meta">{q.why}</div>}
                    {q.suggested_answer_md && <Markdown text={q.suggested_answer_md} />}
                  </div>
                ))}
              </div>
            ))}
          </section>
          <section className="card">
            <SectionHead
              eyebrow="Study plan"
              title={`${studyTopics.length} topics`}
              aside={<div className="actions"><Button variant="quiet" onClick={() => setSession(studyTopics.map((item: any) => item.id))} disabled={studyTopics.length === 0}>Study</Button><Button variant="quiet" onClick={() => study.mutate()} disabled={study.isPending}>{study.isPending ? "Building…" : "Build plan"}</Button></div>}
            />
            {sessionTopic ? (
              <div className="card soft">
                <div className="between">
                  <div className="eyebrow" style={{ margin: 0 }}>Study session · {session.length} left</div>
                  <Button variant="quiet" onClick={() => setSession([])}>End</Button>
                </div>
                <h3 style={{ marginTop: 8 }}>{sessionTopic.title}</h3>
                <p className="small muted">{sessionTopic.why}</p>
                {sessionTopic.practice && <p className="small"><strong>Your turn:</strong> {sessionTopic.practice}</p>}
                {(sessionTopic.resources || []).map((resource: any) => (
                  <a className="small" key={resource.url} href={resource.url} target="_blank" rel="noreferrer noopener">{resource.name} ↗</a>
                ))}
                <div className="actions" style={{ marginTop: 12 }}>
                  <button className="pill bad" onClick={() => review.mutate({ topicId: sessionTopic.id, result: "again" })} disabled={review.isPending}>Again · 1 day</button>
                  <button className="pill" onClick={() => review.mutate({ topicId: sessionTopic.id, result: "good" })} disabled={review.isPending}>Good · 3 days</button>
                  <button className="pill good" onClick={() => review.mutate({ topicId: sessionTopic.id, result: "easy" })} disabled={review.isPending}>Easy · 7 days</button>
                </div>
                <InlineError error={review.error} />
              </div>
            ) : studyTopics.length === 0 ? <p className="muted">Build a plan from the job requirements and your gaps.</p> : studyTopics.map((item: any) => (
              <div key={item.id} style={{ padding: "10px 0", borderBottom: "1px dashed var(--line)" }}>
                <div className="between">
                  <strong className="small">{item.title}</strong>
                  <Pill tone={item.status === "confident" ? "good" : item.status === "weak" ? "bad" : ""}>{item.status} · {item.confidence}%</Pill>
                </div>
                <div className="small muted">{item.why}{item.next_review_at ? ` · review ${date(item.next_review_at)}` : ""}</div>
                {(item.resources || []).map((resource: any) => (
                  <a className="small" key={resource.url} href={resource.url} target="_blank" rel="noreferrer noopener">{resource.name} ↗</a>
                ))}
                {item.practice && <div className="small">{item.practice}</div>}
                <div className="row wrap" style={{ marginTop: 6 }}>
                  <button className="pill plain" onClick={() => topic.mutate({ topicId: item.id, status: "studying" })}>studying</button>
                  <button className="pill good" onClick={() => topic.mutate({ topicId: item.id, status: "confident", confidence: 85 })}>confident</button>
                  <button className="pill bad" onClick={() => topic.mutate({ topicId: item.id, status: "weak", confidence: 25 })}>weak</button>
                </div>
              </div>
            ))}
            <InlineError error={study.error || topic.error} />
          </section>

          <section className="card">
            <SectionHead eyebrow="STAR" title="Stories from your facts" />
            {(i.stories || []).length === 0 ? <p className="muted">No STAR stories yet. Add achievements to your profile.</p> : (i.stories || []).map((story: any) => (
              <div key={story.id} style={{ padding: "10px 0", borderBottom: "1px dashed var(--line)" }}>
                <strong>{story.title}</strong>
                <div className="small muted">S: {story.situation || "—"} · T: {story.task || "—"}</div>
                <div className="small">A: {story.action}</div>
                <div className="small" style={{ color: story.result === "result not recorded" ? "var(--warn)" : "var(--ink)" }}>R: {story.result}</div>
              </div>
            ))}
          </section>

          <section className="card">
            <SectionHead eyebrow="After the interview" title="Debrief" />
            <div className="grid-form">
              <div className="field"><label>What went well</label><textarea value={wentWell} onChange={(e) => setWentWell(e.target.value)} rows={2} /></div>
              <div className="field"><label>What was hard</label><textarea value={wentPoorly} onChange={(e) => setWentPoorly(e.target.value)} rows={2} /></div>
              <div className="field" style={{ gridColumn: "1 / -1" }}><label>Questions they asked (one per line)</label><textarea value={questionsAsked} onChange={(e) => setQuestionsAsked(e.target.value)} rows={3} /></div>
              <div className="field" style={{ gridColumn: "1 / -1" }}><label>Next step</label><input value={nextStep} onChange={(e) => setNextStep(e.target.value)} placeholder="Follow up Friday; study Kafka consumer lag" /></div>
            </div>
            <div className="actions" style={{ marginTop: 10 }}>
              <Button variant="primary" onClick={() => debrief.mutate()} disabled={debrief.isPending}>{debrief.isPending ? "Saving…" : "Save debrief"}</Button>
              <Button variant="ghost" onClick={() => thank.mutate()} disabled={thank.isPending}>{thank.isPending ? "Drafting…" : "Draft thank-you"}</Button>
            </div>
            <InlineError error={debrief.error || thank.error} />
            {thankYou && (
              <div className="card soft" style={{ marginTop: 12 }}>
                <div className="between"><strong className="small">{thankYou.subject}</strong><button className="pill plain" onClick={() => navigator.clipboard?.writeText(`${thankYou.subject}\n\n${thankYou.body}`)}>copy</button></div>
                <pre style={{ whiteSpace: "pre-wrap", margin: 0 }}>{thankYou.body}</pre>
              </div>
            )}
            {(i.debriefs || []).slice(0, 1).map((item: any) => (
              <div key={item.id} className="small muted" style={{ marginTop: 10 }}>
                Last debrief: {item.went_well || item.went_poorly || item.next_step || "recorded"}
              </div>
            ))}
          </section>
        </div>
        <aside className="stack">
          <section className="card">
            <SectionHead
              eyebrow="Research"
              title="What we know"
              aside={<Button variant="quiet" onClick={() => research.mutate()} disabled={!i.job_id || research.isPending}>{research.isPending ? "Researching…" : "Research company"}</Button>}
            />
            {i.research?.content_md ? <Markdown text={i.research.content_md} /> : <p className="muted small">No sourced research yet. Scout will not invent company facts.</p>}
            {(i.research?.sources || []).map((source: any) => <div className="small" key={source.url}><a href={source.url} target="_blank" rel="noreferrer noopener">{source.title || source.url}</a></div>)}
            <InlineError error={research.error} />
          </section>
          <section className="card clay">
            <div className="eyebrow">Honesty</div>
            <p className="small" style={{ margin: 0 }}>STAR stories link to real facts. If the result is missing, it says “result not recorded” rather than inventing one.</p>
          </section>
        </aside>
      </div>
    </>
  );
}
