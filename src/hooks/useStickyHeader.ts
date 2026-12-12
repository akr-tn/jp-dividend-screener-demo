import { useEffect, type RefObject } from "react";

/**
 * 表の項目名(見出し)の行を、下にスクロールしても、画面の上に固定する。表の状態によって、2通りに分ける。
 * - 横にはみ出さない表: 表の枠を、スクロールする要素にしない(overflow: clip)。見出しは、CSS の position: sticky で、画面の上に固定される(class: fit-page)。
 * - 横にはみ出す表(くわしく・ウォッチなど): 横にスクロールできる要素の中では、CSS だけでは、画面に対する固定ができない。
 *   そこで、ページのスクロールに合わせて、見出しの行を、下に(translateY)ずらして、画面の上に留める(class: fit-js)。
 *   表の下の端まで来たら、見出しも、そこで止める。左に固定する列(★・コード・銘柄)は、横にスクロールしても、そのまま。
 * ページのスクロール・画面の大きさの変化・表の上の部分(絞り込みの開閉など)の高さの変化のたびに、測り直す。
 */
export function useStickyHeader<T extends HTMLElement>(ref: RefObject<T | null>) {
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    let raf = 0;
    let mode: "" | "fit-page" | "fit-js" = "";
    let cells: HTMLElement[] = [];

    /** 見出しの行(2段のときは、下の段=項目名)の、ずらし量を、いまのスクロールに合わせる */
    const shift = () => {
      if (mode !== "fit-js") return;
      const table = el.firstElementChild as HTMLElement | null;
      const row = table?.querySelector<HTMLElement>("thead tr:last-child");
      if (!table || !row) return;
      const natural = table.getBoundingClientRect().top + row.offsetTop;   // ずらす前の、見出しの上端(画面の上から)
      const max = Math.max(0, table.offsetHeight - row.offsetTop - row.offsetHeight);   // 表の下の端で止める
      const y = Math.min(max, Math.max(0, Math.ceil(-natural)));
      const v = y > 0 ? `translateY(${y}px)` : "";
      cells = Array.from(row.children) as HTMLElement[];
      for (const c of cells) if (c.style.transform !== v) c.style.transform = v;
    };
    const clear = () => { for (const c of cells) c.style.transform = ""; cells = []; };

    const fit = () => {
      raf = 0;
      const table = el.firstElementChild as HTMLElement | null;
      if (table) ro?.observe(table);   // 表の幅が変わったとき(列の切り替え・絞り込み)も、測り直す
      const overflowing = !!table && table.offsetWidth > el.clientWidth + 1;
      const next = overflowing ? "fit-js" : "fit-page";
      if (next !== mode) { clear(); mode = next; }
      el.classList.toggle("fit-page", mode === "fit-page");
      el.classList.toggle("fit-js", mode === "fit-js");
      shift();
    };
    const schedule = () => { if (!raf) raf = requestAnimationFrame(fit); };
    const ro = typeof ResizeObserver !== "undefined" ? new ResizeObserver(schedule) : null;
    ro?.observe(el);
    ro?.observe(document.body);   // 絞り込みの開閉などで、表の位置がずれたとき
    fit();
    window.addEventListener("resize", schedule);
    window.addEventListener("scroll", shift, { passive: true });   // スクロールには、すぐに追従する(1コマ遅れると、見出しが揺れて見える)
    return () => {
      window.removeEventListener("resize", schedule);
      window.removeEventListener("scroll", shift);
      ro?.disconnect();
      if (raf) cancelAnimationFrame(raf);
      clear();
      el.classList.remove("fit-page", "fit-js");
    };
  }, [ref]);
}
