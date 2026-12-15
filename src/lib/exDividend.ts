/**
 * 配当をもらうために、いつまでに株を持っていればよいか(権利付き最終日)を、Yahooの「権利落ち日」から求める。
 *
 * 日本株は、約定の2営業日後に受け渡される(2019年7月から)。そのため:
 *   権利付き最終日 = 権利落ち日の前の営業日(この日の大引けまでに持っていれば、配当をもらえる)
 *   権利確定日     = 権利落ち日の翌営業日(会社が、株主を確定する日。月末のことが多い)
 * 営業日は、土日・祝日・東証の休業日(12/31・1/1〜1/3)を除く。祝日は、法律の決まり(春分・秋分の日は、計算式)で求める。
 * 日付は、「YYYY-MM-DD」の文字列で扱う(時差で、ずれないように、UTCで計算する)。
 */

const iso = (d: Date): string => d.toISOString().slice(0, 10);
const parse = (s: string): Date => new Date(`${s}T00:00:00Z`);
const addDays = (s: string, n: number): string => { const d = parse(s); d.setUTCDate(d.getUTCDate() + n); return iso(d); };
const dow = (s: string): number => parse(s).getUTCDay();   // 0=日 … 6=土

/** その年・月の、n 番目の月曜日 */
const nthMonday = (y: number, m: number, n: number): string => {
  const first = new Date(Date.UTC(y, m - 1, 1)).getUTCDay();
  return iso(new Date(Date.UTC(y, m - 1, 1 + ((8 - first) % 7) + 7 * (n - 1))));
};
const pad = (n: number): string => String(n).padStart(2, "0");
const md = (y: number, m: number, d: number): string => `${y}-${pad(m)}-${pad(d)}`;

/** 春分・秋分の日(1980〜2099年に使える、天文計算の近似式) */
const equinox = (y: number, spring: boolean): number =>
  Math.floor((spring ? 20.8431 : 23.2488) + 0.242194 * (y - 1980) - Math.floor((y - 1980) / 4));

/** 国民の祝日(振替休日と、国民の休日を除く、日曜でも数える元の祝日)。2022年以降の決まりで求める */
function baseHolidays(y: number): Set<string> {
  return new Set([
    md(y, 1, 1), nthMonday(y, 1, 2), md(y, 2, 11), md(y, 2, 23), md(y, 3, equinox(y, true)), md(y, 4, 29),
    md(y, 5, 3), md(y, 5, 4), md(y, 5, 5), nthMonday(y, 7, 3), md(y, 8, 11), nthMonday(y, 9, 3), md(y, 9, equinox(y, false)),
    nthMonday(y, 10, 2), md(y, 11, 3), md(y, 11, 23),
  ]);
}

const cache = new Map<number, Set<string>>();
/** 振替休日(祝日が日曜なら、次の祝日でない日)と、国民の休日(祝日に挟まれた平日)も含めた、その年の休日 */
function holidays(y: number): Set<string> {
  let h = cache.get(y);
  if (h) return h;
  h = baseHolidays(y);
  for (const d of [...h]) {
    if (dow(d) !== 0) continue;
    let n = addDays(d, 1);
    while (h.has(n)) n = addDays(n, 1);
    h.add(n);
  }
  for (const d of [...h]) {   // 国民の休日: 前日も翌日も祝日の平日(敬老の日と秋分の日の間、など)
    const mid = addDays(d, 1);
    if (!h.has(mid) && h.has(addDays(d, 2)) && dow(mid) !== 0) h.add(mid);
  }
  cache.set(y, h);
  return h;
}

/** 東証の休業日か(土日・祝日・12/31・1/1〜1/3) */
export function isTseClosed(s: string): boolean {
  const w = dow(s);
  if (w === 0 || w === 6) return true;
  const y = Number(s.slice(0, 4)), mmdd = s.slice(5);
  if (mmdd === "12-31" || mmdd === "01-01" || mmdd === "01-02" || mmdd === "01-03") return true;
  return holidays(y).has(s);
}

export const prevBusinessDay = (s: string): string => { let d = addDays(s, -1); while (isTseClosed(d)) d = addDays(d, -1); return d; };
export const nextBusinessDay = (s: string): string => { let d = addDays(s, 1); while (isTseClosed(d)) d = addDays(d, 1); return d; };

export interface DividendDates {
  /** 配当をもらうために、この日の大引けまでに持っている日 */
  lastBuy: string;
  /** 権利落ち日(Yahooの値。この日に買っても、その回の配当は、もらえない) */
  exDate: string;
  /** 権利確定日(計算) */
  record: string;
}

/** 権利落ち日から、買う期限(権利付き最終日)と権利確定日を求める。日付の形が合わなければ null */
export function dividendDates(exDate: string | null | undefined): DividendDates | null {
  if (!exDate || !/^\d{4}-\d{2}-\d{2}$/.test(exDate) || Number.isNaN(parse(exDate).getTime())) return null;
  return { lastBuy: prevBusinessDay(exDate), exDate, record: nextBusinessDay(exDate) };
}

const WEEK = ["日", "月", "火", "水", "木", "金", "土"];
/** "2027-03-29" -> "月"(曜日の1文字) */
export const weekdayChar = (s: string): string => WEEK[dow(s)];

/** "2027-03-29" -> "2027/03/29(月)" */
export const withWeekday = (s: string): string => `${s.replace(/-/g, "/")}(${WEEK[dow(s)]})`;
/** "2027-03-29" -> "03/29(月)" */
export const shortWithWeekday = (s: string): string => `${s.slice(5).replace("-", "/")}(${WEEK[dow(s)]})`;

/** today(YYYY-MM-DD)から、s までの日数(今日=0)。負なら、過ぎている */
export const daysUntil = (s: string, today: string): number => Math.round((parse(s).getTime() - parse(today).getTime()) / 86400000);

/** 今日の日付(YYYY-MM-DD)。日本の日付で数える(端末の時刻の設定に従う) */
export const todayIso = (now: Date = new Date()): string => `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
