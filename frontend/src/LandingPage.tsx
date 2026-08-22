import { useEffect, useMemo, useState, type CSSProperties } from "react";
import { POWER_BI_EMBED_URL } from "./lib/powerbi";
import type { Theme } from "./lib/theme";
import { BrandLogo } from "./ui/BrandLogo";
import { PowerBiEmbed } from "./ui/PowerBiEmbed";
import { ThemeToggle } from "./ui/ThemeToggle";
import "./landing.css";

type LandingPageProps = {
  theme: Theme;
  onToggleTheme: () => void;
  onOpenApp: () => void;
  onOpenSimulation: () => void;
  onOpenAnalytics: () => void;
};

type IconName = "pulse" | "route" | "shield" | "layers" | "arrow";

const VIDEO_MP4 = import.meta.env.VITE_HERO_VIDEO_MP4 as string | undefined;
const VIDEO_WEBM = import.meta.env.VITE_HERO_VIDEO_WEBM as string | undefined;
const VIDEO_POSTER = import.meta.env.VITE_HERO_VIDEO_POSTER as string | undefined;

const navItems = [
  { label: "Platform", href: "#platform" },
  { label: "How it works", href: "#flow" },
  { label: "Network", href: "#network" },
  { label: "Analytics", href: "#analytics" },
];

const challenges = [
  {
    index: "01",
    title: "Signals arrive late",
    body: "Port closures, carrier delays, and weather alerts live in different places until someone has time to connect the dots.",
    accent: "coral",
  },
  {
    index: "02",
    title: "Impact stays invisible",
    body: "A single disruption can ripple through shipments, orders, inventory, customers, and SLA commitments.",
    accent: "mint",
  },
  {
    index: "03",
    title: "Reroutes carry risk",
    body: "The fastest alternative is not always feasible. Capacity, hazmat, budget, and approval rules still matter.",
    accent: "lime",
  },
];

const flow = [
  { number: "01", title: "Detect", body: "Turn an event into a precise operational signal." },
  { number: "02", title: "Assess", body: "Measure exposure across the network in seconds." },
  { number: "03", title: "Reroute", body: "Compare constrained Air, Sea, Rail, and Road options." },
  { number: "04", title: "Approve", body: "Keep people in control of costly or risky moves." },
  { number: "05", title: "Execute", body: "Apply the plan and preserve the decision trail." },
];

const capabilities = [
  {
    icon: "pulse" as IconName,
    eyebrow: "Impact intelligence",
    title: "See the ripple before it becomes a crisis.",
    body: "Reroute connects the event to the shipments, orders, customers, routes, inventory, and revenue it can affect.",
  },
  {
    icon: "route" as IconName,
    eyebrow: "Constrained optimization",
    title: "Every recommendation has a reason.",
    body: "Feasible alternatives are ranked only after capacity, SLA, hazmat, closed-node, and budget checks.",
  },
  {
    icon: "shield" as IconName,
    eyebrow: "Human control",
    title: "Automation with a deliberate pause.",
    body: "High-cost and high-risk decisions stop in an approval queue before anything is executed.",
  },
  {
    icon: "layers" as IconName,
    eyebrow: "Audit-ready execution",
    title: "Make every action explainable.",
    body: "From ingest to reroute, the control tower keeps a timeline of facts, decisions, and outcomes.",
  },
];

function Icon({ name }: { name: IconName }) {
  const paths: Record<IconName, JSX.Element> = {
    pulse: (
      <>
        <path d="M3 12h4l2-7 4 14 2-7h6" />
        <circle cx="20" cy="12" r="1.5" />
      </>
    ),
    route: (
      <>
        <circle cx="6" cy="6" r="2.5" />
        <circle cx="18" cy="18" r="2.5" />
        <path d="M8 7.5c3 0 2 5 5 5h1c3 0 2 4 4 4" />
      </>
    ),
    shield: (
      <>
        <path d="M12 3 20 6v5c0 5-3.3 8.6-8 10-4.7-1.4-8-5-8-10V6l8-3Z" />
        <path d="m8.5 12 2.2 2.2 4.8-5" />
      </>
    ),
    layers: (
      <>
        <path d="m12 3 8 4-8 4-8-4 8-4Z" />
        <path d="m4 12 8 4 8-4M4 17l8 4 8-4" />
      </>
    ),
    arrow: <path d="M5 12h13m-5-5 5 5-5 5" />,
  };

  return (
    <svg aria-hidden="true" className="landing-icon" viewBox="0 0 24 24" fill="none">
      {paths[name]}
    </svg>
  );
}

