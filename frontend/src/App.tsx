import { CSSProperties, FormEvent, ReactNode, Suspense, lazy, useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { Activity, AlertTriangle, ArrowDownRight, ArrowUpRight, Bot, Boxes, Check, Cloud, Cpu, Gauge, LogOut, MemoryStick, MessageCircle, Network, Send, Server, Shield, Sparkles, Copy, RefreshCw, HardDrive, Plus } from "lucide-react";
import { gsap } from "gsap";
import { usePrefersReducedMotion } from "./motion";
import { getAlerts, getAnomalies, getDashboard, getOptimization, getPredictions, liveSocketUrl, runOptimization, runPrediction, streamChat, getChatHistory, signIn, createResource } from "./api";
import type { Dashboard } from "./api";
const CloudScene = lazy(() => import("./CloudScene"));
const ResourceChart = lazy(() => import("./Charts").then(module => ({default: module.ResourceChart})));
const NetworkChart = lazy(() => import("./Charts").then(module => ({default: module.NetworkChart})));
const ForecastChart = lazy(() => import("./Charts").then(module => ({default: module.ForecastChart})));

function CloudVisual() {
  const reduced = usePrefersReducedMotion();
  const supported = typeof window !== "undefined" && "WebGLRenderingContext" in window;
  if (reduced || !supported) return <div className="cloud-fallback" aria-hidden="true"><span /><span /><span /></div>;
  return <Suspense fallback={<div className="cloud-fallback" aria-hidden="true"><span /><span /><span /></div>}><CloudScene /></Suspense>;
}

function ChartBoundary({children}: {children: ReactNode}) {
  return <Suspense fallback={<div className="panel chart-loading">Loading visualization…</div>}>{children}</Suspense>;
}

type Page = "overview" | "monitoring" | "predictions" | "optimization" | "alerts" | "assistant";
type Notice = {type: "error" | "success"; text: string};

const nav: {id: Page; label: string; icon: typeof Gauge}[] = [
  {id: "overview", label: "Overview", icon: Gauge},
  {id: "monitoring", label: "Monitoring", icon: Activity},
  {id: "predictions", label: "AI predictions", icon: Sparkles},
  {id: "optimization", label: "Optimization", icon: Boxes},
  {id: "alerts", label: "Alerts & events", icon: AlertTriangle},
  {id: "assistant", label: "CLOUDMATE AI", icon: Bot}
];

function format(value: number | undefined, suffix = "%") {
  return typeof value === "number" && Number.isFinite(value) ? `${value.toFixed(1)}${suffix}` : "—";
}

function AuthScreen({onAuth}: {onAuth: (token: string, email: string) => void}) {
  const [register, setRegister] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function submit(e: FormEvent) {
    e.preventDefault(); setBusy(true); setError("");
    try { const result = await signIn(email, password, register); onAuth(result.access_token, result.user.email); }
    catch (err) { setError(err instanceof Error ? err.message : "Unable to authenticate"); }
    finally { setBusy(false); }
  }
  return <main className="auth-screen">
    <div className="auth-art"><CloudVisual /><div className="auth-brand"><div className="brand-mark"><Cloud size={22} /></div><span>CloudMate <b>AI</b></span></div><div className="auth-copy"><span className="eyebrow">INTELLIGENCE FOR CLOUD OPERATIONS</span><h1>See the signal.<br /><em>Shape the cloud.</em></h1><p>Monitor your infrastructure, understand its patterns, and explore safer allocation decisions.</p></div><div className="auth-foot">Simulation mode · No infrastructure changes are applied</div></div>
    <form className="auth-form panel" onSubmit={submit}>
      <div className="brand-mark small"><Cloud size={19} /></div><span className="eyebrow">CLOUD OPERATIONS PLATFORM</span><h2>{register ? "Create your workspace" : "Welcome back"}</h2><p className="muted">Sign in to view your resource telemetry and AI insights.</p>
      <label>Email address<input type="email" required autoComplete="email" value={email} onChange={e => setEmail(e.target.value)} placeholder="you@example.com" /></label>
      <label>Password<input type="password" required minLength={register ? 10 : 1} autoComplete={register ? "new-password" : "current-password"} value={password} onChange={e => setPassword(e.target.value)} placeholder={register ? "At least 10 characters" : "Your password"} /></label>
      {error && <div className="notice error">{error}</div>}
      <button className="primary-btn full" disabled={busy}>{busy ? "Connecting…" : register ? "Create account" : "Sign in"} <ArrowUpRight size={16} /></button>
      <button type="button" className="text-btn" onClick={() => {setRegister(!register); setError("");}}>{register ? "Already have an account? Sign in" : "New to CloudMate? Create an account"}</button>
      <small>Accounts are stored in the connected database. Use a unique password.</small>
    </form>
  </main>;
}

function StatCard({title, value, unit, icon: Icon, tone, note}: {title: string; value: string; unit?: string; icon: typeof Cpu; tone: string; note: string}) {
  const cardRef = useRef<HTMLElement | null>(null);
  const reducedMotion = usePrefersReducedMotion();

  useLayoutEffect(() => {
    const card = cardRef.current;
    if (!card || reducedMotion) return;
    const context = gsap.context(() => {
      gsap.fromTo(card, {autoAlpha: 0, y: 14}, {autoAlpha: 1, y: 0, duration: 0.42, ease: "power2.out"});
    }, card);
    return () => context.revert();
  }, [reducedMotion]);

  return <section ref={cardRef} className="panel stat-card">
    <div className="stat-top"><span>{title}</span><span className={`stat-icon ${tone}`}><Icon size={17} /></span></div>
    <div className="stat-value">{value}<small>{unit}</small></div><div className="stat-note"><span className="trend-mark"><ArrowUpRight size={13} /></span>{note}</div>
  </section>;
}

function Assistant({token}: {token: string}) {
  const [messages, setMessages] = useState<{role: "assistant" | "user"; text: string}[]>([
    {role: "assistant", text: "Hi, I’m CLOUDMATE AI. I can explain the metrics and recommendations stored for your account. What would you like to understand?"}
  ]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  useEffect(() => {
    let active = true;
    getChatHistory(token).then(result => {
      if (active && result.items.length) setMessages(result.items.map(item => ({role: item.role, text: item.content})));
    }).catch(() => { if (active) setNotice("Conversation history could not be loaded."); });
    return () => { active = false; };
  }, [token]);
  const send = async (text: string) => {
    if (!text.trim() || busy) return;
    setInput(""); setBusy(true); setNotice("");
    setMessages(m => [...m, {role: "user", text}, {role: "assistant", text: ""}]);
    try {
      await streamChat(token, text, chunk => setMessages(m => {
        const next = [...m];
        const last = next[next.length - 1];
        if (last?.role === "assistant") next[next.length - 1] = {...last, text: last.text + chunk};
        return next;
      }));
    } catch (e) {
      const message = e instanceof Error ? e.message : "The assistant could not respond.";
      setNotice(message);
      setMessages(m => {
        const next = [...m];
        const last = next[next.length - 1];
        if (last?.role === "assistant" && !last.text) next[next.length - 1] = {...last, text: "I couldn't complete that response. Please retry."};
        return next;
      });
    } finally { setBusy(false); }
  };
  return <section className="assistant-layout">
    <div className="assistant-intro panel"><div className="assistant-avatar"><CloudVisual /><div className="avatar-badge"><Sparkles size={15} /></div></div><span className="eyebrow">YOUR CLOUD OPERATIONS COMPANION</span><h2>Ask with context.</h2><p className="muted">CLOUDMATE AI reads your persisted metrics and risk summaries. It can recommend and simulate actions, but it cannot change infrastructure.</p><div className="context-chip"><span className="live-dot" /> Account context connected</div></div>
    <div className="chat panel">
      <div className="chat-head"><div><div className="chat-name"><span className="bot-dot"><Bot size={15} /></span> CLOUDMATE AI</div><small>Grounded in your account data</small></div><span className="online-pill">ONLINE</span></div>
      <div className="chat-messages">{messages.map((m, i) => <div key={i} className={`message-row ${m.role}`}><div className="message-avatar">{m.role === "assistant" ? <Cloud size={14} /> : "YOU"}</div><div className="message-bubble">{m.text || (busy && i === messages.length - 1 ? <span className="stream-cursor">▍</span> : "")}{m.role === "assistant" && m.text && <button className="copy-btn" title="Copy response" onClick={() => navigator.clipboard?.writeText(m.text)}><Copy size={13} /></button>}</div></div>)}{busy && <div className="typing"><i /><i /><i /><span>CloudMate is checking your data</span></div>}{notice && <div className="notice error">{notice}</div>}</div>
      <div className="suggestions">{["What is my CPU usage?", "Which resource has the highest risk?", "Should I scale anything?"].map(q => <button key={q} onClick={() => void send(q)}>{q}</button>)}</div>
      <form className="chat-input" onSubmit={e => {e.preventDefault(); void send(input);}}><input aria-label="Ask CLOUDMATE AI" value={input} onChange={e => setInput(e.target.value)} placeholder="Ask about your infrastructure…" /><button className="send-btn" disabled={busy || !input.trim()} aria-label="Send"><Send size={17} /></button></form>
    </div>
  </section>;
}
export default function App() {
  const [token, setToken] = useState(() => localStorage.getItem("cloudmate-token") || "");
  const [email, setEmail] = useState(() => localStorage.getItem("cloudmate-email") || "");
  const [page, setPage] = useState<Page>("overview");
  const [dashboard, setDashboard] = useState<Dashboard | null>(null);
  const [predictions, setPredictions] = useState<any>(null);
  const [allocation, setAllocation] = useState<any>(null);
  const [alerts, setAlerts] = useState<any[]>([]);
  const [anomalyCount, setAnomalyCount] = useState(0);
  const [loading, setLoading] = useState(true);
  const [notice, setNotice] = useState<Notice | null>(null);

  const load = useCallback(async (showSpinner = false) => {
    if (!token) return;
    if (showSpinner) setLoading(true);
    try {
      const [d, p, o, a, n] = await Promise.all([
        getDashboard(token), getPredictions(token), getOptimization(token), getAlerts(token), getAnomalies(token)
      ]);
      setDashboard(d); setPredictions(p); setAllocation(o); setAlerts(a.items); setAnomalyCount(n.items.length); setNotice(null);
    } catch (e) {
      const message = e instanceof Error ? e.message : "Unable to load dashboard";
      if (message.includes("token") || message.includes("401")) logout();
      else setNotice({type: "error", text: message});
    } finally { setLoading(false); }
  }, [token]);

  useEffect(() => { if (token) void load(true); }, [token, load]);
  useEffect(() => {
    if (!token) return;
    const socket = new WebSocket(liveSocketUrl(token));
    socket.onmessage = event => {
      try { setDashboard(JSON.parse(event.data) as Dashboard); } catch { /* ignore malformed snapshots */ }
    };
    return () => socket.close();
  }, [token]);

  useEffect(() => {
    const handler = (event: Event) => {
      const target = (event as CustomEvent<Page>).detail;
      if (nav.some(item => item.id === target)) setPage(target);
    };
    window.addEventListener("navigate-page", handler);
    return () => window.removeEventListener("navigate-page", handler);
  }, []);

  useEffect(() => {
    if (!token) return;
    const timer = window.setInterval(() => void load(false), 60000);
    return () => window.clearInterval(timer);
  }, [token, load]);

  function onAuth(value: string, userEmail: string) {
    localStorage.setItem("cloudmate-token", value); localStorage.setItem("cloudmate-email", userEmail);
    setEmail(userEmail); setToken(value);
  }
  function logout() {
    localStorage.removeItem("cloudmate-token"); localStorage.removeItem("cloudmate-email");
    setToken(""); setEmail(""); setDashboard(null);
  }

  async function saveForecastRun() {
    try {
      const result = await runPrediction(token);
      setPredictions(result);
      setNotice({type: "success", text: "Forecast run saved to prediction history."});
    } catch (e) { setNotice({type: "error", text: e instanceof Error ? e.message : "Could not save forecast run"}); }
  }

  async function saveOptimizationRun() {
    try {
      const result = await runOptimization(token);
      setAllocation(result);
      setNotice({type: "success", text: "Optimization simulation saved. No infrastructure was changed."});
    } catch (e) { setNotice({type: "error", text: e instanceof Error ? e.message : "Could not run allocation simulation"}); }
  }

  const current = dashboard?.metrics || {};
  const selected = nav.find(x => x.id === page)!;
  const cpu = current.cpu_percent || 0;
  const memory = current.memory_percent || 0;
  const disk = current.disk_percent || 0;
  const network = current.network_mbps || 0;
  const health = Math.max(0, Math.round(100 - Math.max(cpu, memory, disk) * 0.62));
  const highRisk = (predictions?.failure_risks || []).filter((x: any) => x.risk_band === "high").length;
  const dateText = useMemo(() => new Intl.DateTimeFormat(undefined, {weekday: "long", month: "long", day: "numeric"}).format(new Date()), []);

  if (!token) return <AuthScreen onAuth={onAuth} />;

  return <div className="app-shell">
    <aside className="sidebar">
      <div className="brand"><div className="brand-mark"><Cloud size={20} /></div><span>CloudMate <b>AI</b></span></div>
      <div className="workspace-label">WORKSPACE <span className="workspace-status" /></div>
      <nav>{nav.map(item => {const Icon = item.icon; return <button key={item.id} className={page === item.id ? "nav-item active" : "nav-item"} onClick={() => setPage(item.id)}><Icon size={17} /><span>{item.label}</span>{item.id === "alerts" && alerts.length > 0 && <i className="nav-count">{alerts.length}</i>}</button>;})}</nav>
      <div className="sidebar-bottom"><div className="connection-card"><span className="live-dot" /><div><b>Simulation online</b><small>Metrics are labelled</small></div></div><button className="user-row" onClick={logout}><span className="user-avatar">{email.slice(0, 1).toUpperCase()}</span><span className="user-info"><b>{email}</b><small>Signed in</small></span><LogOut size={15} /></button></div>
    </aside>
    <main className="main-area">
      <header className="topbar"><div className="mobile-brand"><div className="brand-mark"><Cloud size={18} /></div>CloudMate <b>AI</b></div><div className="breadcrumbs"><span>Cloud operations</span><span>/</span><b>{selected.label}</b></div><div className="topbar-right"><span className="date-label">{dateText}</span><span className="mode-pill"><i />{dashboard?.mode || "simulation"} mode</span><button className="icon-btn" aria-label="Refresh data" onClick={() => void load(true)}><RefreshCw size={16} /></button></div></header>
      <div className="content">
        {notice && <div className="notice error"><AlertTriangle size={15} />{notice.text}<button onClick={() => setNotice(null)}>Dismiss</button></div>}
        {loading && !dashboard ? <div className="loading-panel panel"><div className="loader" /><p>Connecting to your resource telemetry…</p></div> : <>
          {page === "overview" && <Overview dashboard={dashboard} alerts={alerts} cpu={cpu} memory={memory} disk={disk} network={network} health={health} highRisk={highRisk} anomalyCount={anomalyCount} />}
          {page === "monitoring" && <Monitoring dashboard={dashboard} cpu={cpu} memory={memory} disk={disk} network={network} token={token} onAdded={() => void load(true)} />}
          {page === "predictions" && <Predictions data={predictions} onRun={() => void saveForecastRun()} />}
          {page === "optimization" && <Optimization data={allocation} onSimulate={() => void saveOptimizationRun()} />}
          {page === "alerts" && <AlertsView items={alerts} anomalyCount={anomalyCount} />}
          {page === "assistant" && <Assistant token={token} />}
        </>}
        <footer className="page-footer"><span>CloudMate AI · Cloud resource intelligence</span><span>Simulation values are synthetic · Recommendations never apply changes</span></footer>
      </div>
    </main>
  </div>;
}

function PageHeading({eyebrow, title, subtitle}: {eyebrow: string; title: string; subtitle: string}) {
  return <div className="page-heading"><div><span className="eyebrow">{eyebrow}</span><h1>{title}</h1><p>{subtitle}</p></div><span className="updated-chip"><span className="live-dot" />Live updates</span></div>;
}

function Overview({dashboard, alerts, cpu, memory, disk, network, health, highRisk, anomalyCount}: any) {
  return <><PageHeading eyebrow="INFRASTRUCTURE AT A GLANCE" title="Good day. Here's your cloud." subtitle="A live view of resource health, demand, and emerging operational signals." />
    <section className="hero-panel panel"><div className="hero-copy"><span className="eyebrow">CLOUD ENVIRONMENT · {dashboard?.mode?.toUpperCase()}</span><h2>Infrastructure<br /><em>in motion.</em></h2><p>Your telemetry is connected. Explore current load and simulated allocation decisions.</p><button className="secondary-btn" onClick={() => window.dispatchEvent(new CustomEvent("navigate-page", {detail:"monitoring"}))}>Explore monitoring <ArrowUpRight size={15} /></button></div><CloudVisual /><div className="hero-orbit orbit-one" /><div className="hero-orbit orbit-two" /><div className="hero-tag"><span className="live-dot" />Live environment</div></section>
    <div className="stats-grid">
      <StatCard title="CPU utilization" value={format(cpu)} icon={Cpu} tone="cyan" note="Account-wide latest average" />
      <StatCard title="Memory utilization" value={format(memory)} icon={MemoryStick} tone="violet" note="Account-wide latest average" />
      <StatCard title="Network activity" value={format(network, " Mbps")} icon={Network} tone="blue" note="Latest measured throughput" />
      <StatCard title="Infrastructure health" value={`${health}`} unit="/100" icon={Shield} tone="green" note={highRisk ? `${highRisk} resource(s) at high heuristic risk` : "No high risk score detected"} />
    </div>
    <div className="dashboard-grid"><div className="wide"><ChartBoundary><ResourceChart data={dashboard?.timeline || []} /></ChartBoundary></div><div className="narrow"><ChartBoundary><NetworkChart data={dashboard?.timeline || []} /></ChartBoundary></div></div>
    <div className="section-title"><div><span className="eyebrow">RESOURCE FLEET</span><h2>Active resources <small>{dashboard?.total_resources || 0}</small></h2></div><span className="caption">{dashboard?.active_instances || 0} active instances</span></div>
    <ResourceTable resources={dashboard?.resources || []} />
    <div className="section-title"><div><span className="eyebrow">NEEDS ATTENTION</span><h2>Current alerts</h2></div><span className="caption">{anomalyCount} anomaly events</span></div>
    <AlertList items={alerts.slice(0, 4)} />
  </>;
}

function Monitoring({dashboard, cpu, memory, disk, network, token, onAdded}: any) {
  const [showForm, setShowForm] = useState(false);
  const [name, setName] = useState("");
  const [region, setRegion] = useState("local");
  const [projectId, setProjectId] = useState("");
  const [instanceId, setInstanceId] = useState("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);
  async function submit(e: FormEvent) {
    e.preventDefault(); setSaving(true); setError("");
    try {
      const provider = dashboard?.mode === "google_cloud_monitoring" ? "google_cloud_monitoring" : "simulation";
      await createResource(token, {
        name, region, provider,
        project_id: provider === "google_cloud_monitoring" ? projectId : null,
        provider_resource_id: provider === "google_cloud_monitoring" ? instanceId : null
      });
      setName(""); setProjectId(""); setInstanceId(""); setShowForm(false); onAdded();
    } catch (err) { setError(err instanceof Error ? err.message : "Could not add resource"); }
    finally { setSaving(false); }
  }
  const liveMode = dashboard?.mode === "google_cloud_monitoring";
  return <><PageHeading eyebrow="TELEMETRY STREAM" title="Resource monitoring" subtitle="Timestamped metrics collected from your account's configured sources." />
    <div className="monitoring-actions"><span className="caption">{liveMode ? "Google Cloud Monitoring is selected for live collection." : "Simulation metrics are synthetic and clearly labelled."}</span><button className="secondary-btn" onClick={() => setShowForm(v => !v)}><Plus size={14} />Add resource</button></div>
    {showForm && <form className="panel resource-form" onSubmit={submit}>
      <div className="resource-form-heading"><div><span className="eyebrow">RESOURCE INVENTORY</span><h2>Connect a resource</h2></div><span className="simulation-tag">{liveMode ? "LIVE COLLECTOR" : "SIMULATION"}</span></div>
      <div className="resource-form-grid">
        <label>Display name<input required minLength={2} maxLength={120} value={name} onChange={e => setName(e.target.value)} placeholder="payments-api" /></label>
        <label>Region<input required maxLength={80} value={region} onChange={e => setRegion(e.target.value)} placeholder="us-central1" /></label>
        {liveMode && <>
          <label>Google Cloud project ID<input required value={projectId} onChange={e => setProjectId(e.target.value)} placeholder="my-project" /></label>
          <label>Compute Engine instance ID<input required value={instanceId} onChange={e => setInstanceId(e.target.value)} placeholder="numeric instance ID" /></label>
        </>}
      </div>
      {error && <div className="notice error">{error}</div>}
      <div className="resource-form-footer"><small>{liveMode ? "Read-only metrics. Enable Monitoring API and Ops Agent for full memory/disk coverage." : "This resource will use the labelled local simulation collector."}</small><button className="primary-btn" disabled={saving}>{saving ? "Adding…" : "Add to inventory"}</button></div>
    </form>}
    <div className="stats-grid four"><StatCard title="CPU" value={format(cpu)} icon={Cpu} tone="cyan" note="Latest fleet average" /><StatCard title="Memory" value={format(memory)} icon={MemoryStick} tone="violet" note="Latest fleet average" /><StatCard title="Disk" value={format(disk)} icon={HardDrive} tone="orange" note="Latest fleet average" /><StatCard title="Network" value={format(network, " Mbps")} icon={Network} tone="blue" note="Latest fleet average" /></div>
    <div className="dashboard-grid"><div className="wide"><ChartBoundary><ResourceChart data={dashboard?.timeline || []} title="CPU, memory and disk history" /></ChartBoundary></div><div className="narrow"><ChartBoundary><NetworkChart data={dashboard?.timeline || []} /></ChartBoundary></div></div>
    <div className="section-title"><div><span className="eyebrow">COMPUTE INVENTORY</span><h2>Resource comparison</h2></div></div><ResourceTable resources={dashboard?.resources || []} />
  </>;
}
function Predictions({data, onRun}: {data: any; onRun: () => void}) {
  return <><PageHeading eyebrow="PREDICTIVE OPERATIONS" title="AI predictions" subtitle="Forecasts use your stored time series; risk scores remain explainable heuristics until labelled incident data exists." />
    <div className="notice info"><Sparkles size={16} /><span>Risk scores are not calibrated failure probabilities. Forecast intervals are residual-based and depend on available history.</span></div>
    <div className="section-title"><div><span className="eyebrow">DEMAND OUTLOOK</span><h2>Six-step forecasts</h2></div><button className="secondary-btn" onClick={onRun}>Run &amp; save forecast</button></div>
    <div className="prediction-grid">{(data?.items || []).map((item: any) => <section className="panel prediction-card" key={item.resource_id}><div className="panel-heading"><div><span className="eyebrow">RESOURCE FORECAST</span><h2>{item.resource_name}</h2></div><span className="resource-dot" /></div><div className="forecast-list">{Object.entries(item.metrics || {}).map(([key, f]: [string, any]) => <div className="forecast-row" key={key}><span>{key.replace("_", " ")}</span><b>{f.values?.length ? format(f.values[f.values.length - 1], key === "network_mbps" ? " Mbps" : "%") : "—"}</b><small>{f.method} · MAE {f.mae == null ? "n/a" : f.mae}</small></div>)}</div><div className="forecast-graphs">{Object.entries(item.metrics || {}).map(([key, forecast]: [string, any]) => <ChartBoundary key={key}><ForecastChart forecast={forecast} label={key.replace("_", " ")} /></ChartBoundary>)}</div></section>)}</div>
    <div className="section-title"><div><span className="eyebrow">FAILURE RISK</span><h2>Resource risk assessments</h2></div></div>
    <div className="risk-grid">{(data?.failure_risks || []).map((risk: any) => <div className="panel risk-card" key={risk.resource_id}><div className="risk-ring" style={{"--score": `${risk.risk_score * 3.6}deg`} as CSSProperties}><span>{risk.risk_score}<small>/100</small></span></div><div><h3>{risk.resource_name}</h3><span className={`risk-band ${risk.risk_band}`}>{risk.risk_band} · heuristic</span><p>{risk.contributors?.length ? risk.contributors.map((x: any) => `${x.metric} +${x.contribution}`).join(" · ") : "No elevated utilization contributors."}</p></div></div>)}</div>
  </>;
}

function Optimization({data, onSimulate}: {data: any; onSimulate: () => void}) {
  return <><PageHeading eyebrow="DECISION SUPPORT" title="Resource optimization" subtitle="Compare static, reactive, and forecast plus risk-aware allocations before making any operational decision." />
    <div className="notice info"><Shield size={16} /><span>Simulation only. Recommendations are not applied to cloud infrastructure.</span><button className="text-btn" onClick={onSimulate}>Refresh simulation</button></div>
    <div className="strategy-grid">{[
      {key:"static", title:"Static", desc:"Keep the current replica allocation.", icon:Server},
      {key:"reactive", title:"Reactive", desc:"Scale when observed CPU crosses a threshold.", icon:Activity},
      {key:"ai", title:"Forecast + risk aware", desc:"Use demand outlook and risk headroom.", icon:Sparkles}
    ].map(strategy => {const Icon = strategy.icon; return <div className={`panel strategy-card ${strategy.key === "ai" ? "featured" : ""}`} key={strategy.key}><div className="strategy-icon"><Icon size={18} /></div><span className="eyebrow">ALLOCATION STRATEGY</span><h2>{strategy.title}</h2><p>{strategy.desc}</p><span className="strategy-tag">{strategy.key === "ai" ? "PROPOSED POLICY" : "BASELINE"}</span></div>;})}</div>
    <div className="section-title"><div><span className="eyebrow">BEFORE / AFTER</span><h2>Allocation simulation</h2></div></div>
    <div className="panel table-panel"><div className="table-scroll"><table><thead><tr><th>Resource</th><th>CPU peak forecast</th><th>Risk score</th><th>Current</th><th>Reactive</th><th>AI simulated</th><th>Decision</th></tr></thead><tbody>{(data?.items || []).map((x: any) => <tr key={x.resource_id}><td><b>{x.resource_name}</b><small>Demand forecast</small></td><td>{x.forecast_cpu_peak.toFixed(1)}%</td><td><span className={x.risk_score >= 65 ? "risk-band high" : "risk-band low"}>{x.risk_score}/100</span></td><td>{x.static.replicas} replicas</td><td>{x.reactive.replicas} replicas</td><td className="highlight-cell">{x.ai.replicas} replicas</td><td><span className="simulation-tag">SIMULATED</span></td></tr>)}</tbody></table></div></div>
  </>;
}

function AlertsView({items, anomalyCount}: {items: any[]; anomalyCount: number}) {
  return <><PageHeading eyebrow="OPERATIONAL SIGNALS" title="Alerts & events" subtitle="Review stored risk notices and unusual metric patterns with their resource and timestamp context." />
    <div className="stats-grid three"><StatCard title="Open alert history" value={String(items.filter(x => !x.resolved).length)} icon={AlertTriangle} tone="orange" note="Derived from current stored data" /><StatCard title="Anomaly events" value={String(anomalyCount)} icon={Activity} tone="violet" note="Detected in recent history" /><StatCard title="Critical risk scores" value={String(items.filter(x => x.severity === "critical").length)} icon={Shield} tone="cyan" note="Threshold heuristic" /></div>
    <div className="section-title"><div><span className="eyebrow">ALERT HISTORY</span><h2>Recent events</h2></div></div><AlertList items={items} empty="No alert events have been recorded for this account." />
  </>;
}

function AlertList({items, empty = "No alerts right now. We'll surface new signals here."}: {items: any[]; empty?: string}) {
  if (!items.length) return <div className="panel empty-list"><div className="empty-check"><Check size={20} /></div><div><b>All clear</b><p>{empty}</p></div></div>;
  return <div className="alert-list">{items.map((item: any) => <div className="panel alert-item" key={item.id || `${item.title}-${item.created_at}`}><span className={`severity-icon ${item.severity}`}><AlertTriangle size={16} /></span><div className="alert-copy"><b>{item.title}</b><p>{item.description}</p><small>{item.resource_name} · {new Date(item.created_at).toLocaleString()}</small></div><span className={`severity-label ${item.severity}`}>{item.severity}</span></div>)}</div>;
}

function ResourceTable({resources}: {resources: any[]}) {
  return <div className="panel table-panel"><div className="table-scroll"><table><thead><tr><th>Resource</th><th>Provider / region</th><th>CPU</th><th>Memory</th><th>Disk</th><th>Network</th><th>Instances</th></tr></thead><tbody>{resources.map(r => <tr key={r.id}><td><div className="resource-name"><span className="resource-icon"><Server size={15} /></span><div><b>{r.name}</b><small>{r.cpu_cores} vCPU · {r.memory_gb} GB RAM</small></div></div></td><td><span className="provider-label">{r.provider}</span><small>{r.region}</small></td><td><Usage value={r.metrics?.cpu_percent} /></td><td><Usage value={r.metrics?.memory_percent} /></td><td><Usage value={r.metrics?.disk_percent} /></td><td>{format(r.metrics?.network_mbps, " Mbps")}</td><td>{r.replicas}</td></tr>)}</tbody></table></div></div>;
}

function Usage({value}: {value?: number}) {
  const n = typeof value === "number" ? value : 0;
  return <div className="usage-cell"><b>{format(value)}</b><span><i style={{width: `${Math.min(100, n)}%`}} className={n > 80 ? "hot" : ""} /></span></div>;
}
