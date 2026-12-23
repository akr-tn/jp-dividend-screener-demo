"""買い時スコア(0〜100の目安)。8つの観点で採点し、危険信号があれば上限をかける。

8つの観点と、その配点(合計100)。一覧には、3つの点数(各0〜100)だけを出し、8つの観点は、詳細画面で見せる:
  割安度 40 = 利回り 15 + 株価の割安度 16 + タイミング 9
  安定性 30 = 配当の安定性 18 + 財務 8 + 株価の安定性・流動性 4
  成長性 30 = 成長(配当・利益) 12 + 収益性 18
  - 利回り 15: 利回りの水準 10 + 利回りの位置(過去比) 5
  - 株価の割安度 16: PER・PBRの自己履歴比、株価位置、PER・PBR、同業比
  - タイミング 9: 200日移動平均との乖離 4 + RSI 3 + 52週レンジ内の位置 2
  - 配当の安定性 18: 非減配 4 + 配当性向 5 + 黒字の継続 3 + フリーCFによる配当カバー 3 + 営業CFによる配当カバー 3
  - 財務 8: 有利子負債 3 + 流動比率 2 + 自己資本比率 3
  - 株価の安定性・流動性 4: 株価の変動 2 + 売買代金 2
  - 成長(配当・利益) 12: 配当の年平均成長率 5 + 連続増配 3 + 利益成長 4
  - 収益性 18: ROE 6 + 営業利益率 4 + EPS(1株利益)の成長 5 + 売上成長 3
総合スコアは、3つを合わせた点数。割安度だけでなく、安定性と成長性も見る(下の「安定性・成長性の条件」)。

割安度は「利回りの水準」と「その銘柄自身の過去と比べて安いか」を見る:
  利回りの水準(3〜5%を最も高く評価。6%以上は加点しない) /
  利回りの位置(3年・5年・10年) / PER・PBRの自己履歴比 / 株価位置(10年レンジ・高値からの下落率)
  に加えて、一律基準(PER・PBR)と同業比も補助的に見る。

配点の根拠(過去10年のバックテスト。株価と配当だけで検証できた範囲。生存者バイアスあり):
  - 利回り3〜5%の銘柄は、全体より、1年で+1.8%、3年で+4.9%だった。6%以上は、悪かった。
  - 利回りの過去比(パーセンタイル)は、その後のリターンと、ほぼ無関係だった(IC +0.001)。
  - 非減配年数・連続増配年数は、平均リターンを上げず、下振れを小さくする働きだった。
  このため、利回りの水準を厚く、利回りの過去比と、非減配・連続増配の配点を薄くした。

- ルール1つ=関数1つ。閾値は各関数の中の定数で調整する。
- 取得できなかった指標のルールは対象外とし、満点の合計で正規化する(欠損で不利にしない)。
- 警告(配当性向100%超など)が1つでもあれば、スコアは WARNING_CAP を超えない(=「買い時」にならない)。
- 「買い時」には、過去比較の物差し(利回り・PER・PBR・株価位置)のうち2つ以上が割安を示すことが必要
  (valuation_gate)。1つしか割安を示さない銘柄は「検討」止まり。買い時を絞るための条件。
- 安定性が STABILITY_MIN 点、成長性が GROWTH_MIN 点に届かない銘柄も、「買い時」にしない(balance_gate)。
  割安でも、配当や財務が不安定、または成長しない銘柄を、除くため。使える指標が少ない(配点の40%未満)ときは、判定しない。
- 時価総額が BUY_MIN_MARKET_CAP(500億円)未満の銘柄も、「買い時」にしない(size_limit)。小型の低流動株が、
  高利回りだけで買い時に偏るのを避けるため。時価総額が取れない銘柄は、この条件の対象外(除かない)。
- 株価の急落に、赤字・大きな減益・直近の減配が重なる銘柄(metrics の drop_weak)も、「買い時」にしない(drop_gate)。
  下がるほど割安の点が増えるので、業績の悪化で下がっている銘柄を、買い時と言わないため。
- データ信頼度(reliability): 採点に使えた指標の配点 ÷ 当てはまる指標の配点 = 取得率。「取得できなかった」指標と、
  「構造的に当てはまらない(対象外)」指標(金融業の自己資本比率・赤字のPER・無配のFCFカバーなど)は、区別する。
  取得率が MIN_RELIABILITY 未満、または、重要な指標のグループ(KEY_GROUPS)で1つも使えないときは、「買い時」にしない(data_gate)。
  欠損を除いて高スコアになった銘柄が、買い時に入らないようにするため。
"""
from typing import Callable, NamedTuple, Optional

