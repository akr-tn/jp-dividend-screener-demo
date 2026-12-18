export const fmt = (v: number | null | undefined, digits = 2, suffix = ""): string =>
  v == null || Number.isNaN(v) ? "-" : v.toFixed(digits) + suffix;

export const yen = (v: number | null | undefined): string =>
  v == null ? "-" : Math.abs(v) >= 1e12 ? (v / 1e12).toFixed(2) + "兆円" : (v / 1e8).toFixed(0) + "億円";

/** 狭い列用の時価総額。1兆円以上は「1.23兆」、それ未満は「1234億」(円は付けない)。なければ「-」 */
export const yenShort = (v: number | null | undefined): string =>
  v == null ? "-" : Math.abs(v) >= 1e12 ? (v / 1e12).toFixed(2) + "兆" : (v / 1e8).toFixed(0) + "億";

export const price = (v: number | null | undefined): string =>
  v == null ? "-" : v.toLocaleString("ja-JP") + "円";

export const oku = (v: number | null | undefined): string => (v == null ? "-" : (v / 1e8).toFixed(2) + "億円");

/** "2027-03-30" -> "2027/03/30" */
export const ymd = (iso: string | null | undefined): string => (iso ? iso.replace(/-/g, "/") : "-");

/** 画面の「更新」: 取得し終えた時刻があれば "2026-12-15 16:05"(日本時間)、なければ日付だけ */
export const updatedAt = (generated: string, generatedAt?: string | null): string => {
  const m = generatedAt?.match(/^(\d{4}-\d{2}-\d{2})T(\d{2}:\d{2})/);
  return m ? `${m[1]} ${m[2]}` : generated;
};

/** "2026-12-08" -> "12/08" */
export const md = (iso: string | null | undefined): string => (iso ? iso.slice(5).replace("-", "/") : "-");

/** ドル建ての株価: 158.16 -> "$158.16" */
export const usd = (v: number | null | undefined): string =>
  v == null ? "-" : "$" + v.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

/** 円建ての金額: 50760.8 -> "¥50,761" */
export const jpy = (v: number | null | undefined): string => (v == null ? "-" : "¥" + Math.round(v).toLocaleString("ja-JP"));

/** 円建ての大きな金額(純資産・売買代金): "14.8兆円"、"1,500億円"、"34億円" */
export const bigJpy = (v: number | null | undefined): string =>
  v == null ? "-" : v >= 1e12 ? (v / 1e12).toFixed(v >= 1e13 ? 1 : 2) + "兆円" : v >= 1e10 ? Math.round(v / 1e8).toLocaleString("ja-JP") + "億円" : (v / 1e8).toFixed(1) + "億円";

/** ドル建ての大きな金額(純資産・売買代金): "992億ドル"、"1.20兆ドル"、"3.4億ドル" */
export const bigUsd = (v: number | null | undefined): string =>
  v == null ? "-" : v >= 1e12 ? (v / 1e12).toFixed(2) + "兆ドル" : v >= 1e10 ? (v / 1e8).toFixed(0) + "億ドル" : (v / 1e8).toFixed(1) + "億ドル";
