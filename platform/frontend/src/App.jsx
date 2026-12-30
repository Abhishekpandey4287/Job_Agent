import { useEffect, useState } from "react";
import { Link, Navigate, Route, Routes, useLocation, useNavigate, useParams } from "react-router-dom";
import { api } from "./api";

function useAuth() {
  return Boolean(localStorage.getItem("accessToken"));
}

function Shell({ children }) {
  const loc = useLocation();
  const nav = [
    ["/", "Dashboard"],
    ["/agents", "Agents"],
    ["/jobs", "Jobs"],
    ["/profiles", "Profiles"],
    ["/referrals", "Referrals"],
    ["/files", "Files"],
  ];
  return (
    <div className="shell">
      <header className="nav">
        <div className="brand">JobAgent</div>
        <nav className="nav-links">
          {nav.map(([to, label]) => (
            <Link key={to} to={to} className={loc.pathname === to || (to !== "/" && loc.pathname.startsWith(to)) ? "active" : ""}>
              {label}
            </Link>
          ))}
        </nav>
        <div className="nav-actions">
          <button
            className="btn ghost"
            onClick={() => {
              localStorage.removeItem("accessToken");
              window.location.href = "/login";
            }}
          >
            Sign out
          </button>
        </div>
      </header>
      <main className="main">{children}</main>
    </div>
  );
}

function Private({ children }) {
  if (!useAuth()) return <Navigate to="/login" replace />;
  return <Shell>{children}</Shell>;
}

function Login() {
  const nav = useNavigate();
  const [username, setUsername] = useState("admin");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  async function submit(e) {
    e.preventDefault();
    setError("");
    try {
      const res = await api.login(username, password);
      localStorage.setItem("accessToken", res.accessToken);
      nav("/");
    } catch (err) {
      setError(err.message || "Login failed");
    }
  }
  return (
    <div className="login-wrap">
      <form className="login-card" onSubmit={submit}>
        <h1>Job Agent Platform</h1>
        <p>Manage discovery, resumes, and referrals remotely.</p>
        {error && <div className="error">{error}</div>}
        <label className="field">
          Username
          <input value={username} onChange={(e) => setUsername(e.target.value)} />
        </label>
        <label className="field">
          Password
          <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} />
        </label>
        <button className="btn primary" type="submit" style={{ width: "100%", marginTop: "0.35rem" }}>
          Sign in
        </button>
      </form>
    </div>
  );
}