# 判定は4つ(画面ではさらに、買い時かつ優良を「厳選」と呼ぶ。src/lib/wording.ts)。上から 買い時(70〜) / 検討(65〜) / 様子見(50〜) / 見送り(50未満)
LABEL_BUY, LABEL_CONSIDER, LABEL_WAIT, LABEL_PASS = "買い時", "検討", "様子見", "見送り"
THRESHOLD_BUY, THRESHOLD_CONSIDER, THRESHOLD_WAIT = 70, 65, 50   # 65と50は経験則(検証できていない)
WARNING_CAP = THRESHOLD_BUY - 1
BUY_MIN_MARKET_CAP = 500e8   # 買い時にする時価総額の下限(円)=500億円
STABILITY_MIN, GROWTH_MIN = 50, 40   # 「買い時」にするための、安定性・成長性の点数(0〜100)の下限(経験則。検証できていない)
GATE_MIN_AVAILABLE = 0.4   # 安定性・成長性の判定は、使える指標の配点が、満点の40%以上あるときだけ行う

YIELD, VALUATION, TIMING, STABILITY, HEALTH, MARKET, GROWTH, QUALITY = (
    "yield", "valuation", "timing", "stability", "health", "market", "growth", "quality")
CATEGORY_LABELS = {
    YIELD: "利回り(水準と過去比)", VALUATION: "株価の割安度(PER・PBR・株価位置・同業比)",
    TIMING: "タイミング(200日線・RSI・52週レンジ)",
    STABILITY: "配当の安定性(非減配・配当性向・黒字・CF)", HEALTH: "財務(有利子負債・流動比率・自己資本比率)",
    MARKET: "株価の安定性・流動性(株価の変動・売買代金)",
    GROWTH: "成長(配当・利益)", QUALITY: "収益性(ROE・利益率・EPS・売上成長)",
}


class Rule(NamedTuple):
    category: str
    max_pts: int
    pts: int
    ok: bool
    text: str


def _tier(value, tiers, default=0, reverse=False):
    """tiers=[(閾値, 点)] を先頭から評価。reverse=False: value>=閾値、True: value<=閾値。"""
    for th, pts in tiers:
        if (value <= th) if reverse else (value >= th):
            return pts
    return default


# --- 割安度(45) ---
# 過去比較の物差しで「割安」と数える基準(valuation_gate でも使う)
FAV_YIELD_POS = 70      # 利回りが、過去の上位30%に入る
FAV_VS_SELF = 0.85      # PER・PBRが、自身の過去中央値の85%以下
FAV_PRICE_POS = 30      # 株価が、10年レンジの下位30%


def _yield_blend(m) -> Optional[float]:
    """3年・5年・10年の利回りパーセンタイルの平均(取れた期間だけ)。"""
    vals = [v for v in (m.get("yield_pct_3y"), m.get("yield_pct_5y"), m.get("yield_percentile")) if v is not None]
    return sum(vals) / len(vals) if vals else None


# 利回りの水準(バックテストで、3〜5%が最も良かった。6%以上は加点しない)
YIELD_LEVEL_TIERS = [(3.0, 5.0, 13), (5.0, 6.0, 9), (2.5, 3.0, 6), (6.0, 8.0, 4), (2.0, 2.5, 2)]


def _yield_level(m) -> Optional[Rule]:
    y = m.get("yield")
    if y is None:
        return None
    pts = next((p for lo, hi, p in YIELD_LEVEL_TIERS if lo <= y < hi), 0)
    return Rule(YIELD, 13, pts, 3.0 <= y < 6.0,
                f"利回りの水準: {y:.2f}%(3〜5%が最も高評価。6%以上は、減配リスクの面から加点しない)")


def _yield_position(m) -> Optional[Rule]:
    blend = _yield_blend(m)
    if blend is None:
        return None
    pts = _tier(blend, [(80, 4), (70, 3), (60, 2), (50, 1)])
    parts = " / ".join(f"{n} 上位{100 - v:.0f}%" for n, v in
                       (("3年", m.get("yield_pct_3y")), ("5年", m.get("yield_pct_5y")),
                        (f"{m['yield_years']:g}年" if m.get("yield_years") else "10年", m.get("yield_percentile")))
                       if v is not None)
    return Rule(YIELD, 4, pts, blend >= FAV_YIELD_POS, f"利回りの位置: {parts}(平均 {m['yield_avg']:.2f}%)")


