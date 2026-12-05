import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { errorMessage } from "../api";
import { Button, Icon, InlineError, Pill, SectionHead } from "../components";
import { href, navigate } from "../router";
import type { OnboardingStatus } from "../types";

type ImportResult = {
  proposals: any[];
  identity?: Record<string, string>;
  suggestions?: { target_roles?: string[]; locations?: string[]; seniority?: string[] };
  source?: string;
};

export function OnboardingView({ status }: { status: OnboardingStatus }) {
  const queryClient = useQueryClient();
  const [step, setStep] = useState(1);
  const [file, setFile] = useState<File | null>(null);
  const [text, setText] = useState("");
  const [dragging, setDragging] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [imported, setImported] = useState<ImportResult | null>(null);
  const [selected, setSelected] = useState<boolean[]>([]);
  const [edit, setEdit] = useState(false);
  const [editGoal, setEditGoal] = useState(false);
  const [identity, setIdentity] = useState<Record<string, string>>({});
  const [role, setRole] = useState("");
  const [location, setLocation] = useState("");
  const [seniority, setSeniority] = useState("");
  const [remoteModes, setRemoteModes] = useState<string[]>(["hybrid", "remote"]);
  const [minSalary, setMinSalary] = useState("");
  const [currency, setCurrency] = useState("ILS");
  const [workAuth, setWorkAuth] = useState("");
  const [relocation, setRelocation] = useState("none");

  const pickFile = (next: File | null) => {
    setFile(next);
    if (next) setText("");
  };

  const upload = async () => {
    if (!file && text.trim().length < 20) {
      setError(new Error("Choose a file or paste your profile text."));
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const form = new FormData();
      if (file) form.append("file", file);
      else form.append("text", text);
      const response = await fetch("/api/onboarding/import", {
        method: "POST",
        body: form,
        headers: { "X-Scout-Client": "web" },
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data?.error?.message || "Import failed");
      const result = data as ImportResult;
      setImported(result);
      setSelected((result.proposals || []).map(() => true));
      setIdentity(result.identity || {});
      setRole(result.suggestions?.target_roles?.[0] || result.identity?.headline || "");
      setLocation(result.suggestions?.locations?.[0] || result.identity?.location || "");
      setSeniority(result.suggestions?.seniority?.[0] || "");
      setStep(2);
    } catch (cause) {
      setError(cause);
    } finally {
      setBusy(false);
    }
  };

  const complete = async (createMission = true) => {
    setBusy(true);
    setError(null);
    try {
      const proposals = (imported?.proposals || []).filter((_, index) => selected[index]);
      const payload = {
        identity,
        preferences: {
          target_roles: role ? [{ title: role }] : [],
          locations: location ? [location] : [],
          seniority: seniority ? [seniority] : [],
          remote_modes: remoteModes,
          min_salary: minSalary ? Number(minSalary) : null,
          salary_currency: currency,
        },
        constraints: {
          work_authorization: workAuth.split(",").map((item) => item.trim().toUpperCase()).filter(Boolean),
          relocation,
        },
        proposals,
        create_mission: createMission,
        start: createMission,
        title: role ? `Find a ${role} role` : "Run my first career scan",
        goal: role && location
          ? `Find ${role} roles in ${location}, evaluate the strongest matches, and prepare the first application.`
          : role
            ? `Find ${role} roles, evaluate the strongest matches, and prepare the first application.`
            : "Find roles that fit my experience and preferences, evaluate the strongest matches, and prepare the first application.",
      };
      const response = await fetch("/api/onboarding/complete", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Scout-Client": "web" },
        body: JSON.stringify(payload),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data?.error?.message || "Could not finish onboarding");
      await queryClient.invalidateQueries();
      if (data.mission?.id) navigate(`/missions/${data.mission.id}`);
      else navigate("/");
    } catch (cause) {
      setError(cause);
    } finally {
      setBusy(false);
    }
  };

  const skip = async () => {
    setBusy(true);
    setError(null);
    try {
      const response = await fetch("/api/onboarding/skip", {
        method: "POST",
        headers: { "X-Scout-Client": "web" },
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data?.error?.message || "Could not skip onboarding");
      await queryClient.invalidateQueries();
      if (data.mission?.id) navigate(`/missions/${data.mission.id}`);
      else navigate("/");
    } catch (cause) {
      setError(cause);
    } finally {
      setBusy(false);
    }
  };

  const toggle = (index: number) => {
    setSelected((current) => current.map((value, at) => (at === index ? !value : value)));
  };

  const selectedCount = selected.filter(Boolean).length;

  return (
    <div className="onboarding-page">
      <div className="onboarding-top">
        <a className="brand" href={href("/")} aria-label="Scout home">
          <span className="brand-mark"><Icon name="compass" size={22} /></span>
          <span className="brand-copy"><strong>Scout</strong><span>private career operator</span></span>
        </a>
        <a className="small" href={href("/settings")}>Settings</a>
      </div>

      <div className="onboarding-card">
        <div className="onboarding-steps">
          <span className={step === 1 ? "on" : ""}>1 · Your profile</span>
          <span className={step === 2 ? "on" : ""}>2 · Confirm</span>
          <span className={step === 3 ? "on" : ""}>3 · First move</span>
        </div>

        {!status.has_model_key && (
          <div className="card soft" style={{ marginBottom: 14 }}>
            <div className="row wrap small">
              <Icon name="alert" size={15} />
              <span>AI is not connected yet. You can import your profile now, but Scout needs a key to run the agent.</span>
              <a href={href("/settings")}>Open Settings</a>
            </div>
          </div>
        )}

        {step === 1 && (
          <>
            <div className="eyebrow">Start here</div>
            <h1>Let me read your profile.</h1>
            <p className="muted">
              Upload your LinkedIn data export, a PDF/DOCX CV, or paste the text. I will build your profile and suggest
              the first plan. Nothing is filled in by hand.
            </p>

            <div
              className={`dropzone ${dragging ? "over" : ""}`}
              onDragOver={(event) => { event.preventDefault(); setDragging(true); }}
              onDragLeave={() => setDragging(false)}
              onDrop={(event) => {
                event.preventDefault();
                setDragging(false);
                const next = event.dataTransfer.files?.[0] || null;
                if (next) pickFile(next);
              }}
              onClick={() => document.getElementById("onboarding-file")?.click()}
            >
              <Icon name="upload" size={26} />
              <strong>{file ? file.name : "Drop your LinkedIn export, CV or PDF here"}</strong>
              <span className="small muted">or click to choose a file</span>
              <input
                id="onboarding-file"
                type="file"
                accept=".zip,.pdf,.docx,.txt,.md"
                style={{ display: "none" }}
                onChange={(event) => pickFile(event.target.files?.[0] || null)}
              />
            </div>

            <details className="small muted" style={{ marginTop: 12 }}>
              <summary>I do not have a file — paste text instead</summary>
              <div className="field" style={{ marginTop: 8 }}>
                <textarea
                  value={text}
                  onChange={(event) => { setText(event.target.value); setFile(null); }}
                  placeholder="Paste your LinkedIn profile or CV text here."
                  rows={6}
                />
              </div>
            </details>

            <InlineError error={error} />
            <div className="actions" style={{ marginTop: 16 }}>
              <Button variant="primary" onClick={upload} disabled={busy || (!file && text.trim().length < 20)}>
                {busy ? "Reading…" : "Read my profile"}
              </Button>
              <Button variant="quiet" onClick={skip} disabled={busy}>Skip for now</Button>
            </div>
            <p className="small faint" style={{ marginTop: 10 }}>
              Scout never logs into LinkedIn. It reads only the file you choose.
            </p>
          </>
        )}

        {step === 2 && imported && (
          <>
            <div className="eyebrow">What I understood</div>
            <h1>Does this look right?</h1>
            <p className="muted">
              I found {imported.proposals.length} pieces of evidence. Keep the ones that are true; uncheck anything that
              is not yours. You can edit the summary before we start.
            </p>

            <div className="onboarding-summary">
              <div><span className="muted small">Name</span><strong>{identity.full_name || "Not found"}</strong></div>
              <div><span className="muted small">Headline</span><strong>{identity.headline || "Not found"}</strong></div>
              <div><span className="muted small">Location</span><strong>{identity.location || "Not found"}</strong></div>
              <div><span className="muted small">Target role</span><strong>{role || "Not set"}</strong></div>
            </div>

            <div className="actions" style={{ marginTop: 10 }}>
              <Button variant="ghost" onClick={() => setEdit(!edit)}>{edit ? "Hide details" : "Edit details"}</Button>
            </div>

            {edit && (
              <div className="grid-form" style={{ marginTop: 10 }}>
                <div className="field"><label>Name</label><input value={identity.full_name || ""} onChange={(e) => setIdentity({ ...identity, full_name: e.target.value })} /></div>
                <div className="field"><label>Headline</label><input value={identity.headline || ""} onChange={(e) => setIdentity({ ...identity, headline: e.target.value })} /></div>
                <div className="field"><label>Location</label><input value={identity.location || ""} onChange={(e) => setIdentity({ ...identity, location: e.target.value })} /></div>
                <div className="field"><label>Target role</label><input value={role} onChange={(e) => setRole(e.target.value)} /></div>
                <div className="field"><label>Country code</label><input value={identity.country || ""} onChange={(e) => setIdentity({ ...identity, country: e.target.value })} placeholder="IL" /></div>
                <div className="field"><label>LinkedIn URL</label><input value={identity.linkedin_url || ""} onChange={(e) => setIdentity({ ...identity, linkedin_url: e.target.value })} /></div>
              </div>
            )}

            <div style={{ marginTop: 16 }}>
              <SectionHead eyebrow="Evidence" title={`${selectedCount} of ${imported.proposals.length} kept`} />
              <div className="onboarding-facts">
                {imported.proposals.slice(0, 10).map((proposal, index) => (
                  <label className="onboarding-fact" key={`${proposal.kind}-${index}`}>
                    <input type="checkbox" checked={selected[index] ?? true} onChange={() => toggle(index)} />
                    <span className="grow">
                      <span className="row wrap"><Pill>{proposal.kind}</Pill><strong>{proposal.title}</strong></span>
                      {(proposal.detail || proposal.source_quote) && <span className="small muted">{proposal.detail || proposal.source_quote}</span>}
                    </span>
                  </label>
                ))}
                {imported.proposals.length > 10 && <p className="small muted">…and {imported.proposals.length - 10} more. All are included unless you uncheck them.</p>}
              </div>
            </div>

            <InlineError error={error} />
            <div className="actions" style={{ marginTop: 16 }}>
              <Button variant="primary" onClick={() => setStep(3)} disabled={busy}>Looks right — continue</Button>
              <Button variant="quiet" onClick={() => setStep(1)} disabled={busy}>Choose another file</Button>
            </div>
          </>
        )}

        {step === 3 && (
          <>
            <div className="eyebrow">Your first move</div>
            <h1>I know enough to start.</h1>
            <p className="muted">
              I will create one mission, scan for matching roles, explain the strongest ones, and prepare a tailored CV.
              You only approve what leaves your machine.
            </p>

            <div className="onboarding-summary">
              <div><span className="muted small">Role</span><strong>{role || "Let Scout infer"}</strong></div>
              <div><span className="muted small">Location</span><strong>{location || "Let Scout infer"}</strong></div>
              <div><span className="muted small">Seniority</span><strong>{seniority || "Let Scout infer"}</strong></div>
              <div><span className="muted small">Work setup</span><strong>{remoteModes.join(" · ") || "Let Scout infer"}</strong></div>
              <div><span className="muted small">Minimum salary</span><strong>{minSalary ? `${minSalary} ${currency}` : "Let Scout infer"}</strong></div>
              <div><span className="muted small">Authorization</span><strong>{workAuth || "Not set"}</strong></div>
            </div>
            <div className="actions" style={{ marginTop: 8 }}>
              <Button variant="ghost" onClick={() => setEditGoal(!editGoal)}>{editGoal ? "Hide details" : "Change something"}</Button>
            </div>

            {editGoal && (
              <>
                <div className="grid-form" style={{ marginTop: 10 }}>
                  <div className="field"><label>Role</label><input value={role} onChange={(e) => setRole(e.target.value)} placeholder="Senior Backend Engineer" /></div>
                  <div className="field"><label>Location</label><input value={location} onChange={(e) => setLocation(e.target.value)} placeholder="Tel Aviv" /></div>
                  <div className="field"><label>Seniority</label><input value={seniority} onChange={(e) => setSeniority(e.target.value)} placeholder="senior" /></div>
                  <div className="field"><label>Minimum monthly salary</label><input value={minSalary} onChange={(e) => setMinSalary(e.target.value)} type="number" placeholder="Optional" /></div>
                  <div className="field"><label>Currency</label><input value={currency} onChange={(e) => setCurrency(e.target.value.toUpperCase())} /></div>
                  <div className="field"><label>Work authorization</label><input value={workAuth} onChange={(e) => setWorkAuth(e.target.value)} placeholder="IL" /></div>
                </div>
                <div className="row wrap" style={{ marginTop: 10 }}>
                  {["onsite", "hybrid", "remote"].map((mode) => (
                    <button
                      key={mode}
                      type="button"
                      className={`pill ${remoteModes.includes(mode) ? "good" : ""}`}
                      onClick={() => setRemoteModes(remoteModes.includes(mode) ? remoteModes.filter((item) => item !== mode) : [...remoteModes, mode])}
                    >
                      {mode}
                    </button>
                  ))}
                  <select value={relocation} onChange={(e) => setRelocation(e.target.value)}>
                    <option value="none">No relocation</option>
                    <option value="within_country">Within country</option>
                    <option value="international">International</option>
                  </select>
                </div>
              </>
            )}

            <div className="card soft" style={{ marginTop: 14 }}>
              <div className="eyebrow">Mission</div>
              <strong>{role ? `Find a ${role} role` : "Run my first career scan"}</strong>
              <p className="small muted" style={{ marginBottom: 0 }}>
                {role && location
                  ? `Find ${role} roles in ${location}, evaluate the strongest matches, and prepare the first application.`
                  : "Find roles that fit my experience and preferences, evaluate the strongest matches, and prepare the first application."}
              </p>
            </div>

            <InlineError error={error} />
            <div className="actions" style={{ marginTop: 16 }}>
              <Button variant="primary" onClick={() => complete(true)} disabled={busy}>{busy ? "Creating…" : "Start my search"}</Button>
              <Button variant="quiet" onClick={() => complete(false)} disabled={busy}>Just save my profile</Button>
            </div>
            <p className="small faint" style={{ marginTop: 10 }}>
              You can change any of this later. Nothing is sent or submitted without your approval.
            </p>
          </>
        )}
      </div>
    </div>
  );
}
