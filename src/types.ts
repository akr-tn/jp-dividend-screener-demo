export type Label = "買い時" | "検討" | "様子見" | "見送り";

export interface Metrics {
  price: number | null;
  /** 株価の時点(最終取引日 YYYY-MM-DD) */
  price_date: string | null;
  /** 基準日: 最新の決算(年次)の期末・四半期の期末・直近の権利落ち日(YYYY-MM-DD)。取れない・古いデータは null / なし */
  financial_end?: string | null;
  quarter_end?: string | null;
  dividend_last?: string | null;
  /** フリーCFの配当カバー(直近3〜4期の合計)。3期そろわないときは null / なし */
  fcf_cover_multi?: { ratio: number; years: number; negative_years: number; from: string; to: string } | null;
  /** 金融業(PER・自己資本比率などの見方が違う)か */
  is_financial?: boolean;
  yield: number | null;
  ttm_dividend: number;
  /** 直近12か月に、一度きりの配当(特別配当・記念配当)が混ざっていそうなときの、続くとみられる年間配当。yield は、この額で計算している。なければ null(古いデータには、ない) */
  reg_dividend?: number | null;
  /** reg_dividend の出どころ。special=決算短信で特別・記念配当を確かめて除いた、count=支払い回数の変更、lower=今期の会社予想が低い(特別配当の記載なし)、guess=短信がなく推定 */
  reg_src?: "special" | "count" | "lower" | "guess" | null;
  /** 根拠にした決算短信。extra は [決算期, 1株あたりの特別・記念配当] */
  reg_doc?: { t: string; url: string | null; plan: number | null; extra: [number, number][] };
  /** 直近12か月の配当を、そのまま割った利回り(%)。一度きりの配当がなければ、yield と同じ */
  yield_ttm?: number | null;
  /** 直近12か月の配当の、権利落ち月ごとの額(1株あたり)。[月, 額]。保有の配当カレンダー用。古いデータには無い */
  div_cal?: [number, number][];
  /** 予想の年間配当(1株・円。Yahooの会社予想)と、それ÷株価の予想利回り(%)。取れない銘柄・古いデータは null / なし。一覧で、実績と切り替えて使う */
  fwd_dps?: number | null;
  fwd_yield?: number | null;
  /** 前期の実績(今期のひとつ前の決算期の通期の配当・1株)とその利回り、今期の見込み(確定分+前年同時期の残り。推定)とその利回り。決算期ベース。配当のない銘柄・古いデータは null / なし */
  fy_year?: number | null;
  fy_dividend?: number | null;
  /** 会社予想と比べる前期の配当。前期だけが特別配当らしく多いときは、その前の期の額(古いデータには、ない) */
  fy_base?: number | null;
  fy_yield?: number | null;
  est_dividend?: number | null;
  est_yield?: number | null;
  /** 今期の見込みの出どころ。company = 会社予想(決算短信)、estimate = 推定 */
  est_src?: "company" | "estimate" | null;
  /** 予想が実績と大きく違う(±30%以上)。分割などで、基準がずれている疑い */
  fwd_warn?: boolean;
  /** 履歴期間(最大10年)の月末利回りの平均(%) */
  yield_avg: number | null;
  /** 平均・パーセンタイル・買い時ラインの実際の対象年数(最大10。上場が浅い銘柄は短い) */
  yield_years: number | null;
  yield_percentile: number | null;
  /** 現在の利回りの偏差値(50=過去平均、高いほど過去より高利回り=割安寄り)。履歴24ヶ月未満ならnull。表示用で採点には使わない */
  yield_dev: number | null;
  /** 利回りの位置を3年・5年の期間で見たパーセンタイル(0〜100、高いほど割安)。履歴不足ならnull */
  yield_pct_3y: number | null;
  yield_pct_5y: number | null;
  increase_years: number;
  nocut_years: number;
  ma200_dev: number | null;
  /** テクニカル(参考の表示。判定には使わない)。25日・75日線からの乖離(%)、MACD・ヒストグラムの株価比(%)、直近5日のクロス(1=ゴールデン・-1=デッド・0=なし)。古いデータには無い */
  ma25_dev?: number | null;
  ma75_dev?: number | null;
  macd_pct?: number | null;
  macd_hist_pct?: number | null;
  macd_cross?: number | null;
  per: number | null;
  pbr: number | null;
  roe: number | null;
  payout: number | null;
  eps: number | null;
  op_margin: number | null;
  revenue_growth: number | null;
  earnings_growth: number | null;
  market_cap: number | null;
  high52?: number;
  low52?: number;
  /** 52週レンジ内の位置(0=安値, 100=高値) */
  pos52?: number;
  /** 52週の高値・安値(Yahoo の値=日中)と、その中での位置・高値からの下落(%)。ベータ(市場全体に対する値動きの大きさ)。表示だけで採点には使わない。古いデータには無い */
  w52_high?: number | null;
  w52_low?: number | null;
  w52_pos?: number | null;
  w52_from_high?: number | null;
  beta?: number | null;
  /** 最新の四半期の、前年同期との比較。古いデータ・取れない銘柄には無い */
  quarter_yoy?: QuarterYoy | null;
  /** 配当の年平均成長率(%)。期間不足ならnull */
  dividend_cagr: number | null;
  annual_years: number;
  /** 決算期の末月。年別配当・連続増配・非減配は、この決算期ごとに数える(12なら暦年) */
  fy_month: number;
  /** 純利益が全年黒字か。データ不足ならnull */
  earnings_stable: boolean | null;
  latest_loss: boolean | null;
  /** 有利子負債/自己資本(%)。金融業などはnull */
  debt_to_equity: number | null;
  current_ratio: number | null;
  fcf: number | null;
  /** フリーCF ÷ 配当総額(倍) */
  fcf_coverage: number | null;
  /** 株価の年率変動(%) */
  volatility: number | null;
  /** 直近60営業日の平均売買代金(円) */
  avg_turnover: number | null;
  /** 同業(取得銘柄内)の中央値に対する倍率。1未満は同業より割安 */
  per_vs_sector: number | null;
  pbr_vs_sector: number | null;
  /** 同業比の基準の中身(同じ業種の、今回取得した銘柄の中央値と、その銘柄数)。古いデータには無い */
  per_sector_base?: number | null;
  pbr_sector_base?: number | null;
  per_sector_src?: string | null;
  pbr_sector_src?: string | null;
  sector_base_month?: string | null;
  per_sector_n?: number | null;
  pbr_sector_n?: number | null;
  /** 現在のPER・PBR ÷ その銘柄の過去(決算期末)の中央値。1未満は自身の過去より割安。過去が3期未満ならnull */
  per_vs_self: number | null;
  per_median: number | null;
  per_hist_n: number;
  pbr_vs_self: number | null;
  pbr_median: number | null;
  pbr_hist_n: number;
  /** 直近10年の株価レンジ内の位置(0=最安, 100=最高) */
  price_pos: number | null;
  /** 直近3年の高値からの下落率(%、0以下) */
  drawdown_3y: number | null;
  /** 1年前の終値と比べた株価の変化率(%)。1年分の履歴がなければnull(古いデータには、ない) */
  price_chg_1y?: number | null;
  /** 直近の決算期の年間配当が、前の期から何%変わったか(古いデータには、ない) */
  div_chg_fy?: number | null;
  /** 自己資本比率(%)。金融業・総資産が取れない銘柄はnull(古いデータには、ない) */
  equity_ratio?: number | null;
  /** 営業CF ÷ 配当の支払額(倍。直近の決算期。無配・取れなければnull。古いデータには、ない) */
  cash_div_cover?: number | null;
  /** ROA(総資産利益率, %)=直近の決算の純利益÷期末の総資産(古いデータには、ない) */
  roa?: number | null;
  /** 借金の状態: 無借金(有利子負債ゼロ)・実質無借金(現金等≧有利子負債)・有借金。金融業・有利子負債が取れない銘柄はnull(古いデータには、ない) */
  debt_status?: DebtStatus | null;
  /** 判定に使った、有利子負債と現金等(円。直近の決算) */
  debt_amt?: number | null;
  cash_amt?: number | null;
  /** EPS(1株利益)の年平均成長率(%)と、使った期の数。概算。最初か最後が赤字ならnull(古いデータには、ない) */
  eps_cagr?: number | null;
  eps_years?: number | null;
  /** 利回りの背景。increase=増配(配当が10%以上増えた) / drop=株価の大幅下落(1年で-25%以下、または3年の高値から-30%以下) / both=両方 */
  yield_cause?: "increase" | "drop" | "both" | null;
  /** 株価が大きく下がった銘柄で、業績・配当の悪化の兆候(赤字・大幅減益・直近の減配)が重なるか */
  drop_weak?: boolean | null;
  /** RSI(14日)。30以下は売られすぎの目安 */
  rsi14: number | null;
  /** 買い時利回り(%): 履歴期間(最大10年)の月末利回りの上位20%ライン。履歴が24ヶ月未満ならnull */
  buy_yield: number | null;
  /** 買い時株価(円) = 直近12ヶ月の配当 ÷ 買い時利回り */
  buy_price: number | null;
  /** 買い時株価まで下がる必要のある率(%)。0以下なら既に買い時圏 */
  to_buy_pct: number | null;
}

