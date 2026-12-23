import { useEffect, useState } from "react";
import type { ReitDataset } from "../types";

/** J-REITのデータ(data/reits.json)。J-REITのタブか詳細を開くまで読み込まない(株の画面を、重くしないため) */
export function useReits(enabled: boolean) {
  const [data, setData] = useState<ReitDataset | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    if (!enabled || data || error) return;
    fetch("data/reits.json", { cache: "no-cache" })
      .then((r) => (r.ok ? (r.json() as Promise<ReitDataset>) : Promise.reject(new Error(String(r.status)))))
      .then(setData)
      .catch(() => setError("data/reits.json を読み込めません"));
  }, [enabled, data, error]);
  return { reits: data, reitError: error };
}
