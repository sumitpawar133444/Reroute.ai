import type { ReactNode } from "react";

export function Badge({ value, label }: { value: string; label?: string }) {
  return (
    <span className={`badge ${value}`}>
      <span className="sr-only">{label || value}</span>
      {label || value.replaceAll("_", " ")}
    </span>
  );
}

export function Kpi({
  label,
  value,
  tone,
  hint,
}: {
  label: string;
  value: ReactNode;
  tone?: "danger" | "warn" | "ok" | "ai";
  hint?: string;
}) {
  return (
    <div className={`kpi ${tone || ""}`}>
      <div className="label">{label}</div>
      <div className="value">{value}</div>
      {hint ? <div className="hint">{hint}</div> : null}
    </div>
  );
}

export function Card({
  title,
  eyebrow,
  children,
  actions,
  className,
}: {
  title?: string;
  eyebrow?: string;
  children: ReactNode;
  actions?: ReactNode;
  className?: string;
}) {
  return (
    <section className={`card ${className || ""}`}>
      {(title || eyebrow || actions) && (
        <header className="card-head">
          <div>
            {eyebrow ? <p className="eyebrow">{eyebrow}</p> : null}
            {title ? <h3>{title}</h3> : null}
          </div>
          {actions}
        </header>
      )}
      {children}
    </section>
  );
}

export function EmptyState({ title, items, children }: { title: string; items?: string[]; children?: ReactNode }) {
  return (
    <div className="empty">
      <h3>{title}</h3>
      {items?.length ? (
        <ul>
          {items.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      ) : null}
      {children}
    </div>
  );
}

export function Skeleton({
  rows = 4,
  variant = "cards",
}: {
  rows?: number;
  variant?: "cards" | "lines";
}) {
  return (
    <div className={`skeleton-stack ${variant}`} aria-busy="true" aria-live="polite">
      {Array.from({ length: rows }).map((_, index) => (
        <div className={`skeleton ${variant === "cards" ? "skeleton-block" : "skeleton-line"}`} key={index} />
      ))}
    </div>
  );
}

export function ErrorState({
  title,
  reason,
  fallback,
  onRetry,
}: {
  title: string;
  reason?: string;
  fallback?: string;
  onRetry?: () => void;
}) {
  return (
    <div className="error-state" role="alert">
      <h3>{title}</h3>
      {reason ? <p>Reason: {reason}</p> : null}
      {fallback ? <p>Fallback: {fallback}</p> : null}
      {onRetry ? (
        <button className="btn ghost" type="button" onClick={onRetry}>
          Retry
        </button>
      ) : null}
    </div>
  );
}

export function Drawer({
  title,
  onClose,
  children,
}: {
  title: string;
  onClose: () => void;
  children: ReactNode;
}) {
  return (
    <div className="drawer-backdrop" onClick={onClose} role="presentation">
      <aside
        className="drawer"
        role="dialog"
        aria-modal="true"
        aria-label={title}
        onClick={(event) => event.stopPropagation()}
      >
        <header className="card-head">
          <h3>{title}</h3>
          <button className="btn ghost" type="button" onClick={onClose} aria-label="Close">
            Close
          </button>
        </header>
        {children}
      </aside>
    </div>
  );
}
