"""ウォッチ銘柄の分析用チェックリスト(10項目)。総合スコアとは別で、採点には使わない。

配当・割安(4)、収益性・成長性(3)、財務健全性(3)の10項目を、○(満たす)・×(満たさない)・-(判定できない)で返す。
基準の値は、下の定数。画面と README の説明も、これに合わせる。
"""

MIN_YIELD = 3.75            # ① 税引前の配当利回り(%)
PBR_RANGE = (0.5, 1.5)      # ② PBR(倍)
POLICY_MIN_NOCUT = 10       # ③ 配当方針のメモがあり、非減配がこの年数以上
MIN_COVER_YEARS = 5         # ④ 調整後利益剰余金・修正ネットキャッシュが、配当総額の何年分あるか(両方)
MIN_OP_MARGIN = 10          # ⑥ 売上高営業利益率(%)
MIN_EQUITY_RATIO = 50       # ⑧ 自己資本比率(%)
MIN_CURRENT_RATIO = 2.0     # ⑨ 流動比率(2.0倍=200%)
MIN_CASH_RATIO = 15         # ⑩ 総資産に占める現金等の割合(%)。上昇傾向もあわせて見る
TREND_MIN_POINTS = 3        # 上昇傾向を見るのに必要な決算期の数(取れるのは直近4〜5期)
INVEST_HAIRCUT = 0.7        # 修正ネットキャッシュで、投資有価証券を割り引く率

LABELS = [
    "配当利回り3.75%以上", "PBR 0.5〜1.5倍", "配当方針が明確で、減配せず還元", "配当の継続力(年数)",
    "売上高が上昇トレンド", "売上高営業利益率10%以上", "EPS・BPSが上昇トレンド",
    "自己資本比率50%以上", "流動比率200%以上", "現金等の割合が高く、上昇傾向",
]


def _num(v):
    return v if isinstance(v, (int, float)) and v == v else None


def trend_up(values, min_points=TREND_MIN_POINTS):
    """時系列(古い→新しい)が上昇傾向か。回帰直線の傾きが正で、最後が最初より大きいとき True。足りなければ None。"""
    v = [x for x in values if _num(x) is not None]
    if len(v) < min_points:
        return None
    n = len(v)
    mx, my = (n - 1) / 2, sum(v) / n
    slope = sum((i - mx) * (y - my) for i, y in enumerate(v)) / sum((i - mx) ** 2 for i in range(n))
    return slope > 0 and v[-1] > v[0]


def _item(n, ok, value, note=""):
    return {"n": n, "label": LABELS[n - 1], "ok": ok, "value": value, "note": note}


def _arrow(t):
    return "↑" if t else "↓" if t is False else "?"


def build_checklist(raw, m):
    """raw: 取得した生データ、m: build() が作った指標。10項目の結果(リスト)を返す。"""
    from .metrics import with_eps     # 循環 import を避けるため、ここで読む
    fin = raw.get("financials") or []
    bal = sorted(raw.get("balance") or [], key=lambda b: b.get("period_end") or "")
    out = []
    y = _num(m.get("yield"))
    out.append(_item(1, None if y is None else y >= MIN_YIELD, "-" if y is None else f"{y:.2f}%"))
    pbr = _num(m.get("pbr"))
    out.append(_item(2, None if pbr is None else PBR_RANGE[0] <= pbr <= PBR_RANGE[1], "-" if pbr is None else f"{pbr:.2f}倍",
                     "0.5倍未満は、業績悪化のリスクも警戒" if pbr is not None and pbr < PBR_RANGE[0] else ""))
    policy, nocut = (raw.get("policy") or "").strip(), m.get("nocut_years") or 0
    if not policy:
        out.append(_item(3, None, "方針メモなし", "tickers.json に配当方針のメモがない(手動入力)"))
    else:
        kind = raw.get("policy_type")      # 方針の種類(累進配当・配当性向目標など)。なければ「方針あり」とだけ出す
        kind = kind if kind and kind != "未確認" else "方針あり"
        target = (raw.get("policy_target") or "").strip()
        out.append(_item(3, nocut >= POLICY_MIN_NOCUT, f"{kind}・非減配{nocut}年", f"目標: {target}" if target else ""))
    out.append(_cover_item(raw, m, bal))
    rev = [_num(f.get("revenue")) for f in sorted(fin, key=lambda f: f.get("period_end") or "")]
    t = trend_up(rev)
    out.append(_item(5, t, "-" if t is None else f"{_arrow(t)}({len([v for v in rev if v is not None])}期)"))
    om = _num(m.get("op_margin"))
    out.append(_item(6, None if om is None else om >= MIN_OP_MARGIN, "-" if om is None else f"{om:.1f}%"))
    eps = [_num(f.get("eps")) for f in sorted(with_eps(fin, bal), key=lambda f: f.get("period_end") or "")]
    bps = [(b["equity"] / b["shares"]) if _num(b.get("equity")) is not None and b.get("shares") else None for b in bal]
    te, tb = trend_up(eps), trend_up(bps)
    ok7 = None if te is None or tb is None else (te and tb)
    out.append(_item(7, ok7, f"EPS{_arrow(te)} BPS{_arrow(tb)}"))
    er = _num(m.get("equity_ratio"))
    out.append(_item(8, None if er is None else er >= MIN_EQUITY_RATIO, "-" if er is None else f"{er:.0f}%",
                     "金融業は対象外" if er is None else ""))
    cr = _num(m.get("current_ratio"))
    out.append(_item(9, None if cr is None else cr >= MIN_CURRENT_RATIO, "-" if cr is None else f"{cr * 100:.0f}%"))
    series = [(b["cash"] / b["assets"] * 100) if _num(b.get("cash")) is not None and b.get("assets") else None for b in bal]
    latest = next((v for v in reversed(series) if v is not None), None)
    tr = trend_up(series)
    if latest is None:
        out.append(_item(10, None, "-"))
    else:
        ok10 = latest >= MIN_CASH_RATIO and tr is True if tr is not None else None if latest >= MIN_CASH_RATIO else False
        out.append(_item(10, ok10, f"{latest:.0f}%{_arrow(tr) if tr is not None else ''}"))
    return out


def _cover_item(raw, m, bal):
    """④ 調整後利益剰余金(利益剰余金で代用)と修正ネットキャッシュが、配当総額の何年分あるか。"""
    cfs = sorted((r for r in raw.get("cashflow") or [] if r.get("period_end")), key=lambda r: r["period_end"])
    div = _num(cfs[-1].get("div_paid")) if cfs else None
    if not div:
        ttm, sh = _num(m.get("ttm_dividend")), _num((raw.get("fundamentals") or {}).get("shares"))
        div = ttm * sh if ttm and sh else None
    b = bal[-1] if bal else {}
    re_, ca, li = _num(b.get("retained")), _num(b.get("cur_assets")), _num(b.get("liabilities"))
    inv = _num(b.get("invest")) or 0
    if not div or div <= 0 or re_ is None:
        return _item(4, None, "-", "配当総額・利益剰余金が取れない(取得データの更新後に表示)")
    y1 = re_ / div
    y2 = (ca + INVEST_HAIRCUT * inv - li) / div if ca is not None and li is not None else None
    if y2 is None:
        return _item(4, None, f"剰余金{y1:.1f}年", "修正ネットキャッシュが計算できない")
    return _item(4, y1 >= MIN_COVER_YEARS and y2 >= MIN_COVER_YEARS, f"剰余金{y1:.1f}年・NC{y2:.1f}年")