export type CategoryKey =
  | "yield" | "valuation" | "timing" | "stability" | "health" | "market" | "growth" | "quality";
/** 採点した指標1つ。pts/max は、その指標の得点と満点(古いデータには、ない) */
export interface Reason { ok: boolean; text: string; category: CategoryKey; pts?: number; max?: number }
/** missing: 取得できず、採点から外れた指標の名前(古いデータには、ない) */
export interface CategoryScore { key: CategoryKey; label: string; score: number; max: number; missing?: string[] }
/** 3つの点数(割安度・安定性・成長性)。score は0〜100。使える指標がなければnull。available は、使えた指標の配点の割合(0〜1) */
export interface SignalGroup {
  key: "value" | "stability" | "growth"; label: string; score: number | null; available: number;
  /** この点数に含まれる観点(8つの観点のうち、2〜3つずつ)。古いデータには、ない */
  categories?: CategoryKey[];
}
/** 成長性の内訳(表示だけ。点・判定には、影響しない)。増配の見込み(配当の成長・連続増配・利益成長・EPS成長)と、事業の質(ROE・営業利益率・売上成長)。古いデータには、ない */
export interface GrowthPart { key: "outlook" | "quality"; label: string; score: number | null; available: number }
/** 安定性・成長性が、「買い時」にするための下限に届いているか(使える指標が少ない項目は、判定しない) */
export interface BalanceGate { passed: boolean; failed: string[]; need: { stability: number; growth: number } }
/** データ信頼度: 判定に使える指標が、どれだけ取れているか。重要な指標が足りないと「買い時」にならない */
export interface Reliability {
  /** 取得率(0〜1)。対象外の指標は、分母に入れない */
  rate: number;
  level: "高" | "中" | "低";
  /** 重要な指標のまとまり(利回り・配当の持続性・財務・割安度)で、1つも取れていないもの */
  key_missing: string[];
  /** 取得できなかった指標 */
  missing: string[];
  /** 対象外の指標(金融業・無配・赤字など、その会社には当てはまらないもの)と、その理由 */
  na: { name: string; reason: string }[];
  /** 買い時にしてよい取得率・重要指標を満たしているか */
  passed: boolean;
}
export interface Signal {
  /** 警告があるか、割安の根拠が足りなければ上限(69)が掛かった後の値 */
  score: number;
  label: Label;
  /** 上限を掛ける前の素点 */
  raw_score: number;
  /** 各ルールの根拠。一覧(stocks.json)には含まれず、詳細(StockDetailData.reasons)にある。古いデータでは、ここにも入っている */
  reasons?: Reason[];
  categories: CategoryScore[];
  /** 3つの点数。古いデータには、ない */
  groups?: SignalGroup[];
  growth_parts?: GrowthPart[];
  balance_gate?: BalanceGate;
  /** 危険信号。1つでもあれば「買い時」にならない */
  warnings: string[];
  /** 過去比較の物差し(利回り・PER・PBR・株価位置)のうち、割安を示すものが足りているか。足りないと「買い時」にならない */
  gate: Gate;
  /** 時価総額が下限未満なら limited=true。「買い時」にならない(古いデータには、ない) */
  size_limit?: { limited: boolean; market_cap: number | null; min: number };
  /** 減配リスクが「高」なら limited=true。「買い時」にならない(古いデータには、ない) */
  cut_risk_gate?: { limited: boolean };
  /** 株価の急落に、業績・配当の悪化が重なっていれば limited=true。「買い時」にならない(古いデータには、ない) */
  drop_gate?: { limited: boolean };
  /** データ信頼度(古いデータには、ない) */
  reliability?: Reliability;
}
export interface Gate {
  passed: boolean;
  /** 割安を示した物差し */
  favorable: string[];
  /** 判定に使えた物差し(過去の履歴が足りないものは含まれない) */
  available: string[];
  /** 通過に必要な数 */
  need: number;
}
export interface AnnualDividend { year: number; dividend: number }
/** 今期の配当の見込みの内訳(詳細用)。推定で、会社の予想ではない。確定分 = 今期にすでに権利落ちした配当、残り = 前の期の、いまから期末までの時期に出た配当 */
export interface DividendEst {
  fy: number; fy_end: string; confirmed: number; remaining: number; est: number;
  n_confirmed: number; n_remaining: number;
  /** 見込みの出どころ。company = 会社予想(決算短信)、estimate = 推定(確定分 + 前年同時期の残り)。古いデータには無い(推定) */
  source?: "company" | "estimate";
  /** 会社予想の内訳(決算短信)。年間・中間・期末の1株配当、発表日、件名 */
  forecast?: { annual: number | null; interim: number | null; year_end: number | null; t: string; doc: string };
  /** 決算短信の予想が、前期・直近12か月の2.5倍以上で、株式分割などで基準がずれている疑いがあるため、使わなかったとき */
  forecast_rejected?: { annual: number; t: string | null };
  /** 前の期が、特別配当・回数の増加と見られる期。見込みが多めに出ている可能性がある */
  prior_irregular: boolean;
}
/** 連続増配・非減配の数え方の根拠。数えた範囲(from〜to・periods期)、飛ばした期(特別配当・決算期の変更の疑い)、除いた最初の期(途中までの配当)、銘柄ごとの補正の説明。古いデータには無い */
export interface DividendCheck {
  from: number | null; to: number | null; periods: number;
  skipped: { year: number; kind: "回数が多い" | "特別配当" }[];
  dropped: number | null; note: string | null;
}
/** 四半期(3か月)の損益。単位は円 */
export interface Quarter {
  period_end: string;
  revenue: number | null;
  op_income: number | null;
  net_income: number | null;
}
/** 前年同期との比較。両方プラスなら増減率(pct)、基準がゼロ以下なら区分(kind)で示す */
export interface QuarterChange {
  cur: number;
  prev: number;
  pct: number | null;
  kind: "pct" | "黒字転換" | "赤字転落" | "赤字継続";
}
export interface QuarterYoy {
  period_end: string;
  prev_end: string;
  /** 最新の四半期が、株価の日付より150日以上前(決算の反映が遅れている) */
  stale: boolean;
  items: { revenue: QuarterChange | null; op_income: QuarterChange | null; net_income: QuarterChange | null };
}
/** 決算期ごとの推移(詳細の「財務の推移」のグラフ用)。金額は円。取れない値は null */
export interface Trend {
  year: number;
  period_end: string;
  revenue: number | null; op_income: number | null; net_income: number | null;
  /** 1株利益(円)・その期の1株配当(円) */
  eps: number | null; dps: number | null;
  /** 比率(%) */
  op_margin: number | null; net_margin: number | null; revenue_growth: number | null; profit_growth: number | null;
  roe: number | null; equity_ratio: number | null; payout: number | null;
  /** ROA(%)・有利子負債・現金等(円)。古いデータには、ない */
  roa?: number | null; debt?: number | null; cash?: number | null;
  /** 決算期末の株価で見た倍率 */
  per: number | null; pbr: number | null;
  /** キャッシュフロー(営業・投資・財務・フリー) */
  op_cf: number | null; inv_cf: number | null; fin_cf: number | null; fcf: number | null;
}

