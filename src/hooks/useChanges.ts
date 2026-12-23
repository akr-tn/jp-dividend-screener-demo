import { useEffect, useState } from "react";
import type { NoticeData } from "../lib/notice";

/** 前回の更新からの変化(data/changes.json)。通知のタブを開くまで読み込まない。まだ作られていない(初回の更新前)ときは、空として扱う */
export function useChanges(enabled: boolean) {
  const [data, setData] = useState<NoticeData | null>(null);
  const [done, setDone] = useState(false);
  useEffect(() => {
    if (!enabled || done) return;
    fetch("data/changes.json", { cache: "no-cache" })
      .then((r) => (r.ok ? (r.json() as Promise<NoticeData>) : null))
      .then((d) => setData(d && Array.isArray(d.runs) ? d : null))
      .catch(() => setData(null))
      .finally(() => setDone(true));
  }, [enabled, done]);
  return { changes: data, changesLoaded: done };
}