function useReducedMotion() {
  const [reduced, setReduced] = useState(false);

  useEffect(() => {
    const mediaQuery = window.matchMedia("(prefers-reduced-motion: reduce)");
    const update = () => setReduced(mediaQuery.matches);
    update();
    mediaQuery.addEventListener("change", update);
    return () => mediaQuery.removeEventListener("change", update);
  }, []);

  return reduced;
}

function HeroMedia() {
  const reducedMotion = useReducedMotion();
  const [videoFailed, setVideoFailed] = useState(false);
  const hasVideo = Boolean((VIDEO_MP4 || VIDEO_WEBM) && !reducedMotion && !videoFailed);
  const posterStyle = useMemo(
    () => (VIDEO_POSTER ? ({ "--hero-poster": `url(${VIDEO_POSTER})` } as CSSProperties) : undefined),
    [],
  );

  return (
    <div className={`landing-hero-media ${hasVideo ? "has-video" : "is-poster"}`} style={posterStyle} aria-hidden="true">
      {hasVideo && (
        <video
          className="landing-hero-video"
          autoPlay
          muted
          loop
          playsInline
          poster={VIDEO_POSTER}
          onError={() => setVideoFailed(true)}
        >
          {VIDEO_WEBM && <source src={VIDEO_WEBM} type="video/webm" />}
          {VIDEO_MP4 && <source src={VIDEO_MP4} type="video/mp4" />}
        </video>
      )}
      <div className="landing-hero-light" />
      <div className="landing-hero-grid" />
      <div className="landing-hero-overlay" />
    </div>
  );
}

