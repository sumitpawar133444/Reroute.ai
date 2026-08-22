import { FormEvent, useEffect, useState } from "react";
import {
  approve,
  canApprove,
  getConnectors,
  getDashboard,
  getMe,
  getNotifications,
  getToken,
  login,
  reject,
  setToken,
  type AuthUser,
  type Connector,
  type Dashboard,
} from "./api";

import { LandingPage } from "./LandingPage";
import { ChatAssistant } from "./ChatAssistant";
import { relative } from "./lib/format";
import { COMMAND_EXAMPLES } from "./lib/command";
import { applyTheme, getStoredTheme, nextTheme, type Theme } from "./lib/theme";
import { AnalyticsPage } from "./pages/Analytics";
import { ApprovalsPage } from "./pages/Approvals";
import { AuditPage } from "./pages/Audit";
import { CommandPage } from "./pages/Command";
import { ExecutionPage } from "./pages/Execution";
import { IncidentWorkspace } from "./pages/IncidentWorkspace";
import { IncidentsPage } from "./pages/Incidents";
import { IntegrationsPage } from "./pages/Integrations";
import { InventoryPage } from "./pages/Inventory";
import { NetworkPage } from "./pages/Network";
import { OverviewPage } from "./pages/Overview";
import { PoliciesPage } from "./pages/Policies";
import { RecommendationsPage } from "./pages/Recommendations";
import { ShipmentsPage } from "./pages/Shipments";
import { SimulationPage } from "./pages/Simulation";
import { BrandLogo } from "./ui/BrandLogo";
import { ThemeToggle } from "./ui/ThemeToggle";
import "./landing.css";
import "./styles.css";
import type { View } from "./types";

const NAV: { group: string; items: { id: View; label: string }[] }[] = [
  {
    group: "Control tower",
    items: [
      { id: "overview", label: "Overview" },
      { id: "analytics", label: "Analytics" },
      { id: "incidents", label: "Incidents" },
      { id: "shipments", label: "Shipments" },
      { id: "network", label: "Network" },
      { id: "inventory", label: "Inventory" },
    ],
  },
  {
    group: "AI",
    items: [
      { id: "command", label: "AI Command Center" },
      { id: "recommendations", label: "Recommendations" },
      { id: "simulate", label: "What-If Simulation" },
    ],
  },
  {
    group: "Operations",
    items: [
      { id: "approvals", label: "Approvals" },
      { id: "execution", label: "Execution" },
      { id: "audit", label: "Audit Trail" },
    ],
  },
  {
    group: "Platform",
    items: [
      { id: "integrations", label: "Integrations" },
      { id: "policies", label: "Policies" },
      { id: "settings", label: "Settings" },
    ],
  },
];

const VIEWS: View[] = NAV.flatMap((group) => group.items.map((item) => item.id));

/** Parse a pathname like /controltower/incidents or /controltower/incidents/INC-123 */
function parseAppPath(pathname: string): { view: View; incidentId: string | null } {
  // strip leading /controltower
  const rest = pathname.replace(/^\/controltower\/?/, "");
  const parts = rest.split("/").filter(Boolean);
  const seg = (parts[0] ?? "overview") as View;
  const view: View = VIEWS.includes(seg) ? seg : "overview";
  // /controltower/incidents/:id
  const incidentId = view === "incidents" && parts[1] ? parts[1] : null;
  return { view, incidentId };
}

