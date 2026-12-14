import { useCallback, useState } from "react";
import { defaultEtfPrefs, ETF_PREFS_KEY, normalizeEtfPrefs, type EtfPrefs } from "../lib/etf";

function load(key: string): EtfPrefs {
  try {
    const raw = localStorage.getItem(key);
    return raw ? normalizeEtfPrefs(JSON.parse(raw)) : defaultEtfPrefs;
  } catch {
    return defaultEtfPrefs;
  }
}

/** ETF一覧の絞り込み・並び順を、画面(一覧⇄詳細)をまたいで保持する。株の一覧(useListPrefs)と同じ考え方 */
export function useEtfPrefs(key: string = ETF_PREFS_KEY): [EtfPrefs, (p: EtfPrefs) => void] {
  const [prefs, setPrefs] = useState<EtfPrefs>(() => load(key));
  const update = useCallback((p: EtfPrefs) => {
    setPrefs(p);
    try { localStorage.setItem(key, JSON.stringify(p)); } catch { /* 保存できなくても動作は続ける */ }
  }, [key]);
  return [prefs, update];
}
