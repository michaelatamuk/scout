import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api";
import { Button, InlineError, Pill, SectionHead, Spinner } from "../components";
import { navigate } from "../router";

type Offer = {
  id: string;
  company: string;
  title: string;
  location: string;
  currency: string;
  base_salary: number;
  bonus: number;
  equity_value: number;
  fx_rate?: number;
  annual_value?: number;
  annual_value_base?: number;
  score?: number;
  rank?: number;
  pros?: string[];
  cons?: string[];
  status: string;
  decision_by?: string;
  onboarding_mission_id?: string;
};

const EMPTY = {
  company: "",
  title: "",
  location: "",
  currency: "ILS",
  base_salary: "",
  bonus: "",
  equity_value: "",
  equity_years: 4,
  period: "month",
  remote_mode: "hybrid",
  commute_minutes: "",
  growth_score: 3,
  risk_score: 3,
  decision_by: "",
  fx_rate: 1,
  notes: "",
};

export function OffersView() {
  const queryClient = useQueryClient();
  const [form, setForm] = useState<any>(EMPTY);
  const [negotiation, setNegotiation] = useState<any>(null);
  const offers = useQuery<{ items: Offer[] }>({ queryKey: ["offers"], queryFn: () => api.get("/api/offers") });
  const compare = useQuery<any>({ queryKey: ["offers-compare"], queryFn: () => api.get("/api/offers/compare") });
  const add = useMutation({
    mutationFn: () => api.post("/api/offers", {
      ...form,
      base_salary: Number(form.base_salary) || 0,
      bonus: Number(form.bonus) || 0,
      equity_value: Number(form.equity_value) || 0,
      equity_years: Number(form.equity_years) || 4,
      commute_minutes: form.commute_minutes === "" ? null : Number(form.commute_minutes),
      growth_score: Number(form.growth_score) || 3,
      risk_score: Number(form.risk_score) || 3,
      fx_rate: Number(form.fx_rate) || 1,
    }),
    onSuccess: () => {
      setForm(EMPTY);
      queryClient.invalidateQueries();
    },
  });
  const negotiate = useMutation({
    mutationFn: (offerId: string) => api.get(`/api/offers/${offerId}/negotiation`),
    onSuccess: (data) => setNegotiation(data),
  });
  const accept = useMutation({
    mutationFn: (offerId: string) => api.post<{ id: string }>(`/api/offers/${offerId}/accept`, {}),
    onSuccess: (mission) => {
      queryClient.invalidateQueries();
      navigate(`/missions/${mission.id}`);
    },
  });
  const practice = useMutation({
    mutationFn: (offerId: string) => api.post<{ id: string }>(`/api/offers/${offerId}/practice`),
    onSuccess: (run) => navigate(`/agent/${run.id}`),
  });
  const decline = useMutation({
    mutationFn: (offerId: string) => api.patch(`/api/offers/${offerId}`, { status: "declined" }),
    onSuccess: () => queryClient.invalidateQueries(),
  });

  if (offers.isLoading) return <Spinner label="Loading offers" />;
  const items = compare.data?.offers || offers.data?.items || [];

  return (
    <>
      <div className="page-head">
        <div>
          <div className="eyebrow">The endgame</div>
          <h1>Offers</h1>
          <p>Compare the whole package, not just base salary. Scout ranks what you entered and drafts the negotiation; you decide and send.</p>
        </div>
      </div>

      <div className="grid sidebar">
        <div className="stack">
          <section className="card">
            <SectionHead eyebrow="Add" title="A new offer" />
            <div className="grid-form">
              <div className="field"><label>Company</label><input value={form.company} onChange={(e) => setForm({ ...form, company: e.target.value })} /></div>
              <div className="field"><label>Title</label><input value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} /></div>
              <div className="field"><label>Location</label><input value={form.location} onChange={(e) => setForm({ ...form, location: e.target.value })} /></div>
              <div className="field"><label>Currency</label><input value={form.currency} onChange={(e) => setForm({ ...form, currency: e.target.value.toUpperCase() })} /></div>
              <div className="field"><label>Base salary</label><input type="number" value={form.base_salary} onChange={(e) => setForm({ ...form, base_salary: e.target.value })} /></div>
              <div className="field"><label>Period</label><select value={form.period} onChange={(e) => setForm({ ...form, period: e.target.value })}><option value="month">month</option><option value="year">year</option></select></div>
              <div className="field"><label>Annual bonus</label><input type="number" value={form.bonus} onChange={(e) => setForm({ ...form, bonus: e.target.value })} /></div>
              <div className="field"><label>Equity value</label><input type="number" value={form.equity_value} onChange={(e) => setForm({ ...form, equity_value: e.target.value })} /></div>
              <div className="field"><label>Equity years</label><input type="number" value={form.equity_years} onChange={(e) => setForm({ ...form, equity_years: e.target.value })} /></div>
              <div className="field"><label>Work mode</label><select value={form.remote_mode} onChange={(e) => setForm({ ...form, remote_mode: e.target.value })}><option value="hybrid">hybrid</option><option value="remote">remote</option><option value="onsite">onsite</option><option value="unknown">unknown</option></select></div>
              <div className="field"><label>Commute (min)</label><input type="number" value={form.commute_minutes} onChange={(e) => setForm({ ...form, commute_minutes: e.target.value })} /></div>
              <div className="field"><label>Growth (1-5)</label><input type="number" min={1} max={5} value={form.growth_score} onChange={(e) => setForm({ ...form, growth_score: e.target.value })} /></div>
              <div className="field"><label>Risk (1-5)</label><input type="number" min={1} max={5} value={form.risk_score} onChange={(e) => setForm({ ...form, risk_score: e.target.value })} /></div>
              <div className="field"><label>Decide by</label><input type="date" value={form.decision_by} onChange={(e) => setForm({ ...form, decision_by: e.target.value })} /></div>
              <div className="field"><label>FX to base</label><input type="number" step="0.01" min="0" value={form.fx_rate} onChange={(e) => setForm({ ...form, fx_rate: e.target.value })} /><div className="small muted">1 = same currency. 1 USD in ILS would be about 3.7.</div></div>
            </div>
            <div className="actions" style={{ marginTop: 10 }}><Button variant="primary" onClick={() => add.mutate()} disabled={!form.company || add.isPending}>{add.isPending ? "Saving…" : "Add offer"}</Button></div>
            <InlineError error={add.error || offers.error || compare.error || accept.error || practice.error || decline.error} />
          </section>

          <section>
            <SectionHead eyebrow="Comparison" title={`${items.length} offers`} />
            {items.length === 0 ? <p className="muted">Add your first offer to compare the package.</p> : (
              <div className="stack">
                {items.map((offer: Offer) => (
                  <div className="card" key={offer.id}>
                    <div className="between">
                      <div>
                        <div className="row wrap"><Pill tone={offer.rank === 1 ? "good" : ""}>#{offer.rank || "-"}</Pill><strong>{offer.company}</strong><span className="small muted">{offer.title}</span></div>
                        <div className="small muted">{offer.location} · {offer.currency} {Number(offer.base_salary).toLocaleString()} / {offer.status}{offer.decision_by ? ` · decide by ${offer.decision_by}` : ""}</div>
                      </div>
                      <div className="right"><strong>{offer.score ?? 0}/100</strong><div className="small muted">annual {Number(offer.annual_value_base ?? offer.annual_value ?? 0).toLocaleString()} base{offer.fx_rate && offer.fx_rate !== 1 ? ` · rate ${offer.fx_rate}` : ""}</div></div>
                    </div>
                    <div className="row wrap small" style={{ marginTop: 8 }}>
                      {(offer.pros || []).map((pro) => <Pill tone="good" key={pro}>{pro}</Pill>)}
                      {(offer.cons || []).map((con) => <Pill tone="bad" key={con}>{con}</Pill>)}
                    </div>
                    <div className="actions" style={{ marginTop: 10 }}>
                      <Button variant="ghost" onClick={() => negotiate.mutate(offer.id)}>Negotiation draft</Button>
                      <Button variant="ghost" onClick={() => practice.mutate(offer.id)} disabled={practice.isPending}>
                        {practice.isPending ? "Starting…" : "Practice negotiation"}
                      </Button>
                      {offer.onboarding_mission_id ? (
                        <a className="btn btn-quiet" href={`#/missions/${offer.onboarding_mission_id}`}>Open 30/60/90 plan</a>
                      ) : (
                        <Button variant="quiet" onClick={() => accept.mutate(offer.id)} disabled={accept.isPending}>
                          {accept.isPending ? "Planning…" : "Accept & plan 90 days"}
                        </Button>
                      )}
                      <Button variant="quiet" onClick={() => decline.mutate(offer.id)} disabled={decline.isPending}>Decline</Button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>
        </div>

        <aside className="stack">
          <section className="card soft">
            <div className="eyebrow">How ranking works</div>
            <p className="small" style={{ margin: 0 }}>40% annual compensation, 20% growth, 15% commute, 15% risk, 10% remote flexibility. Change the scores if your priorities differ.</p>
          </section>
          {negotiation && (
            <section className="card">
              <SectionHead eyebrow="Negotiation" title={negotiation.target_base || "Draft"} />
              <div className="between"><strong className="small">{negotiation.subject}</strong><button className="pill plain" onClick={() => navigator.clipboard?.writeText(`${negotiation.subject}\n\n${negotiation.body}`)}>copy</button></div>
              <pre style={{ whiteSpace: "pre-wrap", marginTop: 8 }}>{negotiation.body}</pre>
              <div className="small muted">Levers: {negotiation.levers}</div>
            </section>
          )}
        </aside>
      </div>
    </>
  );
}