def _per_vs_self(m) -> Optional[Rule]:
    r = m.get("per_vs_self")
    if r is None:
        return None
    pts = _tier(r, [(0.7, 7), (0.85, 5), (1.0, 3), (1.15, 1)], reverse=True)
    return Rule(VALUATION, 7, pts, r <= FAV_VS_SELF,
                f"PERは自身の過去{m['per_hist_n']}期の中央値({m['per_median']:.1f}倍)の{r:.2f}倍")


def _pbr_vs_self(m) -> Optional[Rule]:
    r = m.get("pbr_vs_self")
    if r is None:
        return None
    pts = _tier(r, [(0.7, 5), (0.85, 4), (1.0, 2), (1.15, 1)], reverse=True)
    return Rule(VALUATION, 5, pts, r <= FAV_VS_SELF,
                f"PBRは自身の過去{m['pbr_hist_n']}期の中央値({m['pbr_median']:.2f}倍)の{r:.2f}倍")


def _price_position(m) -> Optional[Rule]:
    pos, dd = m.get("price_pos"), m.get("drawdown_3y")
    if pos is None and dd is None:
        return None
    pts = (_tier(pos, [(30, 3), (50, 2), (70, 1)], reverse=True) if pos is not None else 0) \
        + (_tier(dd, [(-30, 3), (-20, 2), (-10, 1)], reverse=True) if dd is not None else 0)
    parts = []
    if pos is not None:
        parts.append(f"10年レンジの下から{pos:.0f}%")
    if dd is not None:
        parts.append(f"3年高値から{dd:+.0f}%")
    return Rule(VALUATION, 6, pts, pos is not None and pos <= FAV_PRICE_POS, "株価位置: " + " / ".join(parts))


def _per(m) -> Optional[Rule]:
    per = m.get("per")
    if not per or per <= 0:
        return None
    pts = _tier(per, [(12, 3), (15, 2), (20, 1)], reverse=True)
    return Rule(VALUATION, 3, pts, per <= 15, f"PER {per:.1f}倍(15倍以下で割安目安)")


def _pbr(m) -> Optional[Rule]:
    pbr = m.get("pbr")
    if not pbr or pbr <= 0:
        return None
    pts = _tier(pbr, [(1.0, 3), (1.5, 1)], reverse=True)       # 1倍以下で満点(割安)。1.5倍以下は、一部だけ
    return Rule(VALUATION, 3, pts, pbr <= 1.0, f"PBR {pbr:.2f}倍(1倍以下で割安目安)")


def _sector_relative(m) -> Optional[Rule]:
    rel = [v for v in (m.get("per_vs_sector"), m.get("pbr_vs_sector")) if v is not None]
    if not rel:
        return None
    avg = sum(rel) / len(rel)
    per, pbr = m.get("per_vs_sector"), m.get("pbr_vs_sector")
    parts = " / ".join(f"{n} {v:.2f}倍" for n, v in (("PER", per), ("PBR", pbr)) if v is not None)
    srcs = {m.get(f"{k}_sector_src") for k, v in (("per", per), ("pbr", pbr)) if v is not None}
    if srcs == {"東証"}:
        # 東証の業種の平均は、市場全体(利益の小さい成長株も含む)の水準なので、高配当株は、中央値(高配当株どうし)より、低く出やすい。
        # 倍率の段階を、0.8倍ぶん下げて、点を取る銘柄の割合が、中央値のときと同じくらいになるようにしている(2026-12、実データで確認)
        tiers, ok_at = [(0.6, 4), (0.8, 3), (1.0, 1)], 0.8
        text = f"業種平均比 {parts}(東証が公表する、同じ市場・業種の平均と比べて。0.8倍以下で割安の目安)"
    else:
        tiers, ok_at = [(0.8, 4), (1.0, 3), (1.2, 1)], 1.0
        text = f"同業中央値比 {parts}(同じ業種の高配当株の中央値と比べて。1倍未満は同業より割安)"
    return Rule(VALUATION, 4, _tier(avg, tiers, reverse=True), avg <= ok_at, text)


# --- 配当の安定性(13) ---
def _nocut(m) -> Rule:
    ns = m.get("nocut_years", 0)
    return Rule(STABILITY, 3, _tier(ns, [(10, 3), (5, 2), (3, 1)]), ns >= 5, f"非減配 {ns}年")


def _payout(m) -> Optional[Rule]:
    po = m.get("payout")
    if po is None or po <= 0:
        return None
    pts = _tier(po, [(40, 5), (50, 4), (70, 2), (90, 1)], reverse=True)   # 優良の上限(50%)と、そろえる
    return Rule(STABILITY, 5, pts, po <= 50, f"配当性向 {po:.0f}%(50%以下で余力あり)")


