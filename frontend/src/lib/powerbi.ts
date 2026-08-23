export const POWER_BI_REPORT_TITLE = "Helios Brands Control Tower";

const PUBLISHED_EMBED =
  "https://app.powerbi.com/view?r=eyJrIjoiZGNmYjA5MmQtZjBmMS00NjJjLWE5MjItMzA4YzkwNDFmMzY0IiwidCI6IjZhMzBhZjkxLTE2ZTUtNGMzYS1iMDI2LThkYjdmMWFjZTgyMSJ9";

export const POWER_BI_EMBED_URL =
  (import.meta.env.VITE_POWERBI_EMBED_URL || "").trim() || PUBLISHED_EMBED;
