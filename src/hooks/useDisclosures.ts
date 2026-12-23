import { useEffect, useState } from "react";
import type { DisclosureData } from "../lib/notice";

/** 配当の発表(data/disclosures.json)。通知のタブを開くまで読み込まない。まだ作られていないときは、空として扱う */
export function useDisclosures(enabled: boolean) {
  const [data, setData] = useState<DisclosureData | null>(null);
  const [done, setDone] = useState(false);
  useEffect(() => {
    if (!enabled || done) return;
    fetch("data/disclosures.json", { cache: "no-cache" })
      .then((r) => (r.ok ? (r.json() as Promise<DisclosureData>) : null))
      .then((d) => setData(d && Array.isArray(d.items) ? d : null))
      .catch(() => setData(null))
      .finally(() => setDone(true));
  }, [enabled, done]);
  return data;
}