def _earnings_stable(m) -> Optional[Rule]:
    st = m.get("earnings_stable")
    if st is None:
        return None
    return Rule(STABILITY, 4, 4 if st else 0, st, "直近4〜5期の純利益は、すべてプラス(黒字)" if st else "直近4〜5期の純利益に、マイナス(赤字)の期がある")


def _increase(m) -> Rule:
    n = m.get("increase_years", 0)
    return Rule(GROWTH, 1, _tier(n, [(3, 1)]), n >= 3, f"連続増配 {n}年")


# --- 財務健全性(8) ---
def _debt_to_equity(m) -> Optional[Rule]:
    v = m.get("debt_to_equity")
    if v is None or v < 0:
        return None
    return Rule(HEALTH, 4, _tier(v, [(50, 4), (100, 3), (200, 1)], reverse=True), v <= 100, f"有利子負債/自己資本 {v:.0f}%(100%以下が目安)")


def _current_ratio(m) -> Optional[Rule]:
    v = m.get("current_ratio")
    if v is None or v <= 0:
        return None
    return Rule(HEALTH, 4, _tier(v, [(1.5, 4), (1.0, 2), (0.8, 1)]), v >= 1.0, f"流動比率 {v:.2f}(1以上で短期の支払い余力あり)")


def _equity_ratio(m) -> Optional[Rule]:
    v = m.get("equity_ratio")
    if v is None:
        return None
    pts = _tier(v, [(50, 3), (35, 2), (20, 1)])
    return Rule(HEALTH, 3, pts, v >= 40, f"自己資本比率 {v:.0f}%(40%以上で財務に余裕。金融業は対象外)")


# --- 配当のキャッシュ裏付け ---
def _fcf_coverage(m) -> Optional[Rule]:
    """直近3〜4期のフリーCF合計 ÷ 配当合計(複数年)を優先して見る。単年だけがマイナスでも、合計で賄えていれば、大きくは減点しない。
    複数年が取れない銘柄だけ、直近1年の値で見る"""
    mu = m.get("fcf_cover_multi")
    if mu:
        v = mu["ratio"]
        pts = 8 if v >= 2 else 6 if v >= 1.2 else 3 if v >= 1 else 0
        neg = f"、うちFCFがマイナスの年が{mu['negative_years']}期" if mu["negative_years"] else ""
        return Rule(STABILITY, 8, pts, v >= 1, f"フリーCFによる配当カバー {v:.1f}倍(直近{mu['years']}期の合計{neg}。1倍以上で配当を賄えている)")
    v = m.get("fcf_coverage")
    if v is None:
        return None
    pts = 8 if v >= 2 else 6 if v >= 1.2 else 3 if v >= 1 else 0
    return Rule(STABILITY, 8, pts, v >= 1, f"フリーCFによる配当カバー {v:.1f}倍(直近1年。1倍以上で配当を賄えている)")


def _opcf_cover(m) -> Optional[Rule]:
    """営業CF ÷ 配当の支払額(直近の決算期)。フリーCFは、設備投資の多い年に赤字に振れるので、本業の稼ぎで配当を払えているかを、
    営業CFで見る。金融業(営業CFの見方が違う)・無配・営業CFが取れない銘柄は、対象外(None)"""
    v = m.get("cash_div_cover")
    if v is None or m.get("is_financial"):
        return None
    pts = 8 if v >= 3 else 6 if v >= 2 else 4 if v >= 1.2 else 2 if v >= 1 else 0
    return Rule(STABILITY, 8, pts, v >= 1, f"営業CFによる配当カバー {v:.1f}倍(直近の決算期の営業CF ÷ 配当の支払額。1倍以上で、本業の稼ぎで配当を払えている)")


# --- 成長性(8) ---
def _dividend_cagr(m) -> Optional[Rule]:
    g = m.get("dividend_cagr")
    if g is None:
        return None
    return Rule(GROWTH, 3, _tier(g, [(7, 3), (3, 2), (0, 1)]), g >= 3, f"配当の年平均成長率 {g:+.1f}%")


def _revenue_growth(m) -> Optional[Rule]:
    g = m.get("revenue_growth")
    if g is None:
        return None
    return Rule(QUALITY, 2, _tier(g, [(5, 2), (0, 1)]), g >= 0, f"売上成長 {g:+.1f}%")


def _earnings_growth(m) -> Optional[Rule]:
    g = m.get("earnings_growth")
    if g is None:
        return None
    return Rule(GROWTH, 3, _tier(g, [(10, 3), (0, 2)]), g >= 0, f"利益成長 {g:+.1f}%")