export interface Financial {
  year: number;
  revenue: number | null;
  op_income: number | null;
  net_income: number | null;
  eps: number | null;
  /** 純利益÷株式数で補った値か(株式分割をまたぐ期は、ずれることがある) */
  eps_calc?: boolean;
}
/** [日付(YYYY-MM-DD), 値] */
export type Point = [string, number];

export type Size = "大型" | "中型" | "小型";
export type Style = "ディフェンシブ" | "景気敏感" | "中間";
/** 東証の市場区分(JPXの一覧から)。ETF・REITなどは対象外 */
export type Market = "プライム" | "スタンダード" | "グロース";

/** 配当方針の種類(pipeline/metrics.py の POLICY_TYPES と、同じ並び) */
export type DebtStatus = "無借金" | "実質無借金" | "有借金";

export type PolicyType = "累進配当" | "安定配当" | "配当性向目標" | "DOE目標" | "業績連動" | "その他" | "未確認";

export interface Stock {
  code: string;
  name: string;
  sector: string | null;
  /** 規模。JPX の規模区分(TOPIX)から。ない銘柄は時価総額からの目安(size_basis で区別) */
  size: Size | null;
  size_basis: "TOPIX" | "時価総額" | null;
  /** 景気感応。33業種の対応表+個別の上書き */
  style: Style | null;
  /** 市場区分(プライム・スタンダード・グロース)。JPXの一覧にない銘柄や、古いデータには無い */
  market?: Market | null;
  /** 次の決算発表の予定日(YYYY-MM-DD)。取れない銘柄や、古いデータには無い。予定は、会社の発表で変わる */
  earnings_date?: string | null;
  /** 次の権利落ち日(YYYY-MM-DD)。一覧の「権利付き最終日」は、ここから計算する。取れない銘柄や、古いデータには無い */
  ex_div_date?: string | null;
  /** 優良銘柄か(非減配・連続増配が基準以上で、買い時スコアの警告がない)。基準は Dataset.quality_criteria */
  quality: boolean;
  /** tickers.json に載せたウォッチ銘柄か。古いデータには無い */
  watch?: boolean;
  /** ウォッチ銘柄の分析用チェックリスト(10項目)。採点には使わない。古いデータには無い */
  checklist?: ChecklistItem[];
  /** 減配リスク(低・中・高)。買い時の点数とは別の軸。判定に使えた観点が少ないと level は null。古いデータには、ない */
  cut_risk?: CutRisk;
  data_quality?: DataQuality;
  policy: string;
  /** 配当方針の種類・目標・出典・確認日(tickers.json で手動管理。調べていない銘柄には無い) */
  policy_type?: PolicyType;
  policy_target?: string;
  policy_source?: string;
  policy_checked?: string;
  metrics: Metrics;
  signal: Signal;
  updated: string;
}

