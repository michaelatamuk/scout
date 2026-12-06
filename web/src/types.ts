export type Mission = {
  id: string;
  type: string;
  title: string;
  goal: string;
  success_criteria?: string;
  status: string;
  priority: number;
  steps?: MissionStep[];
  step_counts?: Record<string, number>;
  next_action?: MissionStep | null;
  runs?: AgentRun[];
  outcome?: { run_id: string; content: string; finished_at?: string; jobs?: any[] } | null;
  links?: any[];
  artifacts?: any[];
  events?: any[];
  approvals?: any[];
  pending_approvals?: number;
  created_at?: string;
  updated_at?: string;
};

export type MissionStep = {
  id: string;
  mission_id: string;
  seq: number;
  title: string;
  owner: string;
  status: string;
  due_at?: string | null;
  agent_run_id?: string | null;
  input?: any;
  output?: any;
};

export type AgentRun = {
  id: string;
  kind: string;
  goal: string;
  status: string;
  mission_id?: string;
  model_provider?: string;
  model_name?: string;
  started_at?: string;
  finished_at?: string;
  summary?: string;
  error?: string;
  token_input?: number;
  token_output?: number;
  cost_usd?: number;
};

export type AgentDetail = {
  run: AgentRun;
  messages: any[];
  tool_calls: any[];
  interrupts: any[];
  artifacts: any[];
};

export type Match = {
  score: number;
  potential: number;
  verdict: string;
  must_have_pass: boolean;
  summary: string;
  components: { key: string; label: string; weight: number; awarded: number; max: number; detail: string }[];
  evidence?: any[];
};

export type Job = {
  id: string;
  title: string;
  company: string;
  location: string;
  city?: string;
  country?: string;
  remote_mode?: string;
  seniority?: string;
  employment_type?: string;
  salary?: { min?: number; max?: number; currency?: string; period?: string };
  url?: string;
  apply_url?: string;
  description_md?: string;
  description_text?: string;
  visa_sponsorship?: string;
  status?: string;
  posted_at?: string;
  inbox_state?: string;
  source?: { id?: string; name?: string; mode?: string };
  match?: Match | null;
  evidence?: any[];
  application?: any;
};

export type Approval = {
  id: string;
  kind: string;
  status: string;
  title: string;
  summary?: string;
  preview_md?: string;
  risk_notes?: string[];
  payload_hash?: string;
  expires_at?: string;
  agent_run_id?: string;
  links?: any;
};

export type Application = {
  id: string;
  job_id: string;
  state: string;
  job?: Job;
  job_title?: string;
  job_company?: string;
  next_action?: string;
  next_action_at?: string;
  deadline_at?: string;
  applied_at?: string;
  created_at?: string;
  updated_at?: string;
  channel?: string;
  confirmation_ref?: string;
  job_location?: string;
  documents?: any[];
  events?: any[];
  followups?: any[];
  interviews?: any[];
  contacts?: any[];
  notes?: string;
};

export type Interview = {
  id: string;
  job_id?: string;
  stage: string;
  scheduled_at?: string;
  status: string;
  format?: string;
  location?: string;
  job?: Job;
  job_title?: string;
  job_company?: string;
  questions?: any[];
  stories?: any[];
  study?: any[];
  debriefs?: any[];
  research?: any;
  notes?: string;
};

export type Document = {
  id: string;
  kind: string;
  title: string;
  status: string;
  version: number;
  content_md?: string;
  content_html?: string;
  claims?: any[];
  diff?: any;
  exports?: any[];
  versions?: any[];
  warnings?: string[];
  model_provider?: string;
  model_name?: string;
  content_sha256?: string;
  created_at?: string;
};

export type Source = {
  id: string;
  slug: string;
  name: string;
  adapter: string;
  pack: string;
  mode: string;
  compliance: string;
  enabled: boolean;
  health: string;
  last_run_at?: string;
  last_success_at?: string;
  notes?: string;
  search_url_template?: string;
  fetchable?: boolean;
  auto_fetch?: boolean;
  manual_fetch_allowed?: boolean;
  country_codes?: string[];
};

export type Today = {
  date: string;
  brief: any;
  missions: Mission[];
  approvals: Approval[];
  followups: any[];
  interviews: Interview[];
  study_next?: any[];
  offers?: any[];
  weekly?: any;
  sources: any[];
  coverage: { items: any[]; agentic: number; total: number; percent: number };
  worker?: any;
};

export type OnboardingStatus = {
  needed: boolean;
  completed_at: string;
  next: "import" | "target" | "mission" | "done";
  profile: any;
  preferences: any;
  constraints: any;
  completeness: { score: number; missing: string[]; facts: number };
  facts: number;
  missions: number;
  has_model_key: boolean;
};

export type Profile = {
  profile: any;
  preferences: any;
  constraints: any;
  completeness?: { score: number; missing: string[]; facts: number };
  cv_bases?: any[];
  skill_suggestions?: string[];
};
