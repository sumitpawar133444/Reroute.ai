import type { Theme } from "../lib/theme";

type ThemeToggleProps = {
  theme: Theme;
  onToggle: () => void;
  className?: string;
  compact?: boolean;
};

export function ThemeToggle({ theme, onToggle, className = "", compact = false }: ThemeToggleProps) {
  const next = theme === "dark" ? "light" : "dark";
  const label = `Switch to ${next} mode`;

  return (
    <button
      className={`theme-toggle ${compact ? "compact" : ""} ${className}`.trim()}
      type="button"
      role="switch"
      aria-checked={theme === "light"}
      aria-label={label}
      title={label}
      onClick={onToggle}
    >
      <span className="theme-toggle-icon" aria-hidden="true">{theme === "dark" ? "☼" : "☾"}</span>
      {!compact && <span>{theme === "dark" ? "Light mode" : "Dark mode"}</span>}
    </button>
  );
}
