import type { ReitFinPeriod } from "../../types";
import { bigJpy, fmt } from "../../lib/format";
import { LTV_WARN, PAYOUT_FFO_WARN, periodLabel } from "../../lib/reitFin";

/** J-REITの、決算の期ごとの財務の近似(Yahooの決算データ。新しい順)。判定には使わず、表示だけ。 */
export default function ReitFinCard({ rows }: { rows: ReitFinPeriod[] | undefined }) {
  if (!rows || rows.length === 0) return <p className="sub">決算の数字が取得できませんでした(新しく上場した投資法人は、まだ決算がありません)。</p>;
  return (
    <>
      <div className="table-wrap fin-wrap">
        <table className="fin">
          <thead>
            <tr>
              <th>決算期</th>
              <th className="n" title={`有利子負債 ÷ 総資産。${LTV_WARN}%以上は色を変えます(仮の目安)`}>LTV近似</th>
              <th className="n" title="自己資本 ÷ 総資産">自己資本比率</th>
              <th className="n" title="純利益 + 減価償却費(物件の売却損益は除いていません)">FFO近似</th>
              <th className="n" title={`分配金の支払い ÷ FFOの近似。${PAYOUT_FFO_WARN}%より高いと色を変えます(仮の目安)`}>分配÷FFO</th>
              <th className="n" title="営業キャッシュフロー ÷ 分配金の支払い。1倍を下回ると、営業CFで分配金をまかなえていません">営業CF÷分配</th>
              <th className="n">営業CF</th>
              <th className="n">フリーCF</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.period}>
                <td title={r.period}>{periodLabel(r.period)}</td>
                <td className={`n${(r.ltv ?? 0) >= LTV_WARN ? " warn-num" : ""}`}>{fmt(r.ltv, 1, "%")}</td>
                <td className="n">{fmt(r.equity_ratio, 1, "%")}</td>
                <td className="n">{bigJpy(r.ffo)}</td>
                <td className={`n${(r.payout_ffo ?? 0) > PAYOUT_FFO_WARN ? " warn-num" : ""}`}>{fmt(r.payout_ffo, 0, "%")}</td>
                <td className="n">{r.ocf_cover == null ? "-" : `${r.ocf_cover.toFixed(2)}倍`}</td>
                <td className="n">{bigJpy(r.ocf)}</td>
                <td className="n">{bigJpy(r.fcf)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="sub">
        Yahooの決算データから出した、<b>近似</b>です。LTV近似は、簿価ベース(REITが公表するLTVは、鑑定評価額などを使うので、別の数字になります)。FFO近似は、純利益 + 減価償却費で、物件の売却損益を除いていないので、売却益のある期は、実態より大きく出ます。
        NAV倍率・稼働率は、Yahooにないので、出せません。決算期は、半年(中間)と通期が混ざることがあります。買い時・要確認の判定には使っていません。
      </p>
    </>
  );
}
