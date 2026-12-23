import type { DividendEst, Stock } from "../../types";
import { fmt } from "../../lib/format";
import { specialNote } from "../../lib/wording";

/** 配当利回りの、3つの見方。同じ株価で割るが、配当の数え方が違う。
 *  直近12か月(いまの利回り)・前期実績(決算期の通期)・今期の見込み(確定分+前年同時期の残り。推定)。会社予想(Yahoo)は、あれば並べる。
 *  内訳(est)は、詳細のファイルにあり、読み込み中は undefined(数字だけ先に出す) */
export default function YieldViewsCard({ stock: s, est }: { stock: Stock; est?: DividendEst | null }) {
  const m = s.metrics;
  if (m.fy_yield == null && m.est_yield == null) return null;
  const fyLabel = m.fy_year == null ? "" : `(${m.fy_year}年${m.fy_month}月期)`;
  const estLabel = est ? `(${est.fy}年${m.fy_month}月期)` : "";
  const company = (est?.source ?? m.est_src) === "company";
  const f = est?.forecast;
  const row = (name: string, dps: number | null | undefined, y: number | null | undefined, note: string) => (
    <div className="yv-row">
      <div className="yv-name">{name}</div>
      <div className="yv-val"><b>{y == null ? "-" : fmt(y, 2, "%")}</b><span>{dps == null ? "-" : fmt(dps, 1, "円")}</span></div>
      <div className="yv-note">{note}</div>
    </div>
  );
  return (
    <div className="card">
      <h3>配当利回りの見方 <span className="sub">(同じ株価で割ります。配当の数え方が違います)</span></h3>
      <div className="yv">
        {row("直近12か月", m.ttm_dividend, m.yield_ttm ?? m.yield, "今日から1年さかのぼって、権利落ちした配当の合計。増配した直後は、古い額が混ざります")}
        {row(`前期の実績${fyLabel}`, m.fy_dividend, m.fy_yield, "直近の確定した決算期の、通期の配当。確定した値で、増配した直後は、いまより低く出ます")}
        {row(`今期の見込み${estLabel}`, m.est_dividend, m.est_yield,
          company
            ? `会社予想(決算短信${f ? `・${f.t.replaceAll("-", "/")}発表` : ""}): 年間 ${fmt(f?.annual ?? m.est_dividend, 1, "円")}${f?.interim != null && f.year_end != null ? `(中間 ${fmt(f.interim, 1, "円")} + 期末の予想 ${fmt(f.year_end, 1, "円")})` : ""}`
            : est ? `推定: 今期すでに権利落ちした分 ${fmt(est.confirmed, 1, "円")}(${est.n_confirmed}回)+ 去年の、同じ時期の残り ${fmt(est.remaining, 1, "円")}(${est.n_remaining}回)`
                  : "推定: 今期すでに権利落ちした分 + 去年の、同じ時期の残り")}
        {m.fwd_yield != null && row("会社予想(Yahoo)", m.fwd_dps, m.fwd_yield, `Yahooの予想の年間配当。${m.fwd_warn ? "実績と大きく違うので、分割・特別配当で、ずれている可能性があります" : "分割・特別配当で、ずれることがあります"}`)}
      </div>
      {specialNote(m) && <p className="sub"><b>判定に使う利回りは{fmt(m.yield, 2, "%")}です。</b>{specialNote(m)}。{m.reg_doc?.url && <> <a href={m.reg_doc.url} target="_blank" rel="noreferrer">決算短信を見る</a></>}</p>}
      {!company && est?.forecast_rejected && <p className="sub">決算短信の予想(年間 {fmt(est.forecast_rejected.annual, 1, "円")}{est.forecast_rejected.t ? `・${est.forecast_rejected.t.replaceAll("-", "/")}発表` : ""})は、前期や直近12か月の配当の2.5倍以上で、株式分割などで基準がずれている疑いがあるため、使っていません(推定にしています)。</p>}
      {!company && est?.prior_irregular && <p className="sub">前の期に、特別配当(または、配当の回数の増加)があったため、今期の見込みは、多めに出ている可能性があります。</p>}
      <p className="sub">{company ? "今期の見込みは、会社が決算短信で発表した、今期の年間の配当の予想です(のちに修正されることがあります)。" : "今期の見込みは、会社の発表ではなく、去年と同じ時期に同じ額が出るとした推定です(増配・減配・特別配当は、反映しません。会社の予想が取れた銘柄は、その予想を使います)。"}長く持つ前提で見るときは、「前期の実績」と「今期の見込み」を、いまの利回りと見比べてください。投資助言ではありません。</p>
    </div>
  );
}
