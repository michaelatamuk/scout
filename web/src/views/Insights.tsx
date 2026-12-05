import { useQuery } from "@tanstack/react-query";
import { api } from "../api";
import { Empty, Icon, Pill, SectionHead, Spinner } from "../components";
import { href } from "../router";

type Learning = {
  feedback: { total: number; good: number; bad: number; top_reasons: { reason: string; count: number }[] };
  applications: Record<string, number>;
  funnel: { submitted: number; responses: number; response_rate: number; interviews: number; offers: number; rejections: number };
  sources: { name: string; jobs: number; average_score: number; applications: number }[];
  documents: { claims: number; rejected_claims: number };
  suggestions: string[];
};

export function InsightsView() {
  const learning = useQuery<Learning>({ queryKey: ["learning"], queryFn: () => api.get("/api/learning") });
  const review = useQuery<any>({ queryKey: ["review"], queryFn: () => api.get("/api/review") });

  if (learning.isLoading) return <Spinner label="Reading the learning loop" />;
  if (learning.error) return <Empty title="Insights are not available">Start the local server and try again.</Empty>;
  const data = learning.data;
  if (!data) return null;

  const states = Object.entries(data.applications).sort((a, b) => b[1] - a[1]);

  return (
    <>
      <div className="page-head">
        <div>
          <div className="eyebrow">Learning loop</div>
          <h1>What the search is teaching Scout.</h1>
          <p>Local numbers only: what you applied to, what replied, what you rejected, and what the agent should change next.</p>
        </div>
      </div>

      <div className="stat-strip">
        <div className="stat"><strong>{data.funnel.submitted}</strong><span>submitted</span></div>
        <div className="stat"><strong>{data.funnel.response_rate}%</strong><span>response rate</span></div>
        <div className="stat"><strong>{data.funnel.interviews}</strong><span>at interview</span></div>
        <div className="stat"><strong>{data.funnel.offers}</strong><span>offers</span></div>
      </div>

      <div className="grid sidebar" style={{ marginTop: 20 }}>
        <div className="stack">
          <section className="card">
            <SectionHead eyebrow="Pipeline" title="Application states" />
            {states.length === 0 ? <p className="muted">No applications yet.</p> : (
              <div className="stack" style={{ gap: 8 }}>
                {states.map(([state, count]) => (
                  <div className="between" key={state}>
                    <span className="small">{state.replace(/_/g, " ")}</span>
                    <strong>{count}</strong>
                  </div>
                ))}
              </div>
            )}
          </section>

          <section className="card">
            <SectionHead eyebrow="Feedback" title={`${data.feedback.total} match signals`} />
            <div className="row wrap" style={{ marginBottom: 10 }}>
              <Pill tone="good">{data.feedback.good} good</Pill>
              <Pill tone="bad">{data.feedback.bad} bad</Pill>
            </div>
            {data.feedback.top_reasons.length === 0 ? <p className="small muted">Mark roles good or bad on the Jobs page to teach the matcher.</p> : (
              <div className="row wrap">
                {data.feedback.top_reasons.map((item) => (
                  <Pill key={item.reason}>{item.reason} · {item.count}</Pill>
                ))}
              </div>
            )}
            <div style={{ marginTop: 12 }}>
              <a className="small" href={href("/jobs")}>Review matches →</a>
            </div>
          </section>

          <section className="card">
            <SectionHead eyebrow="Sources" title="What each source sends" />
            {data.sources.length === 0 ? <p className="muted">No sources yet.</p> : (
              <div className="stack" style={{ gap: 10 }}>
                {data.sources.map((source) => (
                  <div className="between" key={source.name}>
                    <div>
                      <strong className="small">{source.name}</strong>
                      <div className="job-meta">{source.jobs} jobs · avg score {source.average_score}</div>
                    </div>
                    <Pill>{source.applications} applied</Pill>
                  </div>
                ))}
              </div>
            )}
            <div style={{ marginTop: 12 }}>
              <a className="small" href={href("/sources")}>Manage sources →</a>
            </div>
          </section>
        </div>

        <aside className="stack">
          <section className="card soft">
            <SectionHead eyebrow="Next" title="What to change" />
            {data.suggestions.length === 0 ? <p className="small muted">Nothing to change yet.</p> : (
              <div className="stack" style={{ gap: 10 }}>
                {data.suggestions.map((item) => (
                  <div className="risk" key={item}><Icon name="target" size={14} /><span className="small">{item}</span></div>
                ))}
              </div>
            )}
          </section>

          <section className="card">
            <SectionHead eyebrow="Documents" title={`${data.documents.claims} claims`} />
            <div className="between"><span className="muted small">Rejected</span><strong>{data.documents.rejected_claims}</strong></div>
            <p className="small muted">Rejected claims are blocked from exports until you regenerate the document.</p>
            <a className="small" href={href("/documents")}>Open documents →</a>
          </section>

          <section className="card">
            <SectionHead eyebrow="This week" title={review.data?.week_start ? `Week of ${review.data.week_start}` : "No review yet"} aside={<a className="small" href={href("/")}>Open →</a>} />
            {(review.data?.priorities || []).slice(0, 3).map((item: any) => (
              <div key={item.title} className="small" style={{ marginBottom: 8 }}>
                <strong>{item.title}</strong>
                <div className="muted">{item.detail}</div>
              </div>
            ))}
          </section>
        </aside>
      </div>
    </>
  );
}