/**
 * 詳細の画面だけで使う、重い項目(public/data/stock/<コード>.json)。一覧(stocks.json)には含まれず、詳細を開いたときに読む。
 * 古いデータ(分ける前)では、Stock の中に、同じ項目が入っている(lib/stockDetail.ts の detailOf が、どちらでも同じ形にする)
 */
export interface MoreData {
  /** 決算表の値の、最新の決算期の末日 */
  fy: string | null;
  v: Partial<Record<MoreKey, number>>;
}
export type MoreKey =
  | "gross_margin" | "profit_margin" | "ebitda_margin" | "quick_ratio" | "total_cash" | "total_debt" | "book_value" | "ebitda"
  | "ma50" | "ma200" | "avg_volume" | "avg_volume_10d" | "insiders_pct" | "eq_growth" | "last_dividend" | "ttm_dividend_yahoo"
  | "gross_profit" | "ebit" | "interest_expense" | "depreciation" | "tax_rate" | "rnd"
  | "working_capital" | "inventory" | "receivables" | "goodwill" | "minority" | "interest_coverage";

/** テクニカル指標(移動平均線からの乖離・MACD・トレンドの並び)。日足の終値から計算。参考の表示で、判定・点数には使わない */
export interface Technical {
  now: {
    px: number | null;
    ma25: number | null; ma75: number | null; ma200: number | null;
    /** 各線からの乖離(%)。線が出ない(履歴が足りない)ときは null */
    dev25: number | null; dev75: number | null; dev200: number | null;
    macd: number | null; signal: number | null; hist: number | null;
    /** RSI(14日)。古いデータ(株)には無い */
    rsi14?: number | null;
    /** 直近5営業日以内のクロス。1=ゴールデンクロス、-1=デッドクロス、0=なし */
    cross: number;
    state: string;
    /** up=上昇傾向、down=下降傾向、mixed=もみあい・転換中。判定できないときは null */
    trend: "up" | "down" | "mixed" | null;
    trend_note: string | null;
    /** 株価が上にある線の数 / 出せた線の数 */
    above: number; lines: number;
  };
  /** 株価のグラフ(price_history)と同じ並びの、移動平均線の値。出せない点は null */
  ma: { d25: (number | null)[]; d75: (number | null)[]; d200: (number | null)[] };
  /** MACDのグラフ。price_history の、右の端(最新)から n 点分。 */
  macd: { n: number; macd: (number | null)[]; signal: (number | null)[]; hist: (number | null)[] };
}

