import { useCallback, useState } from "react";
import type { RawHolding, Section } from "../lib/holdingsCsv";

export const HOLDINGS_KEY = "my-holdings-v1";

export interface SavedHoldings { fileName: string; savedAt: string; holdings: RawHolding[] }

const SECTIONS: Section[] = ["jp", "us", "fund"];
const num = (v: unknown): number | null => (typeof v === "number" && Number.isFinite(v) ? v : null);

/** 保存された値(信用できない)を検証して、保有にする。形が合わない行は捨てる。1行もなければ null */
export function normalizeHoldings(raw: unknown): SavedHoldings | null {
  if (typeof raw !== "object" || raw === null) return null;
  const r = raw as Record<string, unknown>;
  if (!Array.isArray(r.holdings)) return null;
  const holdings: RawHolding[] = [];
  for (const h of r.holdings) {
    if (typeof h !== "object" || h === null) continue;
    const x = h as Record<string, unknown>;
    const qty = num(x.qty);
    if (typeof x.name !== "string" || qty == null || qty <= 0 || !SECTIONS.includes(x.section as Section)) continue;
    holdings.push({
      section: x.section as Section, code: typeof x.code === "string" ? x.code : null, name: x.name, qty,
      cost: num(x.cost), price: num(x.price), value: num(x.value),
    });
  }
  if (!holdings.length) return null;
  return { fileName: typeof r.fileName === "string" ? r.fileName : "", savedAt: typeof r.savedAt === "string" ? r.savedAt : "", holdings };
}

function load(): SavedHoldings | null {
  try {
    const raw = localStorage.getItem(HOLDINGS_KEY);
    return raw ? normalizeHoldings(JSON.parse(raw)) : null;
  } catch {
    return null;
  }
}

/**
 * 自分の保有銘柄。個人情報なので、このブラウザの中(localStorage)にだけ保存する。サーバーには送らない。
 * 保存できなくても(プライベートモードなど)、開いている間は使える。
 */
export function useMyHoldings(): [SavedHoldings | null, (h: SavedHoldings | null) => void] {
  const [saved, setSaved] = useState<SavedHoldings | null>(load);
  const update = useCallback((h: SavedHoldings | null) => {
    setSaved(h);
    try {
      if (h) localStorage.setItem(HOLDINGS_KEY, JSON.stringify(h)); else localStorage.removeItem(HOLDINGS_KEY);
    } catch { /* 保存できなくても動作は続ける */ }
  }, []);
  return [saved, update];
}
