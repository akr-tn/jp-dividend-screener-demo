/**
 * 証券会社の「保有証券」のCSV(SBI証券・楽天証券)を読む。ブラウザの中だけで処理する(サーバーには送らない)。
 *
 * 画面や口座、証券会社によって、列の並びや見出しが違うため、決まった位置ではなく、見出しの言葉から列を探す。
 *  - 文字コード: UTF-8、または Shift_JIS(どちらの証券会社のCSVも、Shift_JIS)
 *  - 区切り: カンマ(タブでも読める)
 *  - 「株式(現物/特定預り)」「投資信託」「外国株式」のような、1つだけ書かれた行を、区分の見出しとして、前の区分から切り替える(SBI証券)
 *  - 「種別」の列(国内株式・米国株式・投資信託など)があれば、行ごとに、その列で区分を決める(楽天証券)
 *  - 見出しの行は、「銘柄」と「数量」にあたる言葉が両方ある行
 */

export type Section = "jp" | "us" | "fund";

export interface RawHolding {
  section: Section;
  /** 日本株の証券コード(7203・399A など)/米国のティッカー(VYM など)。投資信託など、ないものは null */
  code: string | null;
  name: string;
  /** 株数・口数 */
  qty: number;
  /** 取得単価(1株あたり)。読み取れなければ null */
  cost: number | null;
  /** 現在値(1株あたり) */
  price: number | null;
  /** 評価額(CSVの合計) */
  value: number | null;
}

export interface ParsedHoldings {
  holdings: RawHolding[];
  /** 銘柄らしいのに、数量などが読めず、取り込めなかった行(画面に出す) */
  skipped: string[];
  /** 見出しの行が、1つも見つからなかった */
  noHeader: boolean;
}

/** バイト列を、文字列にする。UTF-8として正しければUTF-8、そうでなければ Shift_JIS */
export function decodeCsv(buf: ArrayBuffer): string {
  let text: string;
  try {
    text = new TextDecoder("utf-8", { fatal: true }).decode(buf);
  } catch {
    text = new TextDecoder("shift_jis").decode(buf);
  }
  return text.replace(/^﻿/, "");
}

/** CSVを、行と列にする。ダブルクォートで囲まれた項目(中のカンマ・改行・"")も読める */
export function parseCsv(text: string): string[][] {
  const delim = (text.split("\n", 8).join("\n").match(/\t/g)?.length ?? 0) > (text.split("\n", 8).join("\n").match(/,/g)?.length ?? 0) ? "\t" : ",";
  const rows: string[][] = [];
  let row: string[] = [], cell = "", q = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (q) {
      if (c === '"') { if (text[i + 1] === '"') { cell += '"'; i++; } else q = false; }
      else cell += c;
    } else if (c === '"') q = true;
    else if (c === delim) { row.push(cell); cell = ""; }
    else if (c === "\n" || c === "\r") {
      if (c === "\r" && text[i + 1] === "\n") i++;
      row.push(cell); rows.push(row); row = []; cell = "";
    } else cell += c;
  }
  if (cell !== "" || row.length) { row.push(cell); rows.push(row); }
  return rows;
}

/** 数字にする。カンマ・円・株・口・+を除く。「--」「-」や、数字のないものは null。△・▲は、マイナス */
export function toNum(raw: string | undefined): number | null {
  if (raw == null) return null;
  let s = raw.normalize("NFKC").trim();
  if (!s || /^[-–—ー‐]+$/.test(s)) return null;
  const neg = /^[△▲]/.test(s);
  s = s.replace(/^[△▲]/, "").replace(/[,円株口株%％\s+]|USD|JPY|ドル/g, "");
  if (!/^-?\d+(\.\d+)?$/.test(s)) return null;
  const n = Number(s);
  return neg ? -n : n;
}

const norm = (s: string | undefined) => (s ?? "").normalize("NFKC").replace(/\s+/g, "").trim();

interface Cols { kind: number; code: number; name: number; qty: number; cost: number; costTotal: boolean; price: number; value: number }

/** 区分の列(行ごとに、国内株式・米国株式・投資信託などが書かれている)。楽天証券は、この列で区分を分ける */
const KIND = /^(種別|商品種別|商品区分|資産区分|商品|種類)$/;
const QTY = /保有株数|保有数|保有口数|数量|口数|株数|残高/;
const NAME = /銘柄|ファンド名|名称|商品名/;
const CODE = /コード|ティッカー|ticker|シンボル/i;
const VALUE = /評価額|評価金額|時価評価/;
const PRICE = /現在値|現在価格|基準価額|時価(?!評価)/;
const COST = /取得単価|平均取得|取得価額|取得価格/;
const SKIP_COL = /前日比|損益|騰落|%|率|割合/;

