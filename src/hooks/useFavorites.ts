import { useCallback, useState } from "react";

const KEY = "favs";

function load(): Set<string> {
  try { return new Set<string>(JSON.parse(localStorage.getItem(KEY) ?? "[]")); }
  catch { return new Set<string>(); }
}

/** お気に入り(ブラウザのlocalStorageに保存。リポジトリには含まれない) */
export function useFavorites(): [Set<string>, (code: string) => void] {
  const [favs, setFavs] = useState<Set<string>>(load);
  const toggle = useCallback((code: string) => {
    setFavs((prev) => {
      const next = new Set(prev);
      if (next.has(code)) next.delete(code); else next.add(code);
      localStorage.setItem(KEY, JSON.stringify([...next]));
      return next;
    });
  }, []);
  return [favs, toggle];
}
