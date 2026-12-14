import { useEffect, useState } from "react";
import type { Stock, StockDetailData } from "../types";
import { hasInlineDetail, inlineDetail, loadStockDetail } from "../lib/stockDetail";

/** 詳細の項目を返す。古いデータ(一覧の中に入っている)は、すぐ返す。新しいデータは、銘柄ごとのファイルを読む(読み込み中は null) */
export function useStockDetail(stock: Stock): { detail: StockDetailData | null; error: boolean; retry: () => void } {
  const inline = hasInlineDetail(stock);
  const [state, setState] = useState<{ code: string; detail: StockDetailData | null; error: boolean }>({ code: stock.code, detail: null, error: false });
  const [tries, setTries] = useState(0);
  useEffect(() => {
    if (inline) return;
    let alive = true;
    setState({ code: stock.code, detail: null, error: false });
    loadStockDetail(stock.code).then(
      (detail) => alive && setState({ code: stock.code, detail, error: false }),
      () => alive && setState({ code: stock.code, detail: null, error: true }),
    );
    return () => { alive = false; };
  }, [stock.code, inline, tries]);
  if (inline) return { detail: inlineDetail(stock), error: false, retry: () => {} };
  const mine = state.code === stock.code;   // 銘柄が変わった直後に、前の銘柄の詳細を出さない
  return { detail: mine ? state.detail : null, error: mine && state.error, retry: () => setTries((n) => n + 1) };
}
