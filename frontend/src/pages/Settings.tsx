import type { AuthUser } from "../api";
import { canApprove, canOperate } from "../api";
import { canSwitchWorkspace, roleSummary } from "../lib/access";
import type { Theme } from "../lib/theme";
import { Card } from "../ui/primitives";
import { ThemeToggle } from "../ui/ThemeToggle";

export function SettingsPage({
  user,
  theme,
  executive,
  unread,
  onToggleTheme,
  onWorkspaceChange,
  onOpenAlerts,
  onLogout,
  onSwitchUser,
}: {
  user: AuthUser;
  theme: Theme;
  executive: boolean;
  unread: number;
  onToggleTheme: () => void;
  onWorkspaceChange: (executive: boolean) => void;
  onOpenAlerts: () => void;
  onLogout: () => void;
  onSwitchUser: () => void;
}) {
  const switchable = canSwitchWorkspace(user.role);

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Settings</h1>
          <p className="sub">Account, appearance, and workspace for {user.name}. Role permissions are enforced in the UI and on the API.</p>
        </div>
      </div>
      <div className="grid-2">
        <Card title="Account" eyebrow={user.org_name}>
          <div className="metric-row"><span>Signed in as</span><strong>{user.email}</strong></div>
          <div className="metric-row"><span>Role</span><strong>{user.role}</strong></div>
          <div className="metric-row"><span>Plan</span><strong>{user.plan}</strong></div>
          <p className="sub">{roleSummary(user.role)}</p>
          <div className="actions">
            <button className="btn primary" type="button" onClick={onLogout}>
              Log out
            </button>
            <button className="btn ghost" type="button" onClick={onSwitchUser}>
              Switch user
            </button>
          </div>
        </Card>
        <Card title="Appearance">
          <div className="metric-row"><span>Theme</span><ThemeToggle theme={theme} onToggle={onToggleTheme} /></div>
          <p className="sub">Theme is stored in this browser only.</p>
        </Card>
      </div>
      <div className="grid-2">
        <Card title="Workspace" eyebrow={switchable ? "Assigned to this user" : "Fixed for this role"}>
          <div className="workspace-switch" role="group" aria-label="Workspace">
            <button
              className={`icon-btn ${!executive ? "active" : ""}`}
              type="button"
              disabled={!switchable}
              onClick={() => onWorkspaceChange(false)}
            >
              Control tower
            </button>
            <button
              className={`icon-btn ${executive ? "active" : ""}`}
              type="button"
              disabled={!switchable}
              onClick={() => onWorkspaceChange(true)}
            >
              Executive
            </button>
          </div>
          <p className="sub">
            {switchable
              ? "Admins default to executive summary. Coordinators default to the operational desk. Your last choice is remembered on this device."
              : user.role === "VIEWER"
                ? "Viewers open the executive summary. Operational AI and approval pages are hidden."
                : "Analysts stay on the operational control tower."}
          </p>
        </Card>
        <Card title="Notifications">
          <div className="metric-row"><span>Unread alerts</span><strong>{unread}</strong></div>
          <p className="sub">Alerts are organization notices (incidents, approvals, connectors). They are not a second inbox.</p>
          <div className="actions">
            <button className="btn ghost" type="button" onClick={onOpenAlerts}>
              Open alerts
            </button>
          </div>
        </Card>
      </div>
      <Card title="Access on this desk">
        <div className="metric-row"><span>Run simulations</span><strong>{canOperate(user.role) ? "Allowed" : "Hidden"}</strong></div>
        <div className="metric-row"><span>Approve HITL plans</span><strong>{canApprove(user.role) ? "Allowed" : "Hidden"}</strong></div>
        <div className="metric-row"><span>Edit policies</span><strong>{user.role === "ADMIN" ? "Allowed" : "Hidden"}</strong></div>
        <p className="sub">The API still re-checks these gates. Exactly $50,000 extra cost does not require cost-based approval; more than $50,000 or HIGH/CRITICAL risk does.</p>
      </Card>
    </>
  );
}
