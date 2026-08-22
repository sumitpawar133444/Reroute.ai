import { useState } from "react";
import { POWER_BI_EMBED_URL, POWER_BI_REPORT_TITLE } from "../lib/powerbi";
import { PowerBiEmbed } from "../ui/PowerBiEmbed";

export function AnalyticsPage() {
  const [copied, setCopied] = useState(false);

  const copyLink = async () => {
    try {
      await navigator.clipboard.writeText(POWER_BI_EMBED_URL);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2500);
    } catch {
      setCopied(false);
    }
  };

  return (
    <div className="analytics-shell">
      <div className="page-head">
        <div>
          <p className="eyebrow">Power BI · Helios Brands</p>
          <h1>{POWER_BI_REPORT_TITLE}</h1>
          <p className="sub">
            Executive, incident, network, shipment, inventory, and audit views published from the Helios semantic model.
            Live engine actions still run in this control tower.
          </p>
        </div>
        <div className="actions" style={{ marginTop: 0 }}>
          <button className="btn ghost" type="button" onClick={copyLink}>
            {copied ? "Link copied" : "Copy share link"}
          </button>
          <a className="btn primary" href={POWER_BI_EMBED_URL} target="_blank" rel="noreferrer">
            Open in Power BI
          </a>
        </div>
      </div>
      <div className="analytics-frame">
        <PowerBiEmbed />
      </div>
    </div>
  );
}
