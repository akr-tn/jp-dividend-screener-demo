import type { Stock } from "../types";

export interface SectorOption { name: string; count: number }

/** 一覧の銘柄から、業種の選択肢(名前と銘柄数)を作る。名前の五十音順。業種がない銘柄は数えない */
export function sectorOptions(stocks: Stock[]): SectorOption[] {
  const n = new Map<string, number>();
  for (const s of stocks) if (s.sector) n.set(s.sector, (n.get(s.sector) ?? 0) + 1);
  return [...n].map(([name, count]) => ({ name, count })).sort((a, b) => a.name.localeCompare(b.name, "ja"));
}

/** 選んでいる業種が、いまのデータにない名前でも、選択が消えないように、選択肢の末尾に足す(銘柄数は0) */
export function withCurrentSector(options: SectorOption[], current: string): SectorOption[] {
  return !current || options.some((o) => o.name === current) ? options : [...options, { name: current, count: 0 }];
}
