import { useCallback, useState } from "react";
import { columnFor } from "../features/list/columns";
import { normalizePrefs, PREFS_KEY, type ListPrefs } from "../lib/prefs";
import { defaultDir, defaultFilters, type SortKey } from "../lib/stocks";
import { defaultWatchSort } from "../lib/watch";

const initial: ListPrefs = { view: "all", layout: "simple", board: false, boardUnit: "d", boardTheme: "light", filters: defaultFilters, sortKey: "score", sortDir: defaultDir("score"), watchSort: defaultWatchSort, divBasis: "actual" };
const isSortKey = (k: string): k is SortKey => columnFor(k as SortKey) !== undefined;

function load(): ListPrefs {
  try {
    const raw = localStorage.getItem(PREFS_KEY);
    return raw ? normalizePrefs(JSON.parse(raw), initial, isSortKey) : initial;
  } catch {
    return initial;
  }
}

/**
 * 一覧の表示設定を、画面(一覧⇄詳細)をまたいで保持する。
 * 状態は App が持つので、一覧が表示されなくなっても消えない。ブラウザの localStorage にも保存する(再読み込み後も残る)。
 */
export function useListPrefs(): [ListPrefs, (p: ListPrefs) => void] {
  const [prefs, setPrefs] = useState<ListPrefs>(load);
  const update = useCallback((p: ListPrefs) => {
    setPrefs(p);
    try { localStorage.setItem(PREFS_KEY, JSON.stringify(p)); } catch { /* 保存できなくても動作は続ける */ }
  }, []);
  return [prefs, update];
}