/** 見出しの行から、列の位置を決める。「銘柄」と「数量」の列がなければ null(見出しの行ではない) */
export function findColumns(row: string[]): Cols | null {
  const h = row.map(norm);
  const find = (re: RegExp, taken: number[] = []) => h.findIndex((t, i) => t && re.test(t) && !SKIP_COL.test(t.replace(/\(.*\)$/, "")) && !taken.includes(i));
  const qty = find(QTY);
  if (qty < 0) return null;
  const value = find(VALUE);
  const price = find(PRICE, [value]);
  let cost = h.findIndex((t, i) => t && /取得単価|平均取得/.test(t) && !/損益|率/.test(t) && i !== value);
  let costTotal = false;
  if (cost < 0) { cost = find(COST, [value, price]); costTotal = cost >= 0; }   // 「取得価額」だけのときは、合計の金額
  // コードだけの列(「銘柄コード」「ティッカー」「銘柄コード・ティッカー」)。「銘柄(コード)」「銘柄/コード」「銘柄・コード」のような、名前とまとまった列は、名前の列として扱う
  let code = h.findIndex((t) => t && CODE.test(t) && !/[()（）/]/.test(t) && !/^銘柄・/.test(t));
  let name = h.findIndex((t, i) => t && NAME.test(t) && i !== code && i !== qty);
  if (name < 0 && code >= 0) { name = code; code = -1; }                         // 名前の列がなければ、コードの列から、名前も読む
  if (name < 0) return null;
  const kind = h.findIndex((t) => KIND.test(t));
  return { kind, code, name, qty, cost, costTotal, price, value };
}

const JP_CODE = /(?<![0-9A-Z])(\d{3}[0-9A-Z])(?![0-9A-Z])/;
const US_TICKER = /^[A-Z][A-Z0-9]{0,4}(?:[.\-][A-Z])?$/;

/** 区分の見出し(1つだけ書かれた行)の言葉から、日本株・米国・投資信託を決める */
export function sectionOf(title: string, prev: Section): Section {
  const t = norm(title);
  if (/投資信託|投信|ファンド|ＭＭＦ|MMF/.test(t)) return "fund";
  if (/外国|米国|海外|US/.test(t)) return "us";
  if (/株式|国内|現物|信用|NISA|ＮＩＳＡ|特定|一般/.test(t)) return "jp";
  return prev;
}

const cellOf = (row: string[], i: number) => (i >= 0 ? (row[i] ?? "").normalize("NFKC").trim() : "");

/** 銘柄の列の文字から、コードと名前を取り出す。「トヨタ自動車 (7203)」「7203 トヨタ自動車」「VYM」のどれも読む */
export function splitName(text: string, codeCell: string, section: Section): { code: string | null; name: string } {
  const t = text.normalize("NFKC").trim();
  if (section === "us") {
    const direct = [codeCell, t].map((x) => x.trim().toUpperCase()).find((x) => US_TICKER.test(x));
    if (direct) return { code: direct, name: codeCell && t !== codeCell ? t : direct };
    const paren = t.match(/[(（]([A-Za-z][A-Za-z0-9.\-]{0,5})[)）]/);
    if (paren) return { code: paren[1].toUpperCase(), name: t.replace(paren[0], "").trim() || paren[1] };
    const lead = t.match(/^([A-Z][A-Z0-9]{0,4})\s+(.+)$/);
    if (lead) return { code: lead[1], name: lead[2] };
    return { code: null, name: t };
  }
  const m = (codeCell && codeCell.match(JP_CODE)) || t.match(JP_CODE);
  if (!m) return { code: null, name: t };
  const name = t.replace(m[0], "").replace(/[()（）\[\]]/g, " ").replace(/\s+/g, " ").trim();
  return { code: m[1], name: name || t };
}

/** SBI証券・楽天証券の、保有証券のCSVを読む */
export function parseHoldingsCsv(text: string): ParsedHoldings {
  const rows = parseCsv(text);
  const out: ParsedHoldings = { holdings: [], skipped: [], noHeader: true };
  let section: Section = "jp", cols: Cols | null = null;
  for (const row of rows) {
    const cells = row.map((c) => c.trim()).filter((c) => c !== "");
    if (!cells.length) { cols = null; continue; }                       // 空行で、表は終わる(次の見出しまで、読まない)
    const header = findColumns(row);
    if (header) { cols = header; out.noHeader = false; continue; }
    if (cells.length === 1) { section = sectionOf(cells[0], section); cols = null; continue; }
    if (!cols) continue;
    const label = norm(row[cols.name]);
    if (!label || /^(合計|小計|総合計|計)/.test(label) || /合計$/.test(label)) continue;
    const kindText = cellOf(row, cols.kind);
    const rowSection = kindText ? sectionOf(kindText, "jp") : section;   // 「種別」の列があれば、行ごとに区分を決める
    const qty = toNum(row[cols.qty]);
    const { code, name } = splitName(cellOf(row, cols.name), cellOf(row, cols.code), rowSection);
    if (qty == null || qty <= 0) { out.skipped.push(name); continue; }
    let cost = cols.cost >= 0 ? toNum(row[cols.cost]) : null;
    if (cost != null && cols.costTotal) cost = cost / qty;
    out.holdings.push({
      section: rowSection, code, name, qty, cost,
      price: cols.price >= 0 ? toNum(row[cols.price]) : null,
      value: cols.value >= 0 ? toNum(row[cols.value]) : null,
    });
  }
  return out;
}
