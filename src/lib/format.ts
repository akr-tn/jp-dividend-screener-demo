export const fmt = (v: number | null | undefined, digits = 2, suffix = ""): string =>
  v == null || Number.isNaN(v) ? "-" : v.toFixed(digits) + suffix;

export const yen = (v: number | null | undefined): string =>
  v == null ? "-" : Math.abs(v) >= 1e12 ? (v / 1e12).toFixed(2) + "兆円" : (v / 1e8).toFixed(0) + "億円";

export const price = (v: number | null | undefined): string =>
  v == null ? "-" : v.toLocaleString("ja-JP") + "円";

export const oku = (v: number | null | undefined): string => (v == null ? "-" : (v / 1e8).toFixed(2) + "億円");

/** "2027-03-30" -> "2027/03/30" */
export const ymd = (iso: string | null | undefined): string => (iso ? iso.replace(/-/g, "/") : "-");

/** "2026-12-08" -> "12/08" */
export const md = (iso: string | null | undefined): string => (iso ? iso.slice(5).replace("-", "/") : "-");
