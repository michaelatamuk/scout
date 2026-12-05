import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api";
import { Button, Empty, Icon, InlineError, Markdown, Pill, SectionHead, Spinner, StatePill } from "../components";
import { time } from "../format";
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
  if (interview.isLoading) return <Spinner label="Reading interview" />;
  if (interview.error || !interview.data) return <Empty title="Interview not found"><a href={href("/interviews")}>Back</a></Empty>;
  const i = interview.data;
  const questions = i.questions || [];
  const groups = Array.from(new Set(questions.map((q: any) => q.category)));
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
        </div>
        <aside className="stack">
          <section className="card">
            <SectionHead eyebrow="Research" title="What we know" />
            {i.research?.content_md ? <Markdown text={i.research.content_md} /> : <p className="muted small">No sourced research yet. Scout will not invent company facts.</p>}
            {(i.research?.sources || []).map((source: any) => <div className="small" key={source.url}><a href={source.url} target="_blank" rel="noreferrer noopener">{source.title || source.url}</a></div>)}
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