/** 減配リスク。pts が大きいほど、危険(0〜)。理由の文は、詳細(StockDetailData.cut_risk_factors)にある */
export interface CutRisk { level: "低" | "中" | "高" | null; pts: number; checks: number }
/** 減配リスクの理由。pts がプラスは危険、マイナスは安心の材料 */
export interface CutRiskFactor { id: string; text: string; pts: number }
/** データの質(良好・注意・不足)。項目の文は、詳細(StockDetailData.data_quality_items)にある */
export interface DataQuality { level: "良好" | "注意" | "不足"; warns: number; missing: number }
export interface DataQualityItem { id: string; text: string; sev: "warn" | "info" }
export interface StockDetailData {
  cut_risk_factors?: CutRiskFactor[];
  data_quality_items?: DataQualityItem[];
  /** テクニカル指標。履歴が35日に満たないときや、古いデータには無い */
  technical?: Technical | null;
  /** 事業の説明(英語。Yahooは日本語を返さない)。古いデータには無い */
  business?: string | null;
  /** 英語の業種名(例: Telecom Services)。日本語の業種は sector */
  industry_en?: string | null;
  website?: string | null;
  employees?: number | null;
  /** 採点には使わない参考情報(予想PER・次の権利落ち日・配当の現金支払い・アナリスト目標など)。古いデータには無い */
  extras?: Extras;
  /** 直近の決算(決算短信から)。取り込めていない銘柄は null。詳細のファイルにだけある */
  earnings?: Earnings | null;
  /** ほかの指標(Yahooの値のうち、画面・採点に使っていなかったもの)。採点・判定には使わない。古いデータには無い */
  more?: MoreData | null;
  annual_dividends: AnnualDividend[];
  dividend_check?: DividendCheck | null;
  /** 今期の配当の見込みの内訳。古いデータには無い */
  dividend_est?: DividendEst | null;
  yield_history: Point[];
  price_history: Point[];
  financials: Financial[];
  /** 決算期ごとの推移(最大5期)。古いデータには無い */
  trends?: Trend[];
  /** 直近の四半期(最大5つ)。古いデータには無い */
  quarters?: Quarter[];
  /** 判定の各ルールの根拠(Signal.reasons) */
  reasons: Reason[];
}

