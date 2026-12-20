import { useEffect, useState } from "react";
import type { Technical } from "../types";

/** ETF・J-REITのテクニカルのファイル(data/etf-tech/<コード>.json・data/reit-tech/<コード>.json)。base=元の通貨、jpy=円建て(ドル建てのETFだけ) */
export interface TechFile { base: Technical | null; jpy: Technical | null }

const cache = new Map<string, Promise<TechFile>>();

/** 読む。同じ銘柄は、1回だけ。失敗(上場から日が浅くて、ファイルがない、など)したときは、覚えない */
export function loadTech(kind: "etf" | "reit", symbol: string): Promise<TechFile> {
  const key = `${kind}:${symbol}`;
  let p = cache.get(key);
  if (!p) {
    p = fetch(`data/${kind}-tech/${encodeURIComponent(symbol)}.json`, { cache: "no-cache" })
      .then((r) => (r.ok ? (r.json() as Promise<TechFile>) : Promise.reject(new Error(String(r.status)))));
    p.catch(() => cache.delete(key));
    cache.set(key, p);
  }
  return p;
}

/**
 * 詳細を開いたときに、その銘柄のテクニカルだけを読む(一覧の中には入れない。ETFのタブを軽く保つため)。
 * 読めない・まだ無いときは、null(テクニカルの欄を、出さないだけ。エラーは出さない)
 */
export function useTech(kind: "etf" | "reit", symbol: string): TechFile | null {
  const [state, setState] = useState<{ key: string; data: TechFile | null }>({ key: "", data: null });
  const key = `${kind}:${symbol}`;
  useEffect(() => {
    let alive = true;
    loadTech(kind, symbol).then(
      (data) => alive && setState({ key, data }),
      () => alive && setState({ key, data: null }),
    );
    return () => { alive = false; };
  }, [kind, symbol, key]);
  return state.key === key ? state.data : null;   // 銘柄が変わった直後に、前の銘柄の分を出さない
}
