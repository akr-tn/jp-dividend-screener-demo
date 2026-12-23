import { useEffect, useState } from "react";
import type { TestData } from "../lib/testView";

/** 「ピックアップ」タブのデータ(data/test_view.json)。タブを開くまで読み込まない。まだ作られていないときは null */
export function useTestView(): { data: TestData | null; loaded: boolean } {
  const [data, setData] = useState<TestData | null>(null);
  const [loaded, setLoaded] = useState(false);
  useEffect(() => {
    let alive = true;
    fetch("data/test_view.json", { cache: "no-cache" })
      .then((r) => (r.ok ? (r.json() as Promise<TestData>) : null))
      .then((d) => { if (alive) setData(d && d.stocks && Array.isArray(d.conditions) ? d : null); })
      .catch(() => { if (alive) setData(null); })
      .finally(() => { if (alive) setLoaded(true); });
    return () => { alive = false; };
  }, []);
  return { data, loaded };
}
