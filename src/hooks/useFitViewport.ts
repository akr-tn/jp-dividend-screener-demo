import { useEffect, type RefObject } from "react";

/** 表の高さの下限(px)。画面が小さくても、数行は見えるようにする */
const MIN_HEIGHT = 320;
/** 画面の下の余白(px) */
const BOTTOM_GAP = 8;
/** スマホの幅(これ以下では、表の中で縦にスクロールさせない) */
const PHONE = "(max-width: 700px)";

/**
 * 表の項目名(見出し)の行を、下にスクロールしても、見えるようにする。表の状態によって、3通りに分ける。
 * - 横にはみ出さない表(かんたん表示): 表の枠を、スクロールする要素にしない(overflow: clip)。見出しは、ページのスクロールにそって、画面の上に固定される(class: fit-page)。
 * - 横にはみ出す表(くわしく・ウォッチ・ETF)で、パソコンの幅: 表の高さを画面の下までに合わせて、表の中で縦にスクロールする(class: fit-inner)。
 *   (横にスクロールできる要素の中では、画面に対する固定ができないため)
 * - 横にはみ出す表で、スマホの幅: 何もしない(これまでどおり、ページをスクロールする。表の高さを絞ると、数行しか見えなくなるため)。
 * 画面のスクロール・大きさの変化・表の上の部分(絞り込みの開閉など)の高さの変化のたびに、測り直す。
 */
export function useFitViewport<T extends HTMLElement>(ref: RefObject<T | null>) {
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    let raf = 0;
    const fit = () => {
      raf = 0;
      const table = el.firstElementChild as HTMLElement | null;
      if (table) ro?.observe(table);   // 表の幅が変わったとき(列の切り替え・絞り込み)も、測り直す
      const overflowing = !!table && table.offsetWidth > el.clientWidth + 1;
      const phone = window.matchMedia(PHONE).matches;
      const mode = !overflowing ? "fit-page" : phone ? "" : "fit-inner";
      el.classList.toggle("fit-page", mode === "fit-page");
      el.classList.toggle("fit-inner", mode === "fit-inner");
      el.style.maxHeight = mode === "fit-inner"
        ? `${Math.max(MIN_HEIGHT, Math.floor(window.innerHeight - Math.max(el.getBoundingClientRect().top, 0) - BOTTOM_GAP))}px`
        : "";
    };
    const schedule = () => { if (!raf) raf = requestAnimationFrame(fit); };
    const ro = typeof ResizeObserver !== "undefined" ? new ResizeObserver(schedule) : null;
    ro?.observe(el);
    ro?.observe(document.body);   // 絞り込みの開閉などで、表の位置がずれたとき
    fit();
    window.addEventListener("resize", schedule);
    window.addEventListener("scroll", schedule, { passive: true });
    return () => {
      window.removeEventListener("resize", schedule);
      window.removeEventListener("scroll", schedule);
      ro?.disconnect();
      if (raf) cancelAnimationFrame(raf);
      el.classList.remove("fit-page", "fit-inner");
      el.style.maxHeight = "";
    };
  }, [ref]);
}
