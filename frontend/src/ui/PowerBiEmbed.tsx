import { POWER_BI_EMBED_URL, POWER_BI_REPORT_TITLE } from "../lib/powerbi";

export function PowerBiEmbed({ title = POWER_BI_REPORT_TITLE }: { title?: string }) {
  return (
    <iframe
      title={title}
      src={POWER_BI_EMBED_URL}
      allowFullScreen
      loading="lazy"
      referrerPolicy="strict-origin-when-cross-origin"
    />
  );
}