function Dashboard() {
  const [stats, setStats] = useState(null);
  const [health, setHealth] = useState(null);
  const [err, setErr] = useState("");
  useEffect(() => {
    Promise.all([api.stats(), api.health()])
      .then(([s, h]) => {
        setStats(s);
        setHealth(h);
      })
      .catch((e) => setErr(e.message));
  }, []);
  return (
    <div>
      <h1 className="page-title">Hunt smarter. Run agents from anywhere.</h1>
      <p className="page-sub">Live status from Spring + Python worker — discovery, resumes, and referrals in one place.</p>
      <div className="hero-actions">
        <Link className="btn primary" to="/agents">Start an agent</Link>
        <Link className="btn ghost" to="/jobs">View jobs</Link>
      </div>
      {err && <div className="error">{err}</div>}
      <div className="grid">
        <div className="stat"><div className="label">Jobs total</div><div className="value">{stats?.jobsTotal ?? "—"}</div></div>
        <div className="stat"><div className="label">Jobs today</div><div className="value">{stats?.jobsToday ?? "—"}</div></div>
        <div className="stat"><div className="label">High scoring</div><div className="value">{stats?.highScoring ?? "—"}</div></div>
        <div className="stat"><div className="label">Applications</div><div className="value">{stats?.applications ?? "—"}</div></div>
        <div className="stat"><div className="label">Interviews</div><div className="value">{stats?.interviews ?? "—"}</div></div>
        <div className="stat"><div className="label">Offers</div><div className="value">{stats?.offers ?? "—"}</div></div>
      </div>
      <div className="panel purple">
        <h2>Infrastructure</h2>
        <p className="muted">Worker ok: {String(health?.worker?.ok)} · Browser: {String(health?.browser)} · Postgres: {String(health?.postgres)}</p>
        <p className="muted">Scheduler enabled: {String(stats?.scheduler?.enabled)} · Cron: {stats?.scheduler?.cronExpression} ({stats?.scheduler?.zone})</p>
      </div>
      <div className="panel">
        <h2>Recent executions</h2>
        <table className="table">
          <thead><tr><th>Agent</th><th>Status</th><th>Started</th><th></th></tr></thead>
          <tbody>
            {(stats?.recentExecutions || []).map((e) => (
              <tr key={e.id}>
                <td>{e.agentId}</td>
                <td><span className="badge">{e.status}</span></td>
                <td className="muted">{e.startedAt || e.createdAt}</td>
                <td><Link to={`/agents/${e.id}`}>Open</Link></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function Agents() {
  const [agents, setAgents] = useState([]);
  const [history, setHistory] = useState([]);
  const [msg, setMsg] = useState("");
  const [sched, setSched] = useState(null);
  async function refresh() {
    const [a, h, s] = await Promise.all([api.agents(), api.executions(), api.scheduler()]);
    setAgents(a);
    setHistory(h);
    setSched(s);
  }
  useEffect(() => {
    refresh().catch((e) => setMsg(e.message));
  }, []);
  async function start(id) {
    setMsg("");
    try {
      const exe = await api.startAgent(id);
      setMsg(`Started ${id}: ${exe.id}`);
      await refresh();
    } catch (e) {
      setMsg(e.message);
    }
  }
  return (
    <div>
      <h1 className="page-title">Agents</h1>
      <p className="page-sub">Allowlisted existing Python entry points only.</p>
      {msg && <p className="muted">{msg}</p>}
      <div className="panel glass">
        <h2>Morning schedule (07:45 Asia/Kolkata → full_pipeline)</h2>
        <div className="row">
          <span className="badge">{sched?.enabled ? "enabled" : "disabled"}</span>
          <button className="btn" onClick={() => api.setScheduler(!(sched?.enabled)).then(setSched)}>
            Toggle
          </button>
        </div>
      </div>
      <div className="panel">
        <h2>Start agent</h2>
        <div className="row">
          {agents.map((a) => (
            <button key={a.agentId} className="btn primary" onClick={() => start(a.agentId)}>
              {a.agentId}
            </button>
          ))}
        </div>
        <ul className="muted">
          {agents.map((a) => (
            <li key={a.agentId + "-d"}>{a.agentId}: {a.description}</li>
          ))}
        </ul>
      </div>
      <div className="panel">
        <h2>History</h2>
        <table className="table">
          <thead><tr><th>ID</th><th>Agent</th><th>Status</th><th></th></tr></thead>
          <tbody>
            {history.map((e) => (
              <tr key={e.id}>
                <td className="muted" style={{ fontFamily: "var(--mono)", fontSize: "0.75rem" }}>{e.id}</td>
                <td>{e.agentId}</td>
                <td><span className="badge">{e.status}</span></td>
                <td><Link to={`/agents/${e.id}`}>Details</Link></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function ExecutionDetail() {
  const { id } = useParams();
  const [exe, setExe] = useState(null);
  const [logs, setLogs] = useState("");
  useEffect(() => {
    let alive = true;
    async function tick() {
      try {
        const [e, l] = await Promise.all([api.execution(id), api.logs(id)]);
        if (!alive) return;
        setExe(e);
        setLogs(typeof l === "string" ? l : String(l));
      } catch (err) {
        if (alive) setLogs(String(err.message));
      }
    }
    tick();
    const t = setInterval(tick, 3000);
    return () => {
      alive = false;
      clearInterval(t);
    };
  }, [id]);
  return (
    <div>
      <h1 className="page-title">Execution</h1>
      <p className="page-sub">{exe?.agentId} · {exe?.status}</p>
      <div className="row">
        <button className="btn danger" onClick={() => api.cancel(id).then(setExe)}>Cancel</button>
        <span className="muted">Heartbeat: {exe?.heartbeatAt || "—"}</span>
      </div>
      {exe?.errorMessage && <p className="error">{exe.errorMessage}</p>}
      {exe?.skipReason && <p className="muted">Skip reason: {exe.skipReason}</p>}
      <div className="panel">
        <h2>Logs</h2>
        <div className="logs">{logs || "No logs yet."}</div>
      </div>
    </div>
  );
}

function Jobs() {
  const [jobs, setJobs] = useState([]);
  const [minScore, setMinScore] = useState("70");
  const [msg, setMsg] = useState("");
  const [packet, setPacket] = useState(null);
  async function refresh() {
    setJobs(await api.jobs({ minScore, limit: "100" }));
  }
  useEffect(() => {
    refresh().catch((e) => setMsg(e.message));
  }, [minScore]);
  async function prepare(jobId) {
    setMsg("");
    try {
      const res = await api.prepareApply(jobId);
      setPacket(res);
      if (res?.artifacts?.application_url) {
        window.open(res.artifacts.application_url, "_blank", "noopener");
      }
      await refresh();
    } catch (e) {
      setMsg(e.message);
    }
  }
  async function mark(jobId, status) {
    setMsg("");
    try {
      await api.updateJobStatus(jobId, status);
      await refresh();
    } catch (e) {
      setMsg(e.message);
    }
  }
  return (
    <div>
      <h1 className="page-title">Jobs</h1>
      <p className="page-sub">
        Manual apply assist — opens the portal URL and updates tracker status. Never auto-submits.
      </p>
      {msg && <p className="error">{msg}</p>}
      {packet && (
        <div className="panel">
          <h2>Apply checklist</h2>
          <p className="muted">{packet.message}</p>
          <ol>
            {(packet.checklist || []).map((c) => (
              <li key={c}>{c}</li>
            ))}
          </ol>
          {packet.artifacts?.resume_pdf && (
            <p className="muted">Resume PDF: {packet.artifacts.resume_pdf}</p>
          )}
        </div>
      )}
      <div className="row" style={{ marginBottom: "0.75rem" }}>
        <label className="muted">Min score
          <input value={minScore} onChange={(e) => setMinScore(e.target.value)} style={{ marginLeft: 8 }} />
        </label>
      </div>
      <div className="panel">
        <table className="table">
          <thead>
            <tr>
              <th>Score</th>
              <th>Title</th>
              <th>Company</th>
              <th>Status</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {jobs.map((j) => (
              <tr key={j.job_id}>
                <td>{j.match_score ?? "—"}</td>
                <td>{j.title}</td>
                <td>{j.company}</td>
                <td>{j.application_status}</td>
                <td className="row">
                  {(j.application_url || j.job_url) && (
                    <a href={j.application_url || j.job_url} target="_blank" rel="noreferrer">Open</a>
                  )}
                  <button className="btn ghost" type="button" onClick={() => prepare(j.job_id)}>
                    Prepare to apply
                  </button>
                  <button className="btn ghost" type="button" onClick={() => mark(j.job_id, "APPLIED")}>
                    Mark applied
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function Profiles() {
  const [profiles, setProfiles] = useState([]);
  const [folder, setFolder] = useState("3-NewTrack");
  const [msg, setMsg] = useState("");
  async function refresh() {
    setProfiles(await api.profiles());
  }
  useEffect(() => {
    refresh().catch((e) => setMsg(e.message));
  }, []);
  return (
    <div>
      <h1 className="page-title">Profiles</h1>
      <p className="page-sub">Manages real folders under data/resume/profiles/.</p>
      {msg && <p className="muted">{msg}</p>}
      <div className="panel row">
        <input value={folder} onChange={(e) => setFolder(e.target.value)} />
        <button className="btn primary" onClick={() => api.createProfile({ folderName: folder }).then(refresh).catch((e) => setMsg(e.message))}>
          Create
        </button>
      </div>
      <div className="panel">
        <table className="table">
          <thead><tr><th>Folder</th><th>Priority</th><th>Enabled</th><th>Files</th><th></th></tr></thead>
          <tbody>
            {profiles.map((p) => (
              <tr key={p.folderName}>
                <td>{p.folderName}</td>
                <td>{p.priority}</td>
                <td>{String(p.enabled)}</td>
                <td className="muted">{(p.files || []).join(", ")}</td>
                <td className="row">
                  <button className="btn" onClick={() => api.updateProfile(p.folderName, { enabled: !p.enabled }).then(refresh)}>
                    Toggle
                  </button>
                  <button className="btn danger" onClick={() => {
                    if (confirm(`Delete ${p.folderName}?`)) {
                      api.deleteProfile(p.folderName).then(refresh).catch((e) => setMsg(e.message));
                    }
                  }}>
                    Delete
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

function Referrals() {
  return (
    <div>
      <h1 className="page-title">Referrals</h1>
      <p className="page-sub">Independent of morning schedule. Runs scripts/run_referral_agent.py.</p>
      <div className="panel">
        <button className="btn primary" onClick={() => api.startAgent("referral").then((e) => alert(`Started ${e.id}`)).catch((e) => alert(e.message))}>
          Run referral agent
        </button>
        <p className="muted" style={{ marginTop: "0.75rem" }}>
          Outputs land in output/YYYY-MM-DD/referral_profiles.xlsx and .md — browse under Files.
        </p>
      </div>
    </div>
  );
}

function sortFileItems(items) {
  const dateRe = /^(\d{4}-\d{2}-\d{2})/;
  return [...items].sort((a, b) => {
    const aDate = dateRe.exec(a.name || "");
    const bDate = dateRe.exec(b.name || "");
    // Newest date folders first
    if (aDate && bDate) return bDate[1].localeCompare(aDate[1]);
    if (aDate && !bDate) return -1;
    if (!aDate && bDate) return 1;
    // Then directories before files
    if (a.directory !== b.directory) return a.directory ? -1 : 1;
    // Hide-dotfiles tend to sink; otherwise A–Z
    const aDot = (a.name || "").startsWith(".");
    const bDot = (b.name || "").startsWith(".");
    if (aDot !== bDot) return aDot ? 1 : -1;
    return String(a.name || "").localeCompare(String(b.name || ""), undefined, {
      sensitivity: "base",
      numeric: true,
    });
  });
}

function Files() {
  const [path, setPath] = useState("output");
  const [items, setItems] = useState([]);
  useEffect(() => {
    api.files(path)
      .then((list) => setItems(sortFileItems(Array.isArray(list) ? list : [])))
      .catch(console.error);
  }, [path]);
  return (
    <div>
      <h1 className="page-title">Files</h1>
      <p className="page-sub">Allowlisted roots: output/, data/resume/</p>
      <div className="row" style={{ marginBottom: "0.75rem" }}>
        <button className="btn" onClick={() => setPath("output")}>output/</button>
        <button className="btn" onClick={() => setPath("data/resume/profiles")}>profiles/</button>
        <span className="muted">{path}</span>
      </div>
      <div className="panel">
        <table className="table">
          <thead><tr><th>Name</th><th>Type</th><th>Size</th><th></th></tr></thead>
          <tbody>
            {items.map((it) => (
              <tr key={it.path}>
                <td>
                  {it.directory ? (
                    <button className="btn" onClick={() => setPath(it.path)}>{it.name}/</button>
                  ) : (
                    it.name
                  )}
                </td>
                <td>{it.directory ? "dir" : "file"}</td>
                <td>{it.size}</td>
                <td>
                  {!it.directory && (
                    <a href={api.downloadUrl(it.path)} target="_blank" rel="noreferrer">Download</a>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route path="/" element={<Private><Dashboard /></Private>} />
      <Route path="/agents" element={<Private><Agents /></Private>} />
      <Route path="/agents/:id" element={<Private><ExecutionDetail /></Private>} />
      <Route path="/jobs" element={<Private><Jobs /></Private>} />
      <Route path="/profiles" element={<Private><Profiles /></Private>} />
      <Route path="/referrals" element={<Private><Referrals /></Private>} />
      <Route path="/files" element={<Private><Files /></Private>} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
