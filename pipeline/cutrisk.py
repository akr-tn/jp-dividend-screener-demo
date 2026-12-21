"""減配リスク: 「この会社は、配当を減らす可能性が、どれくらいあるか」を、低・中・高で出す。

買い時の点数(割安さ・安定性・成長性)とは別の軸。このアプリの目的は「長く持てる優良な高配当株」なので、
安いかどうかより、減らされないかどうかを、先に見るために作った。
決算の数字と、会社の予想・方針から、決まったルールで足し引きするだけ(予測モデルではない)。
当たっているかは、毎日の記録(ライブ検証)で、実際の減配と突き合わせて測る(docs/PLAN.md)。

足す(危険): 配当性向が高い / 赤字 / 直近3年以内の減配 / 営業CFが配当を賄えていない /
            会社予想の配当が実績より低い / 営業CF・配当性向の悪化 / 直近の四半期が大幅な減益・赤字 /
            自己資本比率が低い / 利回りが高すぎる(市場が減配を織り込んでいる可能性)
引く(安心): 無借金・実質無借金 / 累進配当などの方針 / 連続増配が長い
"""
from __future__ import annotations

LEVELS = ("低", "中", "高")
MIN_CHECKS = 3          # 判定に使えた観点が、これ未満なら「判定不可」(根拠が足りないのに、低と言わない)


def _f(fid: str, text: str, pts: int) -> dict:
    return {"id": fid, "text": text, "pts": pts}


def _quarter_item(m: dict, key: str) -> dict:
    return (((m.get("quarter_yoy") or {}).get("items") or {}).get(key) or {})


def cut_risk(m: dict, policy_type: str | None = None) -> dict:
    """{level: 低/中/高/None, pts, checks, factors: [{id, text, pts}]}。pts がプラスは危険、マイナスは安心。"""
    fin = bool(m.get("is_financial"))
    out: list[dict] = []
    checks = 0

    po = m.get("payout")
    if po is not None:
        checks += 1
        if po > 300:      # 1000%などは、一時的な損失や、株式分割で実績のEPSがずれたデータの可能性がある(日本取引所G: 1014%)。重くは数えない
            out.append(_f("payout", f"配当性向が{po:.0f}%(特殊要因か、データのずれの可能性)", 2))
        elif po > 100:
            out.append(_f("payout", f"配当性向が{po:.0f}%(利益を超えて配当)", 3))
        elif po > 80:
            out.append(_f("payout", f"配当性向が{po:.0f}%と高い", 2))
        elif po > 60:
            out.append(_f("payout", f"配当性向が{po:.0f}%とやや高い", 1))

    if m.get("latest_loss") is not None:
        checks += 1
        if m["latest_loss"]:
            out.append(_f("loss", "直近の決算期が赤字", 3))

    if m.get("annual_years", 0) >= 4:
        checks += 1
        if m.get("nocut_years", 0) < 3:
            out.append(_f("recent_cut", "直近3年以内に減配している", 2))

    cover = m.get("cash_div_cover")
    if cover is not None and not fin:
        checks += 1
        if cover < 1:
            out.append(_f("cash_cover", f"営業CFが配当の{cover:.1f}倍(配当を賄えていない)", 3))
        elif cover < 1.5:
            out.append(_f("cash_cover", f"営業CFが配当の{cover:.1f}倍(余裕が小さい)", 1))

    fwd, ttm = m.get("fwd_dps"), m.get("ttm_dividend")
    if fwd is not None and ttm and not m.get("fwd_warn"):
        checks += 1
        if (1 - fwd / ttm) * 100 >= 10:
            out.append(_f("fwd_cut", f"会社予想の配当が、実績より{(1 - fwd / ttm) * 100:.0f}%低い", 3))

    n_rw = len(m.get("risk_warnings") or [])
    if n_rw:
        out.append(_f("warnings", f"配当の兆しの警告が{n_rw}件(配当性向の急上昇・営業CFの悪化など)", min(n_rw, 2)))

    ni, op = _quarter_item(m, "net_income"), _quarter_item(m, "op_income")
    q = (m.get("quarter_yoy") or {})
    if q and not q.get("stale"):
        checks += 1
        if ni.get("kind") in ("赤字転落", "赤字継続"):
            out.append(_f("quarter", "直近の四半期の純利益が赤字", 2))
        elif (ni.get("pct") is not None and ni["pct"] <= -30) or (op.get("pct") is not None and op["pct"] <= -30):
            out.append(_f("quarter", "直近の四半期が、前年比30%以上の減益", 1))

    er = m.get("equity_ratio")
    if er is not None and not fin and er < 20:
        out.append(_f("equity", f"自己資本比率が{er:.0f}%と低い", 1))

    y = m.get("yield")
    if y is not None and y > 8:
        out.append(_f("high_yield", f"利回りが{y:.1f}%と高い(市場が減配を織り込んでいる可能性)", 1))

    if m.get("debt_status") in ("無借金", "実質無借金"):
        out.append(_f("debt_free", f"{m['debt_status']}", -1))
    if policy_type == "累進配当":
        out.append(_f("policy", "会社が、減配しない方針(累進配当)を掲げている", -1))
    if (m.get("increase_years") or 0) >= 10:
        out.append(_f("streak", f"連続増配が{m['increase_years']}年", -1))

    pts = max(0, sum(f["pts"] for f in out))
    if checks < MIN_CHECKS:
        level = None
    else:
        level = "低" if pts <= 1 else "中" if pts <= 3 else "高"
    return {"level": level, "pts": pts, "checks": checks, "factors": out}