def _eps_cagr(m) -> Optional[Rule]:
    g = m.get("eps_cagr")
    if g is None:
        return None
    n = m.get("eps_years")
    return Rule(QUALITY, 5, _tier(g, [(10, 5), (5, 4), (2, 3), (0, 1)]), g >= 3,
                f"EPS(1株利益)の年平均成長率 {g:+.1f}%" + (f"(直近{n}期の概算)" if n else ""))


# --- 収益性 ---
def _roe(m) -> Optional[Rule]:
    v = m.get("roe")
    if v is None:
        return None
    return Rule(QUALITY, 4, _tier(v, [(10, 4), (8, 3), (5, 1)]), v >= 8, f"ROE {v:.1f}%(8%以上が目安)")


def _op_margin(m) -> Optional[Rule]:
    v = m.get("op_margin")
    if v is None:
        return None
    return Rule(QUALITY, 2, _tier(v, [(10, 2), (5, 1)]), v >= 5, f"営業利益率 {v:.1f}%")


# --- タイミング(8) ---
def _ma200(m) -> Optional[Rule]:
    dev = m.get("ma200_dev")
    if dev is None:
        return None
    return Rule(TIMING, 3, _tier(dev, [(-5, 3), (0, 2), (10, 1)], reverse=True), dev <= 0, f"株価は200日移動平均比 {dev:+.1f}%")


def _rsi(m) -> Optional[Rule]:
    v = m.get("rsi14")
    if v is None:
        return None
    return Rule(TIMING, 3, _tier(v, [(30, 3), (40, 2), (50, 1)], reverse=True), v <= 40, f"RSI(14日) {v:.0f}(30以下は売られすぎの目安)")


def _pos52(m) -> Optional[Rule]:
    pos = m.get("pos52")
    if pos is None:
        return None
    return Rule(TIMING, 2, _tier(pos, [(30, 2), (60, 1)], reverse=True), pos <= 60, f"52週レンジの下から {pos:.0f}%の位置")


# --- 株価の安定性・流動性(4) ---
def _volatility(m) -> Optional[Rule]:
    v = m.get("volatility")
    if v is None:
        return None
    return Rule(MARKET, 2, _tier(v, [(20, 2), (30, 1)], reverse=True), v <= 30, f"株価の年率変動 {v:.0f}%(30%以下で安定)")


def _liquidity(m) -> Optional[Rule]:
    t = m.get("avg_turnover")
    if t is None:
        return None
    pts = 2 if t >= 1e8 else 1 if t >= 3e7 else 0
    return Rule(MARKET, 2, pts, t >= 3e7, f"1日平均売買代金 {t / 1e8:.2f}億円(3,000万円以上で売買しやすい)")


RULES: list[Callable[[dict], Optional[Rule]]] = [
    _yield_level, _yield_position, _per_vs_self, _pbr_vs_self, _price_position, _per, _pbr, _sector_relative,
    _nocut, _payout, _earnings_stable, _increase,
    _debt_to_equity, _current_ratio, _equity_ratio,
    _fcf_coverage, _opcf_cover,
    _dividend_cagr, _revenue_growth, _earnings_growth, _eps_cagr,
    _roe, _op_margin,
    _ma200, _rsi, _pos52,
    _volatility, _liquidity,
]


# 各ルールの配点(満点)。ルール関数の中の点は、この満点に合わせて、比例して換算する。合計100。
WEIGHTS = {
    # 割安度 40 = 利回り 15 + 株価の割安度 16 + タイミング 9
    "_yield_level": 10, "_yield_position": 5,
    "_per_vs_self": 4, "_pbr_vs_self": 3, "_price_position": 3, "_per": 2, "_pbr": 2, "_sector_relative": 2,
    "_ma200": 4, "_rsi": 3, "_pos52": 2,
    # 安定性 30 = 配当の安定性 18 + 財務・流動性 12
    "_nocut": 4, "_payout": 5, "_earnings_stable": 3, "_fcf_coverage": 3, "_opcf_cover": 3,
    "_debt_to_equity": 3, "_current_ratio": 2, "_equity_ratio": 3, "_volatility": 2, "_liquidity": 2,
    # 成長性 30 = 成長(配当・利益) 12 + 収益性 18
    "_dividend_cagr": 5, "_increase": 3, "_earnings_growth": 4,
    "_roe": 6, "_op_margin": 4, "_eps_cagr": 5, "_revenue_growth": 3,
}
# 観点(カテゴリ)の付け替えが必要なときは、ここに書く(ルールの観点は、各関数の Rule(...) の第1引数)
CATEGORY_OF: dict = {}
# 3つの点数。(キー, 表示名, 含む観点)
GROUPS = [
    ("value", "割安度", (YIELD, VALUATION, TIMING)),
    ("stability", "安定性", (STABILITY, HEALTH, MARKET)),
    ("growth", "成長性", (GROWTH, QUALITY)),
]
GROUP_NOMINAL = {"value": 40, "stability": 30, "growth": 30}   # 各点数の満点(WEIGHTS の合計)

