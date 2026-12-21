import { useState } from "react";
import { changedFilterCount, defaultFilters, type Filters } from "../../lib/stocks";
import { withCurrentSector, type SectorOption } from "../../lib/sectors";
import { POLICY_TYPES } from "../../lib/policy";
import type { Market, PolicyType, QualityCriteria, Size, Style } from "../../types";
import { TIP_BUY, TIP_CAUSE, TIP_FAV, tipHeld, tipLongTerm, tipQuality, TIP_LOW_RISK, TIP_NO_HIGH_RISK } from "../../lib/filterTips";

const SIZES: Size[] = ["大型", "中型", "小型"];
const STYLES: Style[] = ["ディフェンシブ", "中間", "景気敏感"];
const MARKETS: Market[] = ["プライム", "スタンダード", "グロース"];
const MONTHS = Array.from({ length: 12 }, (_, i) => i + 1);

interface Props {
  filters: Filters;
  onChange: (next: Filters) => void;
  /** 優良銘柄の数(「優良のみ」の横に出す) */
  qualityCount?: number;
  /** 長期保有向きの数(「長期保有向きのみ」の横に出す) */
  longTermCount?: number;
  /** 減配リスクが「低」の数(「減配リスク低のみ」の横に出す) */
  lowRiskCount?: number;
  highRiskCount?: number;
  /** 読み込んだ保有銘柄(日本株)の数。0 のときは「保有のみ」を選べない */
  heldCount?: number;
  /** 優良の基準(「優良のみ」の吹き出しに出す) */
  criteria?: QualityCriteria;
  /** 業種の選択肢(名前と銘柄数) */
  sectors?: SectorOption[];
  /** 配当方針の種類ごとの銘柄数 */
  policyCounts?: Map<PolicyType, number>;
  /** 借金の状態ごとの銘柄数(選択肢に出す): free=無借金 / net=実質無借金以上 */
  debtCounts?: { free: number; net: number };
}

