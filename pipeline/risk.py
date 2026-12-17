"""配当が続かなくなりそうな兆候を、決算期ごとの推移(trends)・会社予想から拾う。

どれも、「減配が決まった」ではなく、「その兆しがある」という目安。1つでも当てはまれば、警告として、理由つきで出し、
「候補」にはしない(上限69点)。単年のゆれで警告が出すぎないよう、変化の大きさに、下限を置いている。
金融業は、営業CFの見方が違うので、営業CFの警告は出さない。
複数年のFCFによる配当のカバーは、警告にせず、点数(安定性の「フリーCFの配当カバー」)で見る。住宅・建設・不動産など、在庫や開発への支出で、FCFが、構造的にマイナスになりやすい業種を、一律に、候補から外さないため(実データで、約3割の銘柄が当てはまり、厳しすぎた)。
"""
PAYOUT_JUMP_PT = 20       # 配当性向が、前の期より、これ以上(ポイント)上がり、かつ
PAYOUT_JUMP_MIN = 70      # 70%以上になった
OPCF_DROP_PCT = 30        # 営業CFが、2期連続で減り、3期前(直近から数えて3期目)より、これ以上(%)減った
FWD_DROP_PCT = 10         # 会社予想の年間配当が、直近12か月の実績より、これ以上(%)低い


def _series(trends, key):
    """key が取れた決算期の値(古い→新しい)"""
    return [t[key] for t in trends or [] if t.get(key) is not None]


def _last_two(trends, key):
    """key が取れた、直近2期の値(古い→新しい)。2期なければ None"""
    vals = _series(trends, key)
    return (vals[-2], vals[-1]) if len(vals) >= 2 else None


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
    fwd, ttm = m.get("fwd_dps"), m.get("ttm_dividend")
    if fwd is not None and ttm and not m.get("fwd_warn") and (1 - fwd / ttm) * 100 >= FWD_DROP_PCT:
        w.append(f"会社予想の年間配当({fwd:.0f}円)が、直近12か月の実績({ttm:.0f}円)より{(1 - fwd / ttm) * 100:.0f}%低くなっています")
    return w
