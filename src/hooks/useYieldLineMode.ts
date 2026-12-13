import { useCallback, useState } from "react";
import type { LineMode } from "../lib/yieldLines";

const KEY = "yield-line-mode-v1";

export function normalizeLineMode(v: unknown): LineMode {
  return v === "sigma" ? "sigma" : "pct";
}

/** 利回りの推移の、線の基準(上位%/σ)。選んだ方を覚えておく。初期は「上位%」 */
export function useYieldLineMode(): [LineMode, (m: LineMode) => void] {
  const [mode, setMode] = useState<LineMode>(() => {
    try { return normalizeLineMode(localStorage.getItem(KEY)); } catch { return "pct"; }
  });
  const set = useCallback((m: LineMode) => {
    setMode(m);
    try { localStorage.setItem(KEY, m); } catch { /* 保存できなくても、画面の切り替えは効く */ }
  }, []);
  return [mode, set];
}
