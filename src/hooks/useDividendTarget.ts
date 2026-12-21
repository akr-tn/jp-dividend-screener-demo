import { useCallback, useState } from "react";

const KEY = "div-target";

function load(): number | null {
  try { const v = Number(localStorage.getItem(KEY)); return v > 0 ? v : null; } catch { return null; }
}

/** 年間配当(税引後)の目標(円)。ブラウザのlocalStorageにだけ保存(サーバー・リポジトリには、置かない) */
export function useDividendTarget(): [number | null, (v: number | null) => void] {
  const [t, setT] = useState<number | null>(load);
  const set = useCallback((v: number | null) => {
    setT(v);
    try { if (v && v > 0) localStorage.setItem(KEY, String(v)); else localStorage.removeItem(KEY); } catch { /* 保存できなくても、画面では使える */ }
  }, []);
  return [t, set];
}
