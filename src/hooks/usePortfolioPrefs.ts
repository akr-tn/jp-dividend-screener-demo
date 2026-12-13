import { useCallback, useState } from "react";
import { defaultPortfolioPrefs, normalizePortfolioPrefs, PORTFOLIO_PREFS_KEY, type PortfolioPrefs } from "../lib/portfolio";

function load(): PortfolioPrefs {
  try {
    const raw = localStorage.getItem(PORTFOLIO_PREFS_KEY);
    return raw ? normalizePortfolioPrefs(JSON.parse(raw)) : defaultPortfolioPrefs;
  } catch {
    return defaultPortfolioPrefs;
  }
}

/** おすすめポートフォリオの設定(日本株/ETF・型・投資額)を、画面をまたいで保持する */
export function usePortfolioPrefs(): [PortfolioPrefs, (p: PortfolioPrefs) => void] {
  const [prefs, setPrefs] = useState<PortfolioPrefs>(load);
  const update = useCallback((p: PortfolioPrefs) => {
    setPrefs(p);
    try { localStorage.setItem(PORTFOLIO_PREFS_KEY, JSON.stringify(p)); } catch { /* 保存できなくても動作は続ける */ }
  }, []);
  return [prefs, update];
}
