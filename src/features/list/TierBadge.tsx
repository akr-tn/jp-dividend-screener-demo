import type { Stock } from "../../types";
import { tierOf, waitingReasons } from "../../lib/wording";

/** 判定のバッジ(厳選・候補・条件待ち・注目・様子見・見送り)。条件待ちは、止まっている条件を、吹き出しに出す */
export default function TierBadge({ s }: { s: Stock }) {
  const t = tierOf(s);
  const why = t === "条件待ち" ? waitingReasons(s.signal) : [];
  const title = t === "条件待ち"
    ? `点(素点${s.signal.raw_score})は候補の水準ですが、いくつかの条件で止まっています(点の上限は${s.signal.score}点)` + (why.length ? `\n・${why.join("\n・")}` : "")
    : undefined;
  return <span className={`badge t-${t}`} title={title}>{t}</span>;
}

/** 上限が掛かって、素点が表示の点より高いときの印(「元85」)。掛かっていなければ null */
export const cappedFrom = (s: Stock): number | null => (s.signal.raw_score > s.signal.score ? s.signal.raw_score : null);