export interface ChecklistItem {
  n: number;
  label: string;
  /** true=満たす / false=満たさない / null=判定できない(データなし・対象外) */
  ok: boolean | null;
  /** 画面に出す値(例: "4.12%") */
  value: string;
  note: string;
}

export interface Extras {
  fwd_per: number | null; fwd_eps: number | null;
  /** Yahooが計算した5年平均の配当利回り(%) */
  yield_avg5_yahoo: number | null;
  /** Yahooの予想の年間配当(円)と、予想 ÷ 株価の利回り(%)。実績(直近12か月)との差(%)。差が大きい(30%以上)ときは fwd_warn。ETF・REITは null */
  fwd_dps?: number | null; fwd_yield?: number | null; fwd_diff?: number | null; fwd_warn?: boolean;
  /** 今日以降の日付だけ(過去の日付は null) */
  ex_div_date: string | null; next_earnings: string | null;
  /** 機関投資家の保有比率(%) */
  inst_pct: number | null;
  /** アナリスト3人以上のときだけ */
  target_mean: number | null; target_n: number | null; target_gap: number | null; rec_key: string | null;
  cf_year: string | null; op_cf: number | null; div_paid: number | null; buyback: number | null;
  /** 営業CF ÷ 配当の現金支払い(倍) */
  cash_div_cover: number | null;
  /** (配当+自社株買い) ÷ 純利益(%) */
  total_return: number | null;
}

export interface QualityCriteria {
  min_nocut_years: number; min_increase_years: number; min_yield: number; max_payout: number; min_roe: number;
  /** 時価総額の下限(億円) */
  min_market_cap_oku: number;
  /** 1日の平均売買代金の下限(万円) */
  min_turnover_man: number;
}

