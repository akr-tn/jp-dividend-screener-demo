import { useEffect, useState } from "react";
import type { BoardData, BoardUnit } from "../lib/board";

const cache = new Map<BoardUnit, BoardData>();

/** チャート表示の系列(public/data/board/<足>.json)。失敗・未作成は null。loaded は、読み終わったか */
export function useBoard(unit: BoardUnit): { data: BoardData | null; loaded: boolean } {
  const [state, setState] = useState<{ unit: BoardUnit; data: BoardData | null } | null>(null);
  useEffect(() => {
    let live = true;
    const hit = cache.get(unit);
    if (hit) { setState({ unit, data: hit }); return; }
    fetch(`data/board/${unit}.json`, { cache: "no-cache" })
      .then((r) => (r.ok ? (r.json() as Promise<BoardData>) : null))
      .then((d) => (d && d.s ? d : null))
      .catch(() => null)
      .then((d) => { if (d) cache.set(unit, d); if (live) setState({ unit, data: d }); });
    return () => { live = false; };
  }, [unit]);
  return { data: state?.unit === unit ? state.data : null, loaded: state?.unit === unit };
}
