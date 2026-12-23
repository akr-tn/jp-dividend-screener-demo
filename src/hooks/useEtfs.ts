import { useEffect, useState } from "react";
import type { EtfDataset } from "../types";

/** 米国ETFのデータ(data/etfs.json)。ETFのタブか詳細を開くまで読み込まない(株の画面を、重くしないため) */
export function useEtfs(enabled: boolean) {
  const [data, setData] = useState<EtfDataset | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    if (!enabled || data || error) return;
    fetch("data/etfs.json", { cache: "no-cache" })
      .then((r) => (r.ok ? (r.json() as Promise<EtfDataset>) : Promise.reject(new Error(String(r.status)))))
      .then(setData)
      .catch(() => setError("data/etfs.json を読み込めません"));
  }, [enabled, data, error]);
  return { etfs: data, etfError: error };
}