# 成長性(30点)の内訳。「増配されるか」に直接効く4つ(配当の成長・連続増配・利益成長・EPS成長。計17点)と、事業の質の3つ(ROE・営業利益率・売上成長。計13点)に分けて見せる。
# 見せるだけで、点・判定は、動かさない。「増配の見込み」の点の帯ごとに、その後の増配の割合を、毎日の記録(ライブ検証)で測る(livecheck)。
GROWTH_PARTS = (
    ("outlook", "増配の見込み", ("_dividend_cagr", "_increase", "_earnings_growth", "_eps_cagr")),
    ("quality", "事業の質", ("_roe", "_op_margin", "_revenue_growth")),
)
OUTLOOK_RULES = GROWTH_PARTS[0][2]
OUTLOOK_MIN_AVAILABLE = 0.5      # 使えた配点が、これ(割合)未満なら、見込みの点は出さない(取れない指標で、帯を決めない)
OUTLOOK_BANDS = (50, 80)         # 見込みの点が、50未満=低、50〜79=中、80以上=高(1022銘柄の分布: 25%が53・中央値76・75%が92)


def part_score(pts: dict, names: tuple) -> tuple:
    """pts は、{ルール名: 点}(取れたルールだけ)。names のルールの点を、使えたルールの満点で割って、0〜100にする。
    戻り値は (点 または None, 使えた配点の割合)。1つも使えなければ (None, 0.0)。"""
    avail = sum(WEIGHTS[n] for n in names if n in pts)
    nominal = sum(WEIGHTS[n] for n in names)
    if not avail:
        return None, 0.0
    return round(sum(pts[n] for n in names if n in pts) / avail * 100), round(avail / nominal, 2)


# 各ルールの(観点, 画面に出す指標名)。取得できず採点から外れた指標を、詳細画面で示すために使う
RULE_INFO = {
    "_yield_level": (YIELD, "利回りの水準"), "_yield_position": (YIELD, "利回りの位置(過去比)"),
    "_per_vs_self": (VALUATION, "PERの自己履歴比"), "_pbr_vs_self": (VALUATION, "PBRの自己履歴比"),
    "_price_position": (VALUATION, "株価位置"), "_per": (VALUATION, "PER"), "_pbr": (VALUATION, "PBR"),
    "_sector_relative": (VALUATION, "同業比"), "_ma200": (TIMING, "200日移動平均との乖離"),
    "_rsi": (TIMING, "RSI(14日)"), "_pos52": (TIMING, "52週レンジ内の位置"),
    "_nocut": (STABILITY, "非減配年数"), "_payout": (STABILITY, "配当性向"),
    "_earnings_stable": (STABILITY, "純利益の黒字継続"), "_fcf_coverage": (STABILITY, "フリーCFの配当カバー"),
    "_opcf_cover": (STABILITY, "営業CFの配当カバー"),
    "_debt_to_equity": (HEALTH, "有利子負債/自己資本"), "_current_ratio": (HEALTH, "流動比率"),
    "_equity_ratio": (HEALTH, "自己資本比率"), "_volatility": (MARKET, "株価の変動"), "_liquidity": (MARKET, "売買代金"),
    "_dividend_cagr": (GROWTH, "配当の年平均成長率"), "_increase": (GROWTH, "連続増配"), "_earnings_growth": (GROWTH, "利益成長"),
    "_roe": (QUALITY, "ROE"), "_op_margin": (QUALITY, "営業利益率"),
    "_eps_cagr": (QUALITY, "EPSの成長"), "_revenue_growth": (QUALITY, "売上成長"),
}


def _scaled(rule_fn, m) -> Optional[Rule]:
    """ルール関数の結果を、WEIGHTS の満点に比例して換算し、観点を付け替える。"""
    r = rule_fn(m)
    if r is None:
        return None
    name = rule_fn.__name__
    w = WEIGHTS[name]
    return Rule(CATEGORY_OF.get(name, r.category), w, round(r.pts / r.max_pts * w, 2), r.ok, r.text)


