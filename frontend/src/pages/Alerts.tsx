import { useEffect, useState, useCallback } from "react";
import { getNotifications, markNotificationRead, type AppNotification } from "../api";
import { relative, when } from "../lib/format";
import { Badge, EmptyState, ErrorState, Skeleton } from "../ui/primitives";

export function AlertsPage({
  onOpen,
  onUnreadChange,
}: {
  onOpen: (id: string) => void;
  onUnreadChange: (count: number) => void;
}) {
  const [rows, setRows] = useState<AppNotification[]>([]);
  const [error, setError] = useState("");
  const [ready, setReady] = useState(false);
  const [busy, setBusy] = useState(false);
  const [unreadOnly, setUnreadOnly] = useState(false);

  const load = useCallback(async () => {
    try {
      const list = await getNotifications({ unread_only: unreadOnly });
      setRows(list);
      if (!unreadOnly) {
        onUnreadChange(list.filter((row) => !row.read).length);
      }
      setError("");
    } catch (err: unknown) {
      setError((err as Error).message);
    } finally {
      setReady(true);
    }
  }, [unreadOnly, onUnreadChange]);

  useEffect(() => {
    load();
  }, [load]);

  const unread = rows.filter((row) => !row.read);

  const markOne = async (row: AppNotification) => {
    if (row.read) {
      if (row.incident_id) onOpen(row.incident_id);
      return;
    }
    try {
      const updated = await markNotificationRead(row.notification_id);
      setRows((current) => current.map((item) => (item.notification_id === updated.notification_id ? updated : item)));
      onUnreadChange(Math.max(0, unread.length - 1));
      if (row.incident_id) onOpen(row.incident_id);
    } catch (err) {
      setError((err as Error).message);
    }
  };

  const markAll = async () => {
    setBusy(true);
    try {
      const next = await Promise.all(
        unread.map((row) => markNotificationRead(row.notification_id)),
      );
      const byId = new Map(next.map((row) => [row.notification_id, row]));
      setRows((current) => current.map((row) => byId.get(row.notification_id) || row));
      onUnreadChange(0);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  if (!ready) return <Skeleton rows={5} />;
  if (error && !rows.length) return <ErrorState title="Unable to load alerts" reason={error} onRetry={load} />;

  return (
    <>
      <div className="page-head">
        <div>
          <p className="eyebrow">Notifications</p>
          <h1>Alerts</h1>
          <p className="sub">Incident, approval, and connector notices for this organization. Unread items stay in the header count.</p>
        </div>
        <div style={{ display: "flex", gap: "8px", alignItems: "center" }}>
          <label style={{ display: "flex", alignItems: "center", gap: "4px", cursor: "pointer" }}>
            <input
              type="checkbox"
              checked={unreadOnly}
              onChange={(e) => setUnreadOnly(e.target.checked)}
            />
            <span>Unread only</span>
          </label>
          {unread.length > 0 && !unreadOnly && (
            <button className="btn ghost" type="button" disabled={busy} onClick={markAll}>
              Mark {unread.length} read
            </button>
          )}
        </div>
      </div>
      {error && <ErrorState title="Alert update failed" reason={error} onRetry={load} />}
      {!rows.length && (
        <EmptyState
          title="No alerts yet"
          items={["Run a simulation to generate incident notices", "Approvals and connector heartbeats also land here"]}
        />
      )}
      <div className="risk-list">
        {rows.map((row) => (
          <button key={row.notification_id} className={`risk-row ${row.read ? "" : "unread"}`} type="button" onClick={() => markOne(row)}>
            <div>
              <div className="risk-row-head">
                <Badge value={row.kind} />
                {!row.read && <span className="unread-dot">Unread</span>}
              </div>
              <strong>{row.title}</strong>
              <p className="sub">{row.body}</p>
            </div>
            <div className="risk-row-meta">
              <span>{relative(row.created_at)}</span>
              <span className="sub">{when(row.created_at)}</span>
              {row.incident_id ? <span className="sub">{row.incident_id}</span> : null}
            </div>
          </button>
        ))}
      </div>
    </>
  );
}
