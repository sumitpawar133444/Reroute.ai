type BrandLogoProps = {
  variant?: "full" | "compact";
  className?: string;
};

export function BrandLogo({ variant = "full", className = "" }: BrandLogoProps) {
  return (
    <span className={`brand-logo brand-logo-${variant} ${className}`.trim()} aria-label="reroute.ai">
      <img
        className="brand-logo-mark"
        src="/brand/reroute-logo.png"
        alt=""
        aria-hidden="true"
        width={variant === "compact" ? 34 : 42}
        height={variant === "compact" ? 28 : 34}
      />
      <span className="brand-logo-wordmark">reroute.ai</span>
    </span>
  );
}