export interface Dataset {
  generated: string;
  /** データを取得し終えた時刻(日本時間のISO形式。例: 2026-12-15T16:05+09:00)。古いデータには無い(そのときは、日付だけを出す) */
  generated_at?: string | null;
  sample: boolean;
  failed: string[];
  /** 更新ジョブの動作確認用に、取得を飛ばして合成データを出力したか(画面に帯を出す) */
  mock: boolean;
  quality_criteria: QualityCriteria;
  stocks: Stock[];
}

/** 米国ETF(public/data/etfs.json)。株とは別のデータ。決算がないので、総合スコアや優良の判定はない */
export interface EtfMetrics {
  price: number; price_date: string;
  /** 直近12か月の分配金の合計(ドル)と、それを株価で割った利回り(%) */
  ttm_dividend: number | null; yield: number | null;
  /** 直近12か月の分配金の、権利落ち月ごとの額(ドル)。[月, 額]。古いデータには無い */
  div_cal?: [number, number][];
  /** Yahooが出している利回り(%)。参考 */
  yield_yahoo: number | null;
  yield_avg: number | null; yield_years: number | null; yield_dev: number | null;
  /** 目安利回り(過去10年の月末利回りの上位20%ライン)・目安株価・目安まで下がる必要のある率(%。0以下なら目安以上) */
  buy_yield: number | null; buy_price: number | null; to_buy_pct: number | null;
  /** 分配金(暦年の合計)の年平均成長率(%) */
  div_cagr_3y: number | null; div_cagr_5y: number | null; div_chg_last: number | null;
  increase_years: number; nocut_years: number; payments_12m: number;
  /** 配当込みの株価でみたリターン(%)。1年は騰落率、3年・5年は年率 */
  ret_1y: number | null; ret_3y: number | null; ret_5y: number | null; price_ret_1y: number | null;
  volatility: number | null; drawdown_3y: number | null; max_drawdown_5y: number | null; price_pos: number | null;
  /** 経費率(%) */
  expense_ratio: number | null;
  aum: number | null; nav: number | null; avg_turnover: number | null; beta: number | null;
  stock_pct: number | null; turnover_ratio: number | null;
  /** J-REITだけ: 時価総額(円。ETFは純資産)・PBR(倍)・PER(倍)。取れなければ null */
  market_cap?: number | null; pbr?: number | null; per?: number | null;
  /** J-REITだけ: 決算の数字から出した、財務の近似の指標(最新の決算期)。取れなければ null。古いデータには、ない */
  fin_period?: string | null;
  /** 有利子負債 ÷ 総資産(%)。簿価ベースの近似で、REITが公表するLTVとは別 */
  ltv?: number | null;
  equity_ratio?: number | null;
  /** FFOの近似(円)= 純利益 + 減価償却費 */
  ffo?: number | null;
  /** 分配金の支払い ÷ FFOの近似(%) */
  payout_ffo?: number | null;
  /** 営業キャッシュフロー ÷ 分配金の支払い(倍) */
  ocf_cover?: number | null;
}
/** J-REITの、決算の期ごとの財務の近似(新しい順)。ETFにはない */
export interface ReitFinPeriod {
  period: string; ltv: number | null; equity_ratio: number | null; ffo: number | null; payout_ffo: number | null;
  ocf: number | null; fcf: number | null; ocf_cover: number | null;
}
export interface EtfHolding { symbol: string; name: string; pct: number | null }
export interface EtfSector { label: string; pct: number }
export interface Etf {
  symbol: string; name: string; name_en: string | null; group: string; category: string | null; family: string | null;
  currency: string; inception: string | null; history_start: string; history_years: number;
  description: string | null;
  metrics: EtfMetrics;
  /** 利回りの推移。新しいデータは、一覧に入れず、銘柄ごとのファイル(data/etf-yield/<コード>.json)に出す。古いデータ(一覧の中に入っている)だけ、ある */
  yield_history?: Point[]; price_history: Point[]; annual_dividends: AnnualDividend[];
  /** 円建て(その日の為替で換算した実績)。為替が取れなかった回は null */
  jpy: EtfJpy | null;
  top_holdings: EtfHolding[]; sectors: EtfSector[];
  /** J-REITだけ: 決算の期ごとの財務の近似。古いデータには、ない */
  fin?: ReitFinPeriod[];
  /** 米国の個別株だけ "stock"(ETFは null か、ない) */
  kind?: "stock" | null;
  /** 米国の個別株だけ: 業種(日本語)・業種(英語)・会社の指標 */
  sector?: string | null; industry_en?: string | null; company?: UsCompany;
}
/** 米国の個別株の、会社の指標。時価総額はドル、PER・PBRは倍、ROE・配当性向・5年平均利回りは%、EPS・予想配当はドル */
export interface UsCompany {
  market_cap: number | null; per: number | null; pbr: number | null; roe: number | null; payout: number | null;
  eps: number | null; fwd_dps: number | null; yield5y_avg: number | null;
}
export interface EtfGroup { name: string; note: string }
/** 円建ての実績。株価・分配金は、その日(払った日)の円/ドルで換算している */
export interface EtfJpy {
  /** 円建ての利回りの推移(ドル建てと同じ日付。新しいデータは、銘柄ごとのファイルにあって、ここにはない)と、そこから出した平均・偏差値・目安(買い時)。目安株価は円。古いデータには、ない */
  yield_history?: Point[]; yield_avg?: number | null; yield_years?: number | null; yield_dev?: number | null;
  buy_yield?: number | null; buy_price?: number | null; to_buy_pct?: number | null;
  ttm_dividend: number | null;
  price_history: Point[]; annual_dividends: AnnualDividend[];
  ret_1y: number | null; ret_3y: number | null; ret_5y: number | null;
  /** 円建ての年率リターンの内訳(1・3・5年。履歴が足りない期間はない)。古いデータにはない */
  ret_parts?: EtfRetPart[];
}
/** 円建ての年率リターン(total)を、株価・分配金・為替に分けたもの(%)。掛け算で重なるので、足し算とは少しずれる */
export interface EtfRetPart { years: number; price: number; dividend: number; fx: number; total: number }
/** 円/ドルの為替(1ドルが何円か)。最新の値と、取得できた期間(最大11年)の中での水準。水準は、古いデータにはない */
export interface EtfFx {
  pair: string; date: string; rate: number;
  years?: number; avg?: number; min?: number; max?: number;
  /** 期間中の日のうち、最新と同じか、より円高だった日の割合(%)。100に近いほど、期間中でいちばんの円安に近い */
  percentile?: number;
  /** 期間の平均からの乖離(%。プラスが円安) */
  dev_pct?: number;
  /** 1年前からの変化(%。プラスが円安)。1年分の履歴がなければ null */
  chg_1y?: number | null;
  /** 週ごとの推移 */
  chart?: Point[];
}
/** VIX指数(米国株の恐怖指数)。最新の値と、取得できた期間(最大11年)の中での水準。古いデータにはない */
export interface EtfVix {
  code: string; date: string; value: number;
  years: number; avg: number; median: number; min: number; max: number;
  /** 期間中の日のうち、最新と同じか、より低かった日の割合(%)。100に近いほど、期間中でいちばん不安が強い */
  percentile: number;
  /** 1年前の値との差(ポイント。プラスが、不安が強まった)。1年分の履歴がなければ null */
  chg_1y: number | null;
  /** 週ごとの推移 */
  chart: Point[];
}
/** J-REIT(別のデータ。public/data/reits.json)。1本ごとの形は、ETFと同じ(円建てで、為替の換算 jpy はない) */
export interface ReitDataset {
  generated: string; sample: boolean; mock: boolean; failed: string[]; groups: EtfGroup[]; reits: Etf[];
}
export interface EtfDataset {
  generated: string; sample: boolean; mock: boolean; failed: string[]; fx: EtfFx | null; vix?: EtfVix | null; groups: EtfGroup[]; etfs: Etf[];
}

/** 決算短信の1指標。v は円、yoy は前年比(%)。turn は「黒字転換」「赤字転落」 */
export interface EarningsFigure { v: number; yoy: number | null; turn?: string }
export type EarningsBlock = Partial<Record<"sales" | "op" | "ord" | "net", EarningsFigure>>;
export interface Earnings {
  t: string; doc: string; fy: number; fm: number; q: 1 | 2 | 3 | 4;
  result: EarningsBlock;
  plan?: EarningsBlock & { fy: number };
  verdict: "順調" | "普通" | "注意" | null;
  points: { ok: boolean | null; text: string }[];
}
