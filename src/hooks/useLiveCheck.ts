import { useEffect, useState } from "react";
import type { LiveCheck } from "../lib/notice";

/** ライブ検証の集計(data/live_check.json)。まだ作られていない(初回の更新前)ときは null */
export function useLiveCheck(enabled: boolean) {
  const [data, setData] = useState<LiveCheck | null>(null);
  const [done, setDone] = useState(false);
  useEffect(() => {
    if (!enabled || done) return;
    fetch("data/live_check.json")
      .then((r) => (r.ok ? (r.json() as Promise<LiveCheck>) : null))
      .then((d) => setData(d && Array.isArray(d.horizons) ? d : null))
      .catch(() => setData(null))
      .finally(() => setDone(true));
  }, [enabled, done]);
  return data;
}
