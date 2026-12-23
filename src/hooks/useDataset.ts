import { useEffect, useState } from "react";
import type { Dataset } from "../types";

export function useDataset() {
  const [data, setData] = useState<Dataset | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    fetch("data/stocks.json", { cache: "no-cache" })
      .then((r) => (r.ok ? (r.json() as Promise<Dataset>) : Promise.reject(new Error(String(r.status)))))
      .then(setData)
      .catch(() => setError("data/stocks.json を読み込めません"));
  }, []);
  return { data, error };
}
