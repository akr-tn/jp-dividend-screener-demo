import { useCallback, useEffect, useState } from "react";
import type { Dataset } from "./types";

export function useDataset() {
  const [data, setData] = useState<Dataset | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    fetch("data/stocks.json")
      .then((r) => (r.ok ? (r.json() as Promise<Dataset>) : Promise.reject(new Error(String(r.status)))))
      .then(setData)
      .catch(() => setError("data/stocks.json を読み込めません"));
  }, []);
  return { data, error };
}

/** URLのハッシュ(#8058)で一覧/詳細を切り替える */
export function useHashRoute(): [string, (code: string) => void] {
  const read = () => decodeURIComponent(location.hash.slice(1));
  const [code, setCode] = useState(read);
  useEffect(() => {
    const on = () => setCode(read());
    addEventListener("hashchange", on);
    return () => removeEventListener("hashchange", on);
  }, []);
  const go = useCallback((c: string) => { location.hash = c; }, []);
  return [code, go];
}

/** お気に入り(ブラウザのlocalStorageに保存) */
export function useFavorites(): [Set<string>, (code: string) => void] {
  const [favs, setFavs] = useState<Set<string>>(() => {
    try { return new Set<string>(JSON.parse(localStorage.getItem("favs") ?? "[]")); }
    catch { return new Set<string>(); }
  });
  const toggle = useCallback((code: string) => {
    setFavs((prev) => {
      const next = new Set(prev);
      if (next.has(code)) next.delete(code); else next.add(code);
      localStorage.setItem("favs", JSON.stringify([...next]));
      return next;
    });
  }, []);
  return [favs, toggle];
}
