import { useCallback, useState } from "react";
import { defaultEtfPrefs, ETF_PREFS_KEY, normalizeEtfPrefs, type EtfPrefs } from "../lib/etf";

function load(): EtfPrefs {
  try {
    const raw = localStorage.getItem(ETF_PREFS_KEY);
    return raw ? normalizeEtfPrefs(JSON.parse(raw)) : defaultEtfPrefs;
  } catch {
    return defaultEtfPrefs;
  }
}

/** ETF一覧の絞り込み・並び順を、画面(一覧⇄詳細)をまたいで保持する。株の一覧(useListPrefs)と同じ考え方 */
export function useEtfPrefs(): [EtfPrefs, (p: EtfPrefs) => void] {
  const [prefs, setPrefs] = useState<EtfPrefs>(load);
  const update = useCallback((p: EtfPrefs) => {
    setPrefs(p);
    try { localStorage.setItem(ETF_PREFS_KEY, JSON.stringify(p)); } catch { /* 保存できなくても動作は続ける */ }
  }, []);
  return [prefs, update];
}
