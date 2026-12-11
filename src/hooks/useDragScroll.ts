import { useEffect, useRef } from "react";

/** ドラッグと、クリックを区別する距離(px) */
const THRESHOLD = 5;
/** ドラッグの開始にしない要素(星・リンク・入力など) */
const INTERACTIVE = "button, a, input, select, textarea, label, summary";

/**
 * 表を、マウスでつかんで(押したまま左右に動かして)横にスクロールできるようにする。
 * スマホ・タブレットのタッチは、ブラウザの標準のスワイプ(横スクロール)に任せる。
 * ドラッグしたあとの、1回のクリックは打ち消す(行を押したと、扱って、詳細を開かないように)。
 * 返す ref を、横にスクロールする要素(.table-wrap)に付ける。横にはみ出しているときだけ、つかめる表示(drag-scroll)にする。
 */
export function useDragScroll<T extends HTMLElement>() {
  const ref = useRef<T>(null);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    let startX = 0, startLeft = 0, down = false, moved = false;

    const mark = () => el.classList.toggle("drag-scroll", el.scrollWidth > el.clientWidth + 1);
    mark();
    const ro = typeof ResizeObserver !== "undefined" ? new ResizeObserver(mark) : null;
    ro?.observe(el);
    if (el.firstElementChild) ro?.observe(el.firstElementChild);   // 表の幅が変わったとき(列の切り替え・絞り込み)も、判定し直す

    const onDown = (e: PointerEvent) => {
      if (e.pointerType !== "mouse" || e.button !== 0) return;
      if ((e.target as Element | null)?.closest(INTERACTIVE)) return;
      if (el.scrollWidth <= el.clientWidth + 1) return;
      down = true; moved = false; startX = e.clientX; startLeft = el.scrollLeft;
    };
    const onMove = (e: PointerEvent) => {
      if (!down) return;
      const dx = e.clientX - startX;
      if (!moved && Math.abs(dx) < THRESHOLD) return;
      if (!moved) { moved = true; el.classList.add("dragging"); }
      el.scrollLeft = startLeft - dx;
      e.preventDefault();
    };
    const end = () => {
      if (!down) return;
      down = false;
      el.classList.remove("dragging");
      if (moved) {
        // ドラッグの終わりに続く、クリックを1回だけ打ち消す(次の操作の邪魔をしないよう、すぐに外す)
        const stop = (ev: MouseEvent) => { ev.stopPropagation(); ev.preventDefault(); };
        el.addEventListener("click", stop, { capture: true, once: true });
        setTimeout(() => el.removeEventListener("click", stop, true), 0);
      }
    };
    const onSelect = (e: Event) => { if (down) e.preventDefault(); };   // ドラッグ中に、文字が選択されないように
    el.addEventListener("pointerdown", onDown);
    el.addEventListener("selectstart", onSelect);
    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", end);
    window.addEventListener("pointercancel", end);
    return () => {
      ro?.disconnect();
      el.removeEventListener("pointerdown", onDown);
      el.removeEventListener("selectstart", onSelect);
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("pointerup", end);
      window.removeEventListener("pointercancel", end);
    };
  }, []);
  return ref;
}