export function LandingPage({
  theme,
  onToggleTheme,
  onOpenApp,
  onOpenSimulation,
  onOpenAnalytics,
}: LandingPageProps) {
  const [menuOpen, setMenuOpen] = useState(false);

  return (
    <div className="landing-page">
      <header className="landing-nav-wrap">
        <div className="landing-container landing-nav">
          <a className="landing-wordmark" href="#top" onClick={() => setMenuOpen(false)}>
            <BrandLogo />
          </a>
          <button
            className="landing-menu-toggle"
            type="button"
            aria-label="Toggle navigation"
            aria-expanded={menuOpen}
            aria-controls="landing-menu"
            onClick={() => setMenuOpen((open) => !open)}
          >
            <span />
            <span />
          </button>
          <nav id="landing-menu" className={`landing-menu ${menuOpen ? "is-open" : ""}`} aria-label="Primary navigation">
            <div className="landing-menu-links">
              {navItems.map((item) => (
                <a key={item.href} href={item.href} onClick={() => setMenuOpen(false)}>
                  {item.label}
                </a>
              ))}
            </div>
            <div className="landing-menu-actions">
              <ThemeToggle theme={theme} onToggle={onToggleTheme} className="landing-theme-toggle" />
              <button className="landing-text-button" type="button" onClick={onOpenApp}>
                Sign in
              </button>
              <button className="landing-small-button" type="button" onClick={onOpenApp}>
                Open control tower <Icon name="arrow" />
              </button>
            </div>
          </nav>
        </div>
      </header>

      <main>
        <section className="landing-hero" id="top">
          <HeroMedia />
          <div className="landing-container landing-hero-content">
            <div className="landing-eyebrow landing-eyebrow-light">
              <span className="landing-status-dot" />
              Supply chain control tower / 01
            </div>
            <h1>
              Disruption is a signal.
              <em>Not a stop.</em>
            </h1>
            <p className="landing-hero-copy">
              Reroute sees the impact, finds the safest way around it, and keeps people in control of the move.
            </p>
            <div className="landing-actions">
              <button className="landing-button landing-button-lime" type="button" onClick={onOpenSimulation}>
                Run a live simulation <Icon name="arrow" />
              </button>
              <button className="landing-button landing-button-outline" type="button" onClick={onOpenApp}>
                Explore the tower
              </button>
            </div>
            <div className="landing-hero-meta">
              <span>Detect earlier</span>
              <span>Decide with facts</span>
              <span>Act with confidence</span>
            </div>
          </div>
          <div className="landing-hero-edge landing-container" aria-hidden="true">
            <span>Asia / Singapore / Middle East + Europe</span>
            <span>Scroll to move forward ↓</span>
          </div>
        </section>

        <section className="landing-section landing-challenge" id="platform">
          <div className="landing-container">
            <div className="landing-section-intro">
              <div className="landing-eyebrow">The operating gap / 02</div>
              <h2>The network moves faster than the tools watching it.</h2>
              <p>
                When a port closes or a carrier slips, the cost is not the delay itself. It is the time lost finding the shape of the problem.
              </p>
            </div>
            <div className="landing-challenge-grid">
              {challenges.map((challenge) => (
                <article className={`landing-challenge-card is-${challenge.accent}`} key={challenge.index}>
                  <span className="landing-card-index">{challenge.index}</span>
                  <div className="landing-card-orbit" aria-hidden="true" />
                  <h3>{challenge.title}</h3>
                  <p>{challenge.body}</p>
                  <span className="landing-card-line" aria-hidden="true" />
                </article>
              ))}
            </div>
          </div>
        </section>

        <section className="landing-section landing-statement">
          <div className="landing-container landing-statement-inner">
            <div className="landing-eyebrow">The Reroute idea / 03</div>
            <p>
              A supply chain should not need a war room to answer one simple question:
              <strong> what is the safest next move?</strong>
            </p>
            <div className="landing-statement-mark" aria-hidden="true">↗</div>
          </div>
        </section>

        <section className="landing-section landing-flow-section" id="flow">
          <div className="landing-container">
            <div className="landing-section-intro landing-section-intro-wide">
              <div className="landing-eyebrow">From event to action / 04</div>
              <h2>One clear path through the noise.</h2>
              <p>Every recommendation starts with the same sequence of facts. Nothing skips the constraints.</p>
            </div>
            <div className="landing-flow-track">
              {flow.map((item, index) => (
                <article className="landing-flow-step" key={item.number} style={{ "--step": index } as CSSProperties}>
                  <div className="landing-flow-number">{item.number}</div>
                  <div className="landing-flow-connector" aria-hidden="true" />
                  <h3>{item.title}</h3>
                  <p>{item.body}</p>
                </article>
              ))}
            </div>
          </div>
        </section>

        <section className="landing-section landing-capabilities">
          <div className="landing-container">
            <div className="landing-section-intro landing-section-intro-dark">
              <div className="landing-eyebrow">Inside the tower / 05</div>
              <h2>Operational clarity, built into the decision.</h2>
            </div>
            <div className="landing-capability-layout">
              <div className="landing-capability-list">
                {capabilities.map((capability, index) => (
                  <article className="landing-capability" key={capability.title}>
                    <div className="landing-capability-icon"><Icon name={capability.icon} /></div>
                    <div>
                      <div className="landing-capability-eyebrow">{String(index + 1).padStart(2, "0")} / {capability.eyebrow}</div>
                      <h3>{capability.title}</h3>
                      <p>{capability.body}</p>
                    </div>
                  </article>
                ))}
              </div>
              <div className="landing-console" aria-label="Illustration of the Reroute control tower">
                <div className="landing-console-topbar">
                  <span><i /> LIVE NETWORK</span>
                  <span>INC-0001 / SINGAPORE</span>
                </div>
                <div className="landing-console-heading">
                  <span>Singapore port closure</span>
                  <strong>CRITICAL</strong>
                </div>
                <div className="landing-console-metrics">
                  <div><small>SHIPMENTS AT RISK</small><strong>18</strong></div>
                  <div><small>REVENUE EXPOSURE</small><strong>$125K</strong></div>
                  <div><small>APPROVAL GATE</small><strong>ON</strong></div>
                </div>
                <div className="landing-console-map" aria-hidden="true">
                  <span className="landing-map-route route-one" />
                  <span className="landing-map-route route-two" />
                  <span className="landing-map-route route-three" />
                  <span className="landing-map-node node-singapore">SG</span>
                  <span className="landing-map-node node-dubai">DXB</span>
                  <span className="landing-map-node node-rotterdam">RTM</span>
                  <span className="landing-map-node node-frankfurt">FRA</span>
                  <span className="landing-map-pulse" />
                </div>
                <div className="landing-console-footer">
                  <span><i className="is-lime" />AIR selected</span>
                  <span><i className="is-coral" />SEA blocked</span>
                  <span><i className="is-gold" />Approval required</span>
                </div>
              </div>
            </div>
          </div>
        </section>

        <section className="landing-section landing-network" id="network">
          <div className="landing-container landing-network-grid">
            <div className="landing-network-copy">
              <div className="landing-eyebrow">A wider view / 06</div>
              <h2>Designed for the corridor you actually run.</h2>
              <p>
                From Asia through Singapore to the Middle East and Europe, Reroute gives the whole network one operational language.
              </p>
              <div className="landing-network-stats">
                <div><strong>7</strong><span>network hubs</span></div>
                <div><strong>4</strong><span>transport modes</span></div>
                <div><strong>1</strong><span>decision trail</span></div>
              </div>
            </div>
            <div className="landing-network-board" aria-label="Illustrated supply chain network">
              <div className="landing-network-board-label">LIVE CORRIDOR / 06:42 UTC</div>
              <div className="network-line line-a" />
              <div className="network-line line-b" />
              <div className="network-line line-c" />
              <div className="network-line line-d" />
              <div className="network-node network-node-sg"><span />Singapore</div>
              <div className="network-node network-node-sh"><span />Shanghai</div>
              <div className="network-node network-node-mu"><span />Mumbai</div>
              <div className="network-node network-node-dx"><span />Dubai</div>
              <div className="network-node network-node-ro"><span />Rotterdam</div>
              <div className="network-node network-node-fr"><span />Frankfurt</div>
              <div className="network-board-note"><span>↗</span> rerouting around disruption</div>
            </div>
          </div>
        </section>

        <section className="landing-section landing-analytics" id="analytics">
          <div className="landing-container">
            <div className="landing-section-intro landing-section-intro-dark">
              <div className="landing-eyebrow">Helios Brands / 07</div>
              <h2>The published control tower, live in Power BI.</h2>
              <p>
                Executive, incident, network, shipment, inventory, and audit pages from the Helios semantic model.
                Open the same report inside the product, or share the published link.
              </p>
            </div>
            <div className="landing-analytics-actions">
              <button className="landing-button landing-button-lime" type="button" onClick={onOpenAnalytics}>
                Open in the control tower <Icon name="arrow" />
              </button>
              <a className="landing-button landing-button-outline" href={POWER_BI_EMBED_URL} target="_blank" rel="noreferrer">
                Open in Power BI
              </a>
            </div>
            <div className="landing-analytics-frame">
              <PowerBiEmbed />
            </div>
          </div>
        </section>

        <section className="landing-section landing-final-cta">
          <div className="landing-container landing-final-cta-inner">
            <div className="landing-eyebrow">Your next move / 08</div>
            <h2>When the network changes, move with it.</h2>
            <p>Open the control tower and run the Singapore disruption scenario in the live demo.</p>
            <div className="landing-actions">
              <button className="landing-button landing-button-dark" type="button" onClick={onOpenSimulation}>
                Run the simulation <Icon name="arrow" />
              </button>
              <button className="landing-button landing-button-quiet" type="button" onClick={onOpenApp}>
                Enter the control tower
              </button>
            </div>
          </div>
        </section>
      </main>

      <footer className="landing-footer">
        <div className="landing-container landing-footer-grid">
          <div>
            <a className="landing-wordmark landing-wordmark-dark" href="#top">
              <span className="landing-wordmark-mark">↗</span>
              REROUTE<span>.AI</span>
            </a>
            <p className="landing-footer-tagline">The operational layer for a world in motion.</p>
          </div>
          <div className="landing-footer-links">
            <div><span>Explore</span><a href="#platform">Platform</a><a href="#flow">How it works</a><a href="#network">Network</a><a href="#analytics">Analytics</a></div>
            <div><span>Access</span><button type="button" onClick={onOpenApp}>Control tower</button><button type="button" onClick={onOpenSimulation}>Run simulation</button></div>
            <div><span>Contact</span><a href="mailto:hello@reroute.ai">hello@reroute.ai</a><a href="#top">Back to top ↑</a></div>
          </div>
        </div>
        <div className="landing-container landing-footer-bottom">
          <span>© 2026 Reroute.ai / Helios Brands sandbox</span>
          <span>Built for safer decisions in motion.</span>
        </div>
      </footer>
    </div>
  );
}