def warnings_for(m: dict) -> list[str]:
    """買い時と判定してはいけない危険信号。"""
    w = []
    po = m.get("payout")
    if po is not None and po > 100:
        w.append(f"配当性向が{po:.0f}%と100%超: 配当が利益で賄えていません")
    y = m.get("yield")
    if y is not None and y > 8:
        w.append(f"利回りが{y:.1f}%と高水準: 減配リスクや一時的な要因の可能性があります")
    if m.get("latest_loss"):
        w.append("直近の決算期の純利益がマイナス(赤字)です")
    if m.get("nocut_years", 0) < 3 and m.get("annual_years", 0) >= 4:
        w.append("直近3年以内に減配があります")
    t = m.get("avg_turnover")
    if t is not None and t < 1e7:
        w.append(f"1日平均売買代金が{t / 1e4:.0f}万円と小さく、売買しにくい可能性があります")
    w.extend(m.get("risk_warnings") or [])       # 配当性向の急上昇・営業CFの悪化・予想配当の低下(pipeline/risk.py)
    return w


GATE_MIN_FAVORABLE = 2

# 買い時の判定に必要な、重要な指標のグループ。どのグループも、当てはまる指標のうち1つ以上が使えていること
KEY_GROUPS = {
    "利回り": ("_yield_level", "_yield_position"),
    "配当の持続性": ("_payout", "_fcf_coverage", "_earnings_stable"),
    "財務": ("_equity_ratio", "_debt_to_equity", "_current_ratio"),
    "株価の割安度": ("_per", "_pbr", "_per_vs_self", "_pbr_vs_self", "_price_position"),
}
MIN_RELIABILITY = 0.6      # 取得率(使えた指標の配点 ÷ 当てはまる指標の配点)の下限。これ未満は「買い時」にしない(経験則。検証できていない)
RELIABILITY_HIGH = 0.85    # 取得率が、これ以上で、重要な指標が揃っていれば、信頼度「高」


def not_applicable(name: str, m: dict) -> Optional[str]:
    """取得できなかった指標のうち、構造的に当てはまらないもの(対象外)の理由。取得失敗(欠損)なら None"""
    if m.get("is_financial") and name in ("_equity_ratio", "_debt_to_equity", "_current_ratio", "_fcf_coverage", "_opcf_cover"):
        return "金融業(銀行・保険・証券など)は、財務の見方が違う"
    if name in ("_fcf_coverage", "_opcf_cover") and not m.get("ttm_dividend"):
        return "無配(直近12か月の配当がない)"
    if m.get("latest_loss") and name in ("_per", "_per_vs_self", "_payout"):
        return "赤字(利益がマイナス)のため、意味がない"
    return None


def reliability(done: set, m: dict) -> dict:
    """データ信頼度。取得率・取得できなかった指標・対象外の指標(理由つき)・重要な指標が揃っているか。"""
    na = {n: r for n in RULE_INFO if n not in done and (r := not_applicable(n, m))}
    missing = [n for n in RULE_INFO if n not in done and n not in na]
    applicable = sum(WEIGHTS[n] for n in RULE_INFO if n not in na)
    rate = round(sum(WEIGHTS[n] for n in done) / applicable, 2) if applicable else 0.0
    key_missing = [g for g, names in KEY_GROUPS.items()
                   if any(n not in na for n in names) and not any(n in done for n in names)]
    level = "低" if rate < MIN_RELIABILITY or key_missing else "高" if rate >= RELIABILITY_HIGH else "中"
    return {
        "rate": rate, "level": level, "key_missing": key_missing,
        "missing": [RULE_INFO[n][1] for n in missing],
        "na": [{"name": RULE_INFO[n][1], "reason": r} for n, r in na.items()],
        "passed": rate >= MIN_RELIABILITY and not key_missing,
    }


def valuation_gate(m: dict) -> dict:
    """過去比較の物差し(利回り・PER・PBR・株価位置)のうち、割安を示すものが2つ以上あるか。

    使える物差しが1つしかない場合はそれが割安なら通す。1つもなければ通さない(新規上場などで過去比較ができない)。
    """
    blend, per_r, pbr_r, pos = _yield_blend(m), m.get("per_vs_self"), m.get("pbr_vs_self"), m.get("price_pos")
    checks = [
        ("利回り", None if blend is None else blend >= FAV_YIELD_POS),
        ("PER", None if per_r is None else per_r <= FAV_VS_SELF),
        ("PBR", None if pbr_r is None else pbr_r <= FAV_VS_SELF),
        ("株価位置", None if pos is None else pos <= FAV_PRICE_POS),
    ]
    avail = [(n, ok) for n, ok in checks if ok is not None]
    favorable = [n for n, ok in avail if ok]
    need = min(GATE_MIN_FAVORABLE, len(avail))
    passed = bool(avail) and len(favorable) >= need
    return {"passed": passed, "favorable": favorable, "available": [n for n, _ in avail], "need": need}


