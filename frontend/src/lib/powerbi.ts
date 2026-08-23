export const POWER_BI_REPORT_TITLE = "Helios Brands Control Tower";

const PUBLISHED_EMBED =
  "https://app.powerbi.com/view?r=eyJrIjoiZjc3ZjU2ODgtZmE5YS00YmZjLTg0N2ItMTlkYmU3ZDU1YWFjIiwidCI6IjZhMzBhZjkxLTE2ZTUtNGMzYS1iMDI2LThkYjdmMWFjZTgyMSJ9";

export const POWER_BI_EMBED_URL =
  (import.meta.env.VITE_POWERBI_EMBED_URL || "").trim() || PUBLISHED_EMBED;
