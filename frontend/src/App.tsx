import { FormEvent, useEffect, useRef, useState } from "react";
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
import {
  canAccessView,
  canSwitchWorkspace,
  navForRole,
  readWorkspacePreference,
  writeWorkspacePreference,
} from "./lib/access";
import { CORRIDOR_LAYOUT } from "./lib/health";
import { applyTheme, getStoredTheme, nextTheme, type Theme } from "./lib/theme";
import { AlertsPage } from "./pages/Alerts";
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
import { SettingsPage } from "./pages/Settings";
import { ShipmentsPage } from "./pages/Shipments";
import { SimulationPage } from "./pages/Simulation";
import { BrandLogo } from "./ui/BrandLogo";
import { ThemeToggle } from "./ui/ThemeToggle";
import "./styles.css";
import type { View } from "./types";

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

function latestHeartbeat(connectors: Connector[]) {
  const stamps = connectors
    .map((row) => row.last_heartbeat)
    .filter((value): value is string => Boolean(value))
    .sort();
  return stamps.at(-1) || null;
}

function initials(name: string) {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  return ((parts[0]?.[0] || "") + (parts[1]?.[0] || parts[0]?.[1] || "")).toUpperCase() || "?";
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
  const [focusLocation, setFocusLocation] = useState("");
  const [accountOpen, setAccountOpen] = useState(false);
  const accountRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    getMe()
      .then(setUser)
      .catch(() => {
        setToken(null);
      })
      .finally(() => setReady(true));
  }, []);

  useEffect(() => {
    if (!user) return;
    setExecutive(readWorkspacePreference(user.user_id, user.role));
    const requested = viewFromSearch(window.location.search);
    const next = canAccessView(user.role, requested) ? requested : "overview";
    setView(next);
    setSelectedId(null);
    const url = new URL(window.location.href);
    url.searchParams.set("view", next);
    url.searchParams.delete("auth");
    window.history.replaceState({}, "", `${url.pathname}?${url.searchParams.toString()}`);
  }, [user]);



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
        if (user && canAccessView(user.role, "command")) setPalette(true);
      }
      if (event.key === "Escape") {
        setPalette(false);
        setAccountOpen(false);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [user]);

  useEffect(() => {
    if (!accountOpen) return;
    const onPointer = (event: MouseEvent) => {
      if (!accountRef.current?.contains(event.target as Node)) setAccountOpen(false);
    };
    window.addEventListener("mousedown", onPointer);
    return () => window.removeEventListener("mousedown", onPointer);
  }, [accountOpen]);

  const showToast = (message: string, ok = false) => {
    setToast(message);
    setToastOk(ok);
    window.setTimeout(() => setToast(""), 4000);
  };

  const go = (next: View) => {
    if (user && !canAccessView(user.role, next)) {
      showToast("Your role cannot open that page.");
      return;
    }
    setSelectedId(null);
    setView(next);
    setPalette(false);
    setAccountOpen(false);
    const url = new URL(window.location.href);
    url.searchParams.set("view", next);
    url.searchParams.delete("auth");
    window.history.replaceState({}, "", `${url.pathname}?${url.searchParams.toString()}`);
  };

  const applyWorkspace = (next: boolean) => {
    if (!user) return;
    if (!canSwitchWorkspace(user.role)) return;
    setExecutive(next);
    writeWorkspacePreference(user.user_id, next);
    go("overview");
  };

  const openIncident = (id: string) => {
    if (user && !canAccessView(user.role, "incidents")) {
      showToast("Your role cannot open incidents.");
      return;
    }
    setView("incidents");
    setSelectedId(id);
    setPalette(false);
    const url = new URL(window.location.href);
    url.searchParams.set("view", "incidents");
    url.searchParams.delete("auth");
    window.history.replaceState({}, "", `${url.pathname}?${url.searchParams.toString()}`);
  };

  const switchUser = () => {
    setAccountOpen(false);
    setToken(null);
    setUser(null);
    setSelectedId(null);
    setDashboard(null);
  };

  const logout = () => {
    switchUser();
    onLeave();
  };

  const afterDecision = (next: View) => {
    setSelectedId(null);
    go(canAccessView(user?.role || "", next) ? next : "incidents");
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

  const lastSync = dashboard?.last_sync || latestHeartbeat(connectors);
  const health = dashboard?.network_health_pct ?? null;
  const nav = navForRole(user.role);
  const switchable = canSwitchWorkspace(user.role);
  const showCommand = canAccessView(user.role, "command");

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand-lockup">
          <BrandLogo variant="compact" />
          <div className="brand-sub">AI Supply Chain Control Tower</div>
        </div>
        <div className="top-right">
          <span className="live-dot" title="Live engine state">Live</span>
          <span className="top-meta">Synced {lastSync ? relative(lastSync) : "just now"}</span>
          <button className="icon-btn" type="button" onClick={() => go("alerts")} title="Open alerts">
            Alerts{unread ? ` ${unread}` : ""}
          </button>
          {showCommand && (
            <button className="kbd" type="button" onClick={() => setPalette(true)} title="Open AI Command Center">
              ⌘ K
            </button>
          )}
          <ThemeToggle theme={theme} onToggle={onToggleTheme} compact />
          <div className="account-menu" ref={accountRef}>
            <button
              className="account-trigger"
              type="button"
              aria-haspopup="menu"
              aria-expanded={accountOpen}
              onClick={() => setAccountOpen((open) => !open)}
            >
              <span className="account-avatar" aria-hidden="true">{initials(user.name)}</span>
              <span className="account-copy">
                <strong>{user.name}</strong>
                <span>{user.role}</span>
              </span>
            </button>
            {accountOpen && (
              <div className="account-dropdown" role="menu">
                <div className="account-meta">{user.email}<br />{user.org_name}</div>
                <button type="button" role="menuitem" onClick={() => { setAccountOpen(false); go("settings"); }}>
                  Settings
                </button>
                <button type="button" role="menuitem" onClick={logout}>
                  Log out
                </button>
              </div>
            )}
          </div>
        </div>
      </header>
      <nav className="nav" aria-label="Primary">
        {nav.map((group) => (
          <div key={group.group}>
            <div className="nav-group">{group.group}</div>
            {group.items.map((item) => {
              const active = item.id === view || (item.id === "incidents" && Boolean(selectedId));
              return (
                <button
                  key={item.id}
                  className={active ? "active" : ""}
                  aria-current={active ? "page" : undefined}
                  onClick={() => go(item.id)}
                >
                  {item.label}
                </button>
              );
            })}
          </div>
        ))}
        <div className="user-chip">
          <strong>{user.name}</strong>
          <span>{user.role} · {user.org_name}</span>
          {switchable && (
            <button className="btn ghost" type="button" onClick={() => applyWorkspace(!executive)}>
              {executive ? "Open control tower" : "Open executive view"}
            </button>
          )}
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
          <label className="status-field">
            Network
            <select
              value={focusLocation}
              aria-label="Network location"
              onChange={(event) => {
                const next = event.target.value;
                setFocusLocation(next);
                if (next) go("network");
              }}
            >
              <option value="">Asia → Singapore → Europe</option>
              {CORRIDOR_LAYOUT.map((node) => (
                <option key={node.location} value={node.location}>
                  {node.location}
                </option>
              ))}
            </select>
          </label>
          <span>
            Last synchronized: <strong>{lastSync ? relative(lastSync) : "just now"}</strong>
          </span>
          <span>
            Network health: <strong>{health === null ? "—" : `${health}%`}</strong>
          </span>
          <span>
            Events processed: <strong>{dashboard?.events_processed ?? "—"}</strong>
          </span>
        </div>

        {toast && <div className={`toast ${toastOk ? "ok" : ""}`}>{toast}</div>}

        <div className="page-body">
          {selectedId ? (
            <IncidentWorkspace
              id={selectedId}
              role={user.role}
              canDecide={canApprove(user.role)}
              onBack={() => {
              setSelectedId(null);
              navigate("/controltower/incidents");

            }}

              onApprove={async (id) => {
                await handleApprove(id);
                afterDecision("execution");
              }}
              onReject={async (id) => {
                await handleReject(id);
                afterDecision("incidents");
              }}
              onError={showToast}
            />
          ) : view === "overview" ? (
            <OverviewPage
              executive={executive}
              canSwitchWorkspace={switchable}
              onWorkspaceChange={applyWorkspace}
              onOpen={openIncident}
              onNavigate={go}
            />
          ) : view === "analytics" ? (
            <AnalyticsPage />
          ) : view === "alerts" ? (
            <AlertsPage onOpen={openIncident} onUnreadChange={setUnread} />
          ) : view === "incidents" ? (
            <IncidentsPage onOpen={setSelectedId} />
          ) : view === "shipments" ? (
            <ShipmentsPage onOpenIncident={openIncident} />
          ) : view === "network" ? (
            <NetworkPage onOpen={openIncident} focusLocation={focusLocation} />
          ) : view === "inventory" ? (
            <InventoryPage />
          ) : view === "command" ? (
            <CommandPage onOpen={openIncident} onNavigate={go} />
          ) : view === "recommendations" ? (
            <RecommendationsPage onOpen={openIncident} />
          ) : view === "simulate" ? (
            <SimulationPage role={user.role} onOpen={openIncident} onError={showToast} />
          ) : view === "approvals" ? (
            <ApprovalsPage
              role={user.role}
              onOpen={openIncident}
              onApprove={async (id) => {
                await handleApprove(id);
                afterDecision("execution");
              }}
              onReject={async (id) => {
                await handleReject(id);
                afterDecision("incidents");
              }}
            />
          ) : view === "execution" ? (
            <ExecutionPage onOpen={openIncident} />
          ) : view === "audit" ? (
            <AuditPage />
          ) : view === "integrations" ? (
            <IntegrationsPage />
          ) : view === "policies" ? (
            <PoliciesPage role={user.role} onError={showToast} />
          ) : (
            <SettingsPage
              user={user}
              theme={theme}
              executive={executive}
              unread={unread}
              onToggleTheme={onToggleTheme}
              onWorkspaceChange={applyWorkspace}
              onOpenAlerts={() => go("alerts")}
              onLogout={logout}
              onSwitchUser={switchUser}
            />
          )}
        </div>
        <ChatAssistant />
      </main>
      {palette && showCommand && (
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
        <p className="sub">Helios Brands disruption desk. Sign in with a demo role to see that desk’s pages and permissions.</p>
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
          Roles: <code>admin@</code>, <code>coordinator@</code>, <code>analyst@</code>, <code>viewer@reroute.ai</code>
          <br />
          Password: <code>RerouteDemo!2026</code>
        </p>
      </form>
    </div>
  );
}