def size_limit(m: dict) -> dict:
    """時価総額が下限未満なら limited=True(買い時にしない)。取れない(None)ときは、除かない。"""
    cap = m.get("market_cap")
    return {"limited": cap is not None and cap < BUY_MIN_MARKET_CAP, "market_cap": cap, "min": BUY_MIN_MARKET_CAP}


def label_for(score: int) -> str:
    if score >= THRESHOLD_BUY:
        return LABEL_BUY
    if score >= THRESHOLD_CONSIDER:
        return LABEL_CONSIDER
    return LABEL_WAIT if score >= THRESHOLD_WAIT else LABEL_PASS


def group_scores(rules: list) -> list:
    """3つの点数。使えたルールの満点で正規化(欠損で不利にしない)。available は、使えたルールの配点の割合。"""
    out = []
    for key, label, cats in GROUPS:
        rs = [r for r in rules if r.category in cats]
        avail = sum(r.max_pts for r in rs)
        out.append({"key": key, "label": label, "score": round(sum(r.pts for r in rs) / avail * 100) if avail else None,
                    "available": round(avail / GROUP_NOMINAL[key], 2), "categories": list(cats)})
    return out


def balance_gate(groups: list) -> dict:
    """安定性・成長性が、下限に届いているか。使える指標が少なければ、その項目は判定しない。"""
    need = {"stability": STABILITY_MIN, "growth": GROWTH_MIN}
    failed = [g["label"] for g in groups if g["key"] in need and g["score"] is not None
              and g["available"] >= GATE_MIN_AVAILABLE and g["score"] < need[g["key"]]]
    return {"passed": not failed, "failed": failed, "need": need}


def buy_signal(m: dict, cut_level: Optional[str] = None) -> dict:
    """{score, label, reasons, categories, groups, warnings}。投資助言ではなく目安。
    cut_level は、減配リスクの低・中・高(pipeline/cutrisk.py)。「高」のときは、警告などと同じく、点数に上限(69)を掛け、「買い時」にしない(素点は変えない)。"""
    evaluated = [(rule.__name__, _scaled(rule, m)) for rule in RULES]
    rules = [r for _, r in evaluated if r]
    rule_ids = [name for name, r in evaluated if r]          # rules と同じ並び。判定の根拠に、ルールの識別子(関数名)を付ける(ライブ検証の記録で、項目ごとの点を、後から追えるように)
    total = sum(r.max_pts for r in rules)
    raw = round(sum(r.pts for r in rules) / total * 100) if total else 0
    warnings = warnings_for(m)
    gate = valuation_gate(m)
    size = size_limit(m)
    groups = group_scores(rules)
    bal = balance_gate(groups)
    done = {name for name, r in evaluated if r}
    rel = reliability(done, m)
    cut = {"limited": cut_level == "高"}
    drop = {"limited": bool(m.get("drop_weak"))}
    pts_by_name = {name: r.pts for name, r in evaluated if r}
    parts = []
    for key, label, names in GROWTH_PARTS:
        sc, av = part_score(pts_by_name, names)
        parts.append({"key": key, "label": label, "score": sc, "available": av})
    score = min(raw, WARNING_CAP) if (warnings or not gate["passed"] or size["limited"] or not bal["passed"] or not rel["passed"] or cut["limited"] or drop["limited"]) else raw
    categories = []
    missing: dict = {}
    for name, (cat, label) in RULE_INFO.items():
        if name not in done and label in rel["missing"]:
            missing.setdefault(cat, []).append(label)   # 取得できず、採点から外れた指標(対象外は含めない)
    for key, label in CATEGORY_LABELS.items():
        rs = [r for r in rules if r.category == key]
        if rs:
            mx = sum(r.max_pts for r in rs)
            categories.append({"key": key, "label": label, "score": round(sum(r.pts for r in rs)), "max": round(mx),
                               "pct": round(sum(r.pts for r in rs) / mx * 100) if mx else None,
                               "missing": missing.get(key, [])})
    return {
        "score": score, "label": label_for(score), "raw_score": raw,
        "reasons": [{"id": i, "ok": r.ok, "text": r.text, "category": r.category, "pts": round(r.pts, 1), "max": r.max_pts}
                    for i, r in zip(rule_ids, rules)],
        "categories": categories, "groups": groups, "warnings": warnings, "gate": gate, "size_limit": size, "balance_gate": bal,
        "reliability": rel, "cut_risk_gate": cut, "drop_gate": drop, "growth_parts": parts,
    }