export function App() {
  const [path, setPath] = useState(() => window.location.pathname);
  const [theme, setTheme] = useState<Theme>(getStoredTheme);

  // True while we're validating an existing token on a public page.
  // Only run this check when the user lands on / or /login AND a token is stored —
  // i.e. they were previously logged in. /controltower/* routes handle their own auth.
  const isPublicPage = path === "/" || path === "" || path === "/login";
  const [checking, setChecking] = useState(() => isPublicPage && !!getToken());

  useEffect(() => {
    applyTheme(theme);
  }, [theme]);

  useEffect(() => {
    const onPop = () => setPath(window.location.pathname);
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);

  // Session restore: runs once on mount if we have a stored token on a public page.
  useEffect(() => {
    if (!checking) return;
    getMe()
      .then(() => {
        // Token is still valid — skip login and land on dashboard.
        window.history.replaceState({}, "", "/controltower/overview");
        setPath("/controltower/overview");
      })
      .catch(() => {
        // Token expired or invalid — wipe it and show the normal public page.
        setToken(null);
      })
      .finally(() => setChecking(false));
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const toggleTheme = () => setTheme((current) => nextTheme(current));

  const navigate = (nextPath: string) => {
    window.history.pushState({}, "", nextPath);
    setPath(nextPath);
  };

  // While validating existing session, render nothing (< 100ms on local API).
  if (checking) return null;

  // Landing page
  if (path === "/" || path === "") {
    return (
      <LandingPage
        theme={theme}
        onToggleTheme={toggleTheme}
        onOpenApp={() => navigate("/login")}
        onOpenSimulation={() => navigate("/controltower/simulate")}
        onOpenAnalytics={() => navigate("/controltower/analytics")}
      />
    );
  }

  // Login page — direct URL /login
  if (path === "/login") {
    return (
      <LoginPage
        theme={theme}
        onToggleTheme={toggleTheme}
        hint=""
        onAuthed={() => navigate("/controltower/overview")}
      />
    );
  }

  // Redirect bare /controltower → /controltower/overview
  if (path === "/controltower" || path === "/controltower/") {
    window.history.replaceState({}, "", "/controltower/overview");
    return <ControlTowerApp theme={theme} onToggleTheme={toggleTheme} onLeave={() => navigate("/")} navigate={navigate} />;
  }

  // All /controltower/* routes
  if (path.startsWith("/controltower")) {
    return <ControlTowerApp theme={theme} onToggleTheme={toggleTheme} onLeave={() => navigate("/")} navigate={navigate} />;
  }

  // Unknown path → redirect to landing
  window.history.replaceState({}, "", "/");
  return (
    <LandingPage
      theme={theme}
      onToggleTheme={toggleTheme}
      onOpenApp={() => navigate("/login")}
      onOpenSimulation={() => navigate("/controltower/simulate")}
      onOpenAnalytics={() => navigate("/controltower/analytics")}
    />
  );
}



function ControlTowerApp({
  theme,
  onToggleTheme,
  onLeave,
  navigate,
}: {
  theme: Theme;
  onToggleTheme: () => void;
  onLeave: () => void;
  navigate: (path: string) => void;
}) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [ready, setReady] = useState(false);

  const { view: initialView, incidentId: initialIncidentId } = parseAppPath(window.location.pathname);
  const [view, setView] = useState<View>(initialView);
  const [selectedId, setSelectedId] = useState<string | null>(initialIncidentId);
  const [toast, setToast] = useState("");
  const [toastOk, setToastOk] = useState(false);
  const [executive, setExecutive] = useState(false);
  const [palette, setPalette] = useState(false);
  const [dashboard, setDashboard] = useState<Dashboard | null>(null);
  const [connectors, setConnectors] = useState<Connector[]>([]);
  const [unread, setUnread] = useState(0);

  useEffect(() => {
    getMe()
      .then(setUser)
      .catch(() => {
        setToken(null);
      })
      .finally(() => setReady(true));
  }, []);



  const refreshStatus = () => {
    getDashboard().then(setDashboard).catch(() => undefined);
    getConnectors().then(setConnectors).catch(() => undefined);
    getNotifications()
      .then((rows) => setUnread(rows.filter((row) => !row.read).length))
      .catch(() => undefined);
  };

  useEffect(() => {
    if (!user) return;
    refreshStatus();
    const timer = window.setInterval(refreshStatus, 30000);
    return () => window.clearInterval(timer);
  }, [user]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setPalette(true);
      }
      if (event.key === "Escape") setPalette(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const showToast = (message: string, ok = false) => {
    setToast(message);
    setToastOk(ok);
    window.setTimeout(() => setToast(""), 4000);
  };

  const go = (next: View) => {
    setSelectedId(null);
    setView(next);
    setPalette(false);
    if (next !== "overview") setExecutive(false);
    navigate(`/controltower/${next}`);

  };

  const openIncident = (id: string) => {
    setView("incidents");
    setSelectedId(id);
    setPalette(false);
    navigate(`/controltower/incidents/${id}`);

  };

  const handleApprove = async (id: string) => {
    await approve(id);
    showToast("AI plan approved. Simulated execution recorded.", true);
    refreshStatus();
  };

  const handleReject = async (id: string) => {
    await reject(id);
    showToast("Recommendation rejected.");
    refreshStatus();
  };

  if (!ready) return <p className="login-shell">Loading control tower…</p>;

  if (!user) {
    // Not authenticated — send to /login, preserving intended destination
    navigate("/login");
    return null;
  }

  const lastSync = connectors.find((row) => row.last_heartbeat)?.last_heartbeat;
  const health = dashboard?.network_health_pct ?? null;

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand-lockup">
          <BrandLogo variant="compact" />
          <div className="brand-sub">AI Supply Chain Control Tower</div>
        </div>
        <div className="corridor-chip">{dashboard?.corridor || "Asia → Singapore → Middle East / Europe"}</div>
        <div className="top-right">
          <ThemeToggle theme={theme} onToggle={onToggleTheme} />
          <span className="live-dot" title="Demo environment with live engine state">Live</span>
          <span className="sub" style={{ margin: 0 }}>AI Active</span>
          <span className="sub" style={{ margin: 0 }}>Last sync {lastSync ? relative(lastSync) : "n/a"}</span>
          <button className="icon-btn" type="button" onClick={() => go("overview")} title="Notifications">
            Alerts{unread ? ` ${unread}` : ""}
          </button>
          <button className="kbd" type="button" onClick={() => setPalette(true)} title="Open AI Command Center">
            ⌘ K
          </button>
          <button
            className={`icon-btn ${executive ? "active" : ""}`}
            type="button"
            onClick={() => {
              setExecutive((value) => !value);
              go("overview");
            }}
          >
            {executive ? "Executive" : "Control tower"}
          </button>
          <span className="sub" style={{ margin: 0 }}>{user.name}</span>
        </div>
      </header>
      <nav className="nav" aria-label="Primary">
        {NAV.map((group) => (
          <div key={group.group}>
            <div className="nav-group">{group.group}</div>
            {group.items.map((item) => (
              <button
                key={item.id}
                className={view === item.id && !selectedId ? "active" : ""}
                onClick={() => go(item.id)}
              >
                {item.label}
              </button>
            ))}
          </div>
        ))}
        <div className="user-chip">
          <strong>{user.name}</strong>
          <span>{user.role} · {user.org_name}</span>
          <button className="btn ghost" type="button" onClick={onLeave}>
            Product site
          </button>
          <button
            className="btn ghost"
            onClick={() => {
              setToken(null);
              setUser(null);
              setSelectedId(null);
              navigate("/login");
            }}
          >
            Switch user
          </button>
        </div>
      </nav>
      <main className={`main ${view === "analytics" && !selectedId ? "main-analytics" : ""}`}>
        <div className="status-strip">
          <span className="live-dot">AI control tower active</span>
          <span>Network: <strong>Asia → Europe</strong></span>
          <span>
            Last synchronized: <strong>{lastSync ? relative(lastSync) : "n/a"}</strong>
          </span>
          <span>
            Network health: <strong>{health === null ? "—" : `${health}%`}</strong>
          </span>
          <span>
            Events processed: <strong>{dashboard?.events_processed ?? "—"}</strong>
          </span>
          <span className="demo-chip">Demo environment</span>
        </div>

        {toast && <div className={`toast ${toastOk ? "ok" : ""}`}>{toast}</div>}

        <ChatAssistant />
        {selectedId ? (
          <IncidentWorkspace
            id={selectedId}
            role={user.role}
            canDecide={canApprove(user.role)}
            onBack={() => {
              setSelectedId(null);
              navigate("/controltower/incidents");

            }}

            onApprove={handleApprove}
            onReject={handleReject}
            onError={showToast}
          />
        ) : view === "overview" ? (
          <OverviewPage executive={executive} onOpen={openIncident} onNavigate={go} />
        ) : view === "analytics" ? (
          <AnalyticsPage />
        ) : view === "incidents" ? (
          <IncidentsPage onOpen={setSelectedId} />
        ) : view === "shipments" ? (
          <ShipmentsPage onOpenIncident={openIncident} />
        ) : view === "network" ? (
          <NetworkPage onOpen={openIncident} />
        ) : view === "inventory" ? (
          <InventoryPage />
        ) : view === "command" ? (
          <CommandPage onOpen={openIncident} onNavigate={go} />
        ) : view === "recommendations" ? (
          <RecommendationsPage onOpen={openIncident} />
        ) : view === "simulate" ? (
          <SimulationPage role={user.role} onOpen={openIncident} onError={showToast} />
        ) : view === "approvals" ? (
          <ApprovalsPage role={user.role} onOpen={openIncident} onApprove={handleApprove} onReject={handleReject} />
        ) : view === "execution" ? (
          <ExecutionPage onOpen={openIncident} />
        ) : view === "audit" ? (
          <AuditPage />
        ) : view === "integrations" ? (
          <IntegrationsPage />
        ) : view === "policies" ? (
          <PoliciesPage role={user.role} onError={showToast} />
        ) : (
          <SettingsPage user={user} />
        )}
      </main>
      {palette && (
        <div className="palette" onClick={() => setPalette(false)} role="presentation">
          <div className="card palette-card" onClick={(event) => event.stopPropagation()}>
            <p className="eyebrow">AI Command Center</p>
            <h3>Ask the control tower</h3>
            <div className="chips">
              {COMMAND_EXAMPLES.map((item) => (
                <button
                  key={item}
                  className="chip"
                  type="button"
                  onClick={() => {
                    sessionStorage.setItem("reroute.command", item);
                    go("command");
                  }}
                >
                  {item}
                </button>
              ))}
            </div>
            <button className="btn primary" type="button" onClick={() => go("command")}>
              Open command center
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

function SettingsPage({ user }: { user: AuthUser }) {
  return (
    <>
      <div className="page-head">
        <div>
          <h1>Settings</h1>
          <p className="sub">Authentication remains configurable. Judging uses AUTH_REQUIRED=false so this desk opens without a login wall.</p>
        </div>
      </div>
      <div className="card">
        <div className="metric-row"><span>Organization</span><strong>{user.org_name}</strong></div>
        <div className="metric-row"><span>Plan</span><strong>{user.plan}</strong></div>
        <div className="metric-row"><span>Role</span><strong>{user.role}</strong></div>
        <div className="metric-row"><span>Signed in as</span><strong>{user.email}</strong></div>
      </div>
    </>
  );
}

function LoginPage({
  theme,
  onToggleTheme,
  hint,
  onAuthed,
}: {
  theme: Theme;
  onToggleTheme: () => void;
  hint: string;
  onAuthed: (user: AuthUser) => void;
}) {
  const [email, setEmail] = useState("coordinator@reroute.ai");
  const [password, setPassword] = useState("RerouteDemo!2026");
  const [error, setError] = useState(hint);
  const [busy, setBusy] = useState(false);
  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const result = await login(email, password);
      setToken(result.access_token);
      onAuthed(result.user);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };
  return (
    <div className="login-shell">
      <div className="login-theme-controls">
        <ThemeToggle theme={theme} onToggle={onToggleTheme} />
      </div>
      <form className="card login-card" onSubmit={submit}>
        <BrandLogo />
        <h1>Control Tower</h1>
        <p className="sub">Helios Brands disruption desk. Judges can continue as the control-tower lead without a password.</p>
        {error && <p className="error">{error}</p>}
        <label>Email</label>
        <input value={email} onChange={(event) => setEmail(event.target.value)} autoComplete="username" />
        <label>Password</label>
        <input type="password" value={password} onChange={(event) => setPassword(event.target.value)} autoComplete="current-password" />
        <button className="btn primary" disabled={busy} type="submit">
          {busy ? "Signing in…" : "Sign in"}
        </button>
        <button
          className="btn ghost"
          type="button"
          disabled={busy}
          onClick={async () => {
            setBusy(true);
            setError("");
            try {
              setToken(null);
              onAuthed(await getMe());
            } catch (err) {
              setError((err as Error).message || "Sign-in required in this environment.");
            } finally {
              setBusy(false);
            }
          }}
        >
          Continue as control-tower lead
        </button>
        <p className="sub" style={{ marginTop: 16, marginBottom: 0 }}>
          Demo roles: <code>admin@</code>, <code>coordinator@</code>, <code>analyst@</code>, <code>viewer@reroute.ai</code>
          <br />
          Password: <code>RerouteDemo!2026</code>
        </p>
      </form>
    </div>
  );
}
