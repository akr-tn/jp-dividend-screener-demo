import { useEffect, type RefObject } from "react";

/** 表の高さの下限(px)。画面が小さくても、数行は見えるようにする */
const MIN_HEIGHT = 320;
/** 画面の下の余白(px) */
const BOTTOM_GAP = 8;

/**
 * 表の高さを、「画面の下まで」に合わせる。表の中で縦にスクロールできるようになり、項目名(見出し)の行を、上に固定できる
 * (横にスクロールできる要素の中では、画面に対する固定ができないため)。
 * 画面のスクロール・大きさの変化・表の上の部分(絞り込みの開閉など)の高さの変化のたびに、測り直す。
 */
export function useFitViewport<T extends HTMLElement>(ref: RefObject<T | null>) {
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    let raf = 0;
    const fit = () => {
      raf = 0;
      const top = el.getBoundingClientRect().top;
      el.style.maxHeight = `${Math.max(MIN_HEIGHT, Math.floor(window.innerHeight - Math.max(top, 0) - BOTTOM_GAP))}px`;
    };
    const schedule = () => { if (!raf) raf = requestAnimationFrame(fit); };
    fit();
    window.addEventListener("resize", schedule);
    window.addEventListener("scroll", schedule, { passive: true });
    const ro = typeof ResizeObserver !== "undefined" ? new ResizeObserver(schedule) : null;
    ro?.observe(document.body);   // 絞り込みの開閉などで、表の位置がずれたとき
    return () => {
      window.removeEventListener("resize", schedule);
      window.removeEventListener("scroll", schedule);
      ro?.disconnect();
      if (raf) cancelAnimationFrame(raf);
      el.style.maxHeight = "";
    };
  }, [ref]);
}
