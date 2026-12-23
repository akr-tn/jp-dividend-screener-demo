"""配当が続かなくなりそうな兆候を、決算期ごとの推移(trends)・会社予想から拾う。

どれも、「減配が決まった」ではなく、「その兆しがある」という目安。1つでも当てはまれば、警告として、理由つきで出し、
「候補」にはしない(上限69点)。単年のゆれで警告が出すぎないよう、変化の大きさに、下限を置いている。
金融業は、営業CFの見方が違うので、営業CFの警告は出さない。
複数年のFCFによる配当のカバーは、警告にせず、点数(安定性の「フリーCFの配当カバー」)で見る。住宅・建設・不動産など、在庫や開発への支出で、FCFが、構造的にマイナスになりやすい業種を、一律に、候補から外さないため(実データで、約3割の銘柄が当てはまり、厳しすぎた)。
"""
PAYOUT_JUMP_PT = 20       # 配当性向が、前の期より、これ以上(ポイント)上がり、かつ
PAYOUT_JUMP_MIN = 70      # 70%以上になった
OPCF_DROP_PCT = 30        # 営業CFが、2期連続で減り、3期前(直近から数えて3期目)より、これ以上(%)減った
FWD_DROP_PCT = 10         # Yahooの予想の年間配当が、直近12か月の実績より、これ以上(%)低い(会社予想が取れない銘柄だけ)
COMPANY_DROP_PCT = 5      # 会社予想(決算短信)の今期の配当が、前期より、これ以上(%)低い。会社の発表なので、Yahooの値より、小さい差で見る
SPLIT_RATIOS = (2, 3, 4, 5, 10)   # 前期のちょうど 1/2・1/3… は、減配ではなく、株式分割で1株の額が変わっただけのことがある(注記を付ける)


def _series(trends, key):
    """key が取れた決算期の値(古い→新しい)"""
    return [t[key] for t in trends or [] if t.get(key) is not None]


def _last_two(trends, key):
    """key が取れた、直近2期の値(古い→新しい)。2期なければ None"""
    vals = _series(trends, key)
    return (vals[-2], vals[-1]) if len(vals) >= 2 else None


def has_forecast(m: dict) -> bool:
    """今期の配当の予想を、実績と比べられるか(会社予想か、ずれの疑いがないYahooの予想がある)"""
    if m.get("est_src") == "company":
        return m.get("est_dividend") is not None and bool(m.get("fy_base"))
    return m.get("fwd_dps") is not None and bool(m.get("ttm_dividend")) and not m.get("fwd_warn")


def forecast_cut(m: dict) -> dict | None:
    """配当の予想が、減配を示しているか。{src: company/yahoo, est: 予想, base: 比べた実績, pct: 何%低いか, split: 分割の可能性}。減配でなければ None。
    会社予想(決算短信)があれば、それだけを使い、前期の配当(特別配当らしい上乗せは除く。metrics.regular_base)と比べる。
    差が大きくても無視しない(大きな減配ほど、見落としてはいけないため)。なければ、Yahooの予想を、直近12か月の実績と比べる。"""
    if not has_forecast(m):
        return None
    company = m.get("est_src") == "company"
    est, base = (m["est_dividend"], m["fy_base"]) if company else (m["fwd_dps"], m["ttm_dividend"])
    if not company and m.get("reg_dividend"):      # 特別配当・記念配当がなくなって、元の額に戻るだけ(dividends.recurring)。減配とは言わない
        return None
    pct = round((1 - est / base) * 100, 6)
    if pct < (COMPANY_DROP_PCT if company else FWD_DROP_PCT):
        return None
    split = est > 0 and any(abs(base / est / r - 1) <= 0.02 for r in SPLIT_RATIOS)
    return {"src": "company" if company else "yahoo", "est": est, "base": base, "pct": pct, "split": split}


def forecast_cut_text(c: dict) -> str:
    if c["src"] == "company":
        note = "。株式分割で1株の額が変わっただけの可能性もあります" if c["split"] else ""
        return f"会社予想の今期の配当({c['est']:g}円)が、前期({c['base']:g}円)より{c['pct']:.0f}%低くなっています{note}"
    return f"Yahooの予想の年間配当({c['est']:.0f}円)が、直近12か月の実績({c['base']:.0f}円)より{c['pct']:.0f}%低くなっています"


def risk_warnings(m: dict, trends) -> list[str]:
    w = []
    p = _last_two(trends, "payout")
    if p and p[1] >= PAYOUT_JUMP_MIN and p[1] - p[0] >= PAYOUT_JUMP_PT:
        w.append(f"配当性向が{p[0]:.0f}%から{p[1]:.0f}%に急上昇しています(利益が減っているか、配当が利益に見合っていない可能性)")
    if not m.get("is_financial"):
        o = _series(trends, "op_cf")[-3:]      # 単年のゆれ(運転資金の増減など)で警告が出すぎないよう、3期で見る
        if len(o) == 3:
            if o[0] > 0 and o[2] <= 0:
                w.append("営業キャッシュフローが、プラスだった2期前から、マイナスに転じています")
            elif o[0] > 0 and o[2] < o[1] < o[0] and (1 - o[2] / o[0]) * 100 >= OPCF_DROP_PCT:
                w.append(f"営業キャッシュフローが、2期連続で減り、2期前より{(1 - o[2] / o[0]) * 100:.0f}%減っています")
    cut = forecast_cut(m)
    if cut:
        w.append(forecast_cut_text(cut))
    return w
