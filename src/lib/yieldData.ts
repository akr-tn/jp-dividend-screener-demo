import { useEffect, useState } from "react";
import type { Point } from "../types";

/** 米国ETF・米国株の利回りの推移のファイル(data/etf-yield/<コード>.json)。営業日ごと(10年で約2,500点)。
 *  d=日付、u=ドル建て、j=円建て(ドル建てのETFだけ)、dj=円建ての日付(d と違うときだけ。ふつうは無い) */
export interface EtfYieldFile { d: string[]; u: number[]; dj?: string[]; j?: number[] }
/** 画面で使う形: ドル建て・円建ての(日付, 利回り%)の列 */
export interface EtfYield { base: Point[]; jpy: Point[] }

/** ファイルの中身(日付の列と値の列)を、(日付, 値)の列にする。長さが合わない分は、捨てる */
export function toPoints(d: string[] | undefined, v: number[] | undefined): Point[] {
  if (!d || !v) return [];
  const n = Math.min(d.length, v.length);
  const out: Point[] = [];
  for (let i = 0; i < n; i++) out.push([d[i], v[i]]);
  return out;
}

export function fromFile(f: EtfYieldFile): EtfYield {
  return { base: toPoints(f.d, f.u), jpy: toPoints(f.dj ?? f.d, f.j) };
}

const cache = new Map<string, Promise<EtfYield>>();

/** 読む。同じ銘柄は、1回だけ。失敗(ファイルがない、など)したときは、覚えない */
export function loadEtfYield(symbol: string): Promise<EtfYield> {
  let p = cache.get(symbol);
  if (!p) {
    p = fetch(`data/etf-yield/${encodeURIComponent(symbol)}.json`, { cache: "no-cache" })
      .then((r) => (r.ok ? (r.json() as Promise<EtfYieldFile>) : Promise.reject(new Error(String(r.status)))))
      .then(fromFile);
    p.catch(() => cache.delete(symbol));
    cache.set(symbol, p);
  }
  return p;
}

export type YieldStatus = "idle" | "loading" | "ready" | "error";

/**
 * 詳細を開いたときに、その銘柄の利回りの推移だけを読む(一覧の中には入れない。ETFのタブを軽く保つため)。
 * enabled=false(古いデータで、一覧の中に入っているとき)は、読まない。
 */
export function useEtfYield(symbol: string, enabled: boolean): { data: EtfYield | null; status: YieldStatus; retry: () => void } {
  const [state, setState] = useState<{ symbol: string; data: EtfYield | null; status: YieldStatus }>({ symbol: "", data: null, status: "idle" });
  const [tries, setTries] = useState(0);
  useEffect(() => {
    if (!enabled) return;
    let alive = true;
    setState({ symbol, data: null, status: "loading" });
    loadEtfYield(symbol).then(
      (data) => alive && setState({ symbol, data, status: "ready" }),
      () => alive && setState({ symbol, data: null, status: "error" }),
    );
    return () => { alive = false; };
  }, [symbol, enabled, tries]);
  const mine = enabled && state.symbol === symbol;   // 銘柄が変わった直後に、前の銘柄の分を出さない
  return {
    data: mine ? state.data : null,
    status: !enabled ? "idle" : mine ? state.status : "loading",
    retry: () => setTries((n) => n + 1),
  };
}