export default function FilterBar({ filters: f, onChange, qualityCount, longTermCount, lowRiskCount, highRiskCount, heldCount = 0, criteria, sectors = [], policyCounts, debtCounts }: Props) {
  const set = <K extends keyof Filters>(k: K, v: Filters[K]) => onChange({ ...f, [k]: v });
  // 狭い画面では、よく使う条件だけを出し、残りは「もっと絞り込む」にたたむ(表を、すぐ見えるようにするため)
  const [open, setOpen] = useState(() => typeof window === "undefined" || !window.matchMedia("(max-width: 700px)").matches);
  const active = (f.market ? 1 : 0) + (f.sector ? 1 : 0) + (f.policyType ? 1 : 0) + (f.debtFree ? 1 : 0) + (f.fyMonth > 0 ? 1 : 0) + (f.earnDays > 0 ? 1 : 0) + (f.size ? 1 : 0) + (f.style ? 1 : 0) + (f.minNocut > 0 ? 1 : 0) + (f.minCap > 0 ? 1 : 0) + (f.minPass > 0 ? 1 : 0) + (f.minFinal > 0 ? 1 : 0);
  const changed = changedFilterCount(f);
  return (
    <div className="toolbar">
      <input type="search" placeholder="銘柄名・コードで検索" value={f.query} onChange={(e) => set("query", e.target.value)} />
      <label>最低利回り <input type="number" step="0.5" min="0" value={f.minYield}
        onChange={(e) => set("minYield", Number(e.target.value) || 0)} />%</label>
      <label className="tip" data-tip={TIP_BUY}><input type="checkbox" checked={f.onlyBuy} onChange={(e) => set("onlyBuy", e.target.checked)} /> 候補以上のみ</label>
      <label className="tip" data-tip={tipQuality(criteria)}><input type="checkbox" checked={f.onlyQuality} onChange={(e) => set("onlyQuality", e.target.checked)} /> 優良のみ{qualityCount !== undefined && <span className="cnt">({qualityCount})</span>}</label>
      <label className="tip" data-tip={tipLongTerm()}><input type="checkbox" checked={f.onlyLongTerm} onChange={(e) => set("onlyLongTerm", e.target.checked)} /> 長期保有向きのみ{longTermCount !== undefined && <span className="cnt">({longTermCount})</span>}</label>
      <label className="tip" data-tip={TIP_LOW_RISK}><input type="checkbox" checked={f.onlyLowRisk} onChange={(e) => set("onlyLowRisk", e.target.checked)} /> 減配リスク低のみ{lowRiskCount !== undefined && <span className="cnt">({lowRiskCount})</span>}</label>
      <label className="tip" data-tip={TIP_NO_HIGH_RISK}><input type="checkbox" checked={f.noHighRisk} onChange={(e) => set("noHighRisk", e.target.checked)} /> 減配リスク高を除く{highRiskCount !== undefined && <span className="cnt">({highRiskCount})</span>}</label>
      <label className="tip" data-tip={TIP_CAUSE}>利回りの背景 <select value={f.cause} onChange={(e) => set("cause", e.target.value as Filters["cause"])}>
        <option value="">すべて</option><option value="increase">増配</option><option value="drop">株価の下落</option>
      </select></label>
      <label className="tip" data-tip={TIP_FAV}><input type="checkbox" checked={f.onlyFav} onChange={(e) => set("onlyFav", e.target.checked)} /> ★お気に入りのみ</label>
      <label className="tip" data-tip={tipHeld(heldCount)}>
        <input type="checkbox" checked={f.onlyHeld && heldCount > 0} disabled={heldCount === 0} onChange={(e) => set("onlyHeld", e.target.checked)} /> 保有のみ<span className="cnt">({heldCount})</span>
      </label>
      <button type="button" className="reset-filters tip" disabled={changed === 0} onClick={() => onChange({ ...defaultFilters })}
        data-tip="検索・利回り・チェックなど、すべての絞り込みを、初期の状態に戻します(並び順と、表示の切り替えは、そのままです)。">
        絞り込みをリセット{changed > 0 && <span className="cnt">({changed})</span>}
      </button>
      <button type="button" className="more-toggle" aria-expanded={open} onClick={() => setOpen(!open)}>
        {open ? "▲ 閉じる" : `▼ もっと絞り込む${active > 0 ? `(${active})` : ""}`}
      </button>
      {open && <>
      <label className="tip" data-tip="東証の市場区分(JPXの一覧から)。一覧にない銘柄(取得の更新前など)は、どれを選んでも出ません。">市場 <select value={f.market} onChange={(e) => set("market", e.target.value as Filters["market"])}>
        <option value="">すべて</option>{MARKETS.map((v) => <option key={v}>{v}</option>)}
      </select></label>
      <label className="tip" data-tip="東証33業種(JPXの一覧から)。かっこの数字は、その業種の銘柄の数。一覧にない銘柄(取得の更新前など)は、どれを選んでも出ません。">業種 <select value={f.sector} onChange={(e) => set("sector", e.target.value)}>
        <option value="">すべて</option>{withCurrentSector(sectors, f.sector).map((o) => <option key={o.name} value={o.name}>{o.name}{o.count > 0 ? `(${o.count})` : ""}</option>)}
      </select></label>
      <label className="tip" data-tip={"会社が掲げている配当方針の種類(ウォッチ銘柄を、IR資料で調べた結果。出典と確認日は、詳細に出ます)。\n" + POLICY_TYPES.map((p) => `${p.type}: ${p.note}`).join("\n") + "\n調べていない銘柄は、種類を選ぶと出ません。"}>配当方針 <select value={f.policyType} onChange={(e) => set("policyType", e.target.value as Filters["policyType"])}>
        <option value="">すべて</option>{POLICY_TYPES.map((p) => <option key={p.type} value={p.type}>{p.type}{policyCounts?.get(p.type) ? `(${policyCounts.get(p.type)})` : ""}</option>)}
      </select></label>
      <label className="tip" data-tip={"借金の状態(直近の決算の、Yahooの有利子負債と現金等から計算)。\n無借金: 有利子負債がゼロ。\n実質無借金以上: 無借金、または、現金等が有利子負債以上(返そうと思えば、すぐ返せる)。\n有利子負債にはリース債務が入ることがあります。金融業(銀行・保険など)と、有利子負債が取れない銘柄は、どちらを選んでも出ません。"}>借金 <select value={f.debtFree} onChange={(e) => set("debtFree", e.target.value as Filters["debtFree"])}>
        <option value="">すべて</option>
        <option value="free">無借金のみ{debtCounts ? `(${debtCounts.free})` : ""}</option>
        <option value="net">実質無借金以上{debtCounts ? `(${debtCounts.net})` : ""}</option>
      </select></label>
      <label className="tip" data-tip="決算期の末の月(3月決算なら「3月」)。">決算月 <select value={f.fyMonth} onChange={(e) => set("fyMonth", Number(e.target.value))}>
        <option value={0}>すべて</option>{MONTHS.map((m) => <option key={m} value={m}>{m}月</option>)}
      </select></label>
      <label className="tip" data-tip="次の決算発表の予定日が、この日数以内の銘柄だけ(予定が分かる銘柄のみ。予定は、会社の発表で変わります)。">決算発表 <select value={f.earnDays} onChange={(e) => set("earnDays", Number(e.target.value))}>
        <option value={0}>すべて</option><option value={7}>7日以内</option><option value={14}>14日以内</option><option value={30}>30日以内</option>
      </select></label>
      <label>規模 <select value={f.size} onChange={(e) => set("size", e.target.value as Filters["size"])}>
        <option value="">すべて</option>{SIZES.map((v) => <option key={v}>{v}</option>)}
      </select></label>
      <label>景気区分 <select value={f.style} onChange={(e) => set("style", e.target.value as Filters["style"])}>
        <option value="">すべて</option>{STYLES.map((v) => <option key={v}>{v}</option>)}
      </select></label>
      <label>最低非減配 <input type="number" step="1" min="0" value={f.minNocut}
        onChange={(e) => set("minNocut", Number(e.target.value) || 0)} />年</label>
      <label>最低時価総額 <input type="number" step="100" min="0" value={f.minCap}
        onChange={(e) => set("minCap", Number(e.target.value) || 0)} />億円</label>
      <label className="tip" data-tip="チェックリスト(10項目)で、○(満たす)の数。判定できない項目は、数えません。">チェック合格 <input type="number" step="1" min="0" max="10" value={f.minPass}
        onChange={(e) => set("minPass", Math.min(10, Math.max(0, Math.round(Number(e.target.value) || 0))))} />/10以上</label>
      <label className="tip" data-tip="総合点(参考)= 判定点×70% + チェックの達成率×30% が、この点以上の銘柄だけ。チェックが判定できない銘柄は出ません。表示用の仮の点で、判定には使っていません。">総合点(参考) <input type="number" step="5" min="0" max="100" value={f.minFinal}
        onChange={(e) => set("minFinal", Math.min(100, Math.max(0, Math.round(Number(e.target.value) || 0))))} />点以上</label>
      </>}
    </div>
  );
}
