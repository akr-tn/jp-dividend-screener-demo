"""採点には使わない参考情報(予想PER・次の権利落ち日・配当の現金支払い・総還元性向・アナリスト目標など)。

Yahoo の `info` と、年次のキャッシュフロー計算書から作る。取れなかった項目は None(画面では「-」)。
古い取得済みデータ(これらの項目が無い)でも動くように、すべて .get で読む。
"""
from datetime import date

FWD_WARN_PCT = 30    # 予想の年間配当が、実績(直近12か月)と、これ(%)以上違うときは、注意書きを付ける(特別配当・年度の変更・Yahooの誤りの可能性)
MIN_ANALYSTS = 3     # 目標株価は、アナリストが3人以上のときだけ表示する(1〜2人の予想は偏りやすい)


def _num(v):
    return v if isinstance(v, (int, float)) and v == v else None


def latest_cashflow(raw):
    """最新の決算期のキャッシュフロー(営業CF・配当の支払額・自社株買い・設備投資)。無ければ None。"""
    rows = [r for r in raw.get("cashflow") or [] if r.get("period_end")]
    return max(rows, key=lambda r: r["period_end"]) if rows else None


def forward_dividend(f, px, ttm):
    """Yahooの予想の年間配当から、(予想配当, 予想利回り%, 実績との差%, 差が大きいか)。取れなければ全部 None / False。

    予想利回りは、Yahooの dividendYield を使わず、予想配当 ÷ このアプリの株価で出す(株価の時点を、実績の利回りとそろえるため)。
    """
    dps = _num(f.get("fwd_dps"))
    if not dps or dps <= 0 or not px:
        return None, None, None, False
    diff = round((dps / ttm - 1) * 100, 1) if ttm else None
    return dps, round(dps / px * 100, 2), diff, diff is not None and abs(diff) >= FWD_WARN_PCT


FIX_FWD_DAYS = 400   # 分割と同じ日の配当を直してから、これだけの間は、Yahooの予想配当(dividendRate)を使わない


def split_fix_is_recent(raw, today):
    """分割と同じ日の配当を直した銘柄で、その日が最近か。Yahooの予想の年間配当(dividendRate)は、直す前の配当から作られていて、分割前の額になっていることがある"""
    for fx in raw.get("div_fixes") or []:
        try:
            if 0 <= (today - date.fromisoformat(fx[0])).days <= FIX_FWD_DAYS:
                return True
        except (ValueError, TypeError, IndexError):
            continue
    return False


def build_extras(raw, today, px, ttm=None):
    f = raw.get("fundamentals") or {}
    if split_fix_is_recent(raw, today):
        f = {**f, "fwd_dps": None}
    fwd_dps, fwd_yield, fwd_diff, fwd_warn = forward_dividend(f, px, ttm)
    cf = latest_cashflow(raw)
    op_cf = div_paid = buyback = cover = total_return = None
    if cf:
        op_cf, div_paid, buyback = _num(cf.get("op_cf")), _num(cf.get("div_paid")), _num(cf.get("buyback"))
        if op_cf is not None and div_paid and div_paid > 0:
            cover = round(op_cf / div_paid, 2)
        ni = next((_num(x.get("net_income")) for x in raw.get("financials") or []
                   if x.get("period_end") == cf["period_end"]), None)
        if ni and ni > 0 and div_paid is not None:
            total_return = round((div_paid + (buyback or 0)) / ni * 100, 1)
    n, target = _num(f.get("target_n")), _num(f.get("target_mean"))
    if not n or n < MIN_ANALYSTS or not target:
        target = None
    iso = today.isoformat()
    future = lambda d: d if d and d >= iso else None   # 過去の日付は「次の」ではないので出さない
    return {
        "fwd_per": _num(f.get("fwd_per")), "fwd_eps": _num(f.get("fwd_eps")),
        "yield_avg5_yahoo": _num(f.get("yield5y_avg")),
        "fwd_dps": fwd_dps, "fwd_yield": fwd_yield, "fwd_diff": fwd_diff, "fwd_warn": fwd_warn,
        "ex_div_date": future(f.get("ex_div_date")), "next_earnings": future(f.get("earnings_date")),
        "inst_pct": _num(f.get("inst_pct")),
        "target_mean": target, "target_n": int(n) if target else None,
        "target_gap": round((target / px - 1) * 100, 1) if target and px else None,
        "rec_key": f.get("rec_key") if target else None,
        "cf_year": cf["period_end"][:4] if cf else None, "op_cf": op_cf, "div_paid": div_paid, "buyback": buyback,
        "cash_div_cover": cover, "total_return": total_return,
    }
