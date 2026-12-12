import { useEffect, type RefObject } from "react";

/**
 * 表の項目名(見出し)の行を、下にスクロールしても、画面の上に固定する。表の状態によって、2通りに分ける。
 * - 横にはみ出さない表(かんたん): 表の枠を、スクロールする要素にしない(overflow: clip)。見出しは、CSS の position: sticky で固定される(class: fit-page)。
 * - 横にはみ出す表(くわしく・ウォッチなど): 横にスクロールできる要素の中では、見出しを、画面の上に固定できない。
 *   そこで、見出しの行の複製を、表の枠の外(すぐ上)に置き、**その複製を CSS の sticky で固定する**(class: fit-overlay)。
 *   縦のスクロールは、ブラウザの標準の固定なので、勢いよくスクロールしても、見出しは揺れない。
 *   JS がするのは、①見出しが画面の上に隠れたときだけ、複製を出す(切り替えだけ) ②横にスクロールしたときに、複製も同じだけ横に動かす、の2つ。
 *   複製の見出しを押すと、元の見出しを押したことにする(並べ替え)。★・コード・銘柄の列は、複製でも、左に固定される。
 * 画面の大きさや、表の幅・見出しの中身が変わるたびに、複製を作り直す(測り直す)。
 */
export function useStickyHeader<T extends HTMLElement>(ref: RefObject<T | null>, overlayRef: RefObject<HTMLElement | null>) {
  useEffect(() => {
    const el = ref.current;
    const overlay = overlayRef.current;
    if (!el || !overlay) return;
    let raf = 0;
    let mode: "" | "fit-page" | "fit-overlay" = "";
    let clip: HTMLDivElement | null = null;
    let src: HTMLElement | null = null;   // 元の見出しの行

    const headRow = () => el.firstElementChild?.querySelector<HTMLElement>("thead tr:last-child") ?? null;
    const reset = () => { overlay.replaceChildren(); overlay.classList.remove("on"); overlay.style.height = ""; overlay.style.marginBottom = ""; clip = null; src = null; };

    /** 複製を、元の見出しと同じ幅・高さにする */
    const measure = () => {
      if (!clip || !src) return;
      const table = el.firstElementChild as HTMLElement;
      const copy = clip.firstElementChild as HTMLElement;
      const w = table.offsetWidth;
      copy.style.width = `${w}px`;
      const th = Array.from(src.children) as HTMLElement[];
      const cth = Array.from(copy.querySelectorAll("th")) as HTMLElement[];
      th.forEach((c, i) => {
        const x = `${c.getBoundingClientRect().width}px`;
        if (cth[i]) { cth[i].style.width = x; cth[i].style.minWidth = x; cth[i].style.maxWidth = x; }
      });
      const h = src.offsetHeight;
      overlay.style.height = `${h}px`;
      overlay.style.marginBottom = `-${h}px`;   // 場所は取らない(下の表を、押し下げない)
      clip.scrollLeft = el.scrollLeft;
    };

    /** 元の見出しの行の複製を作る(中身が変わったときも、作り直す) */
    const build = () => {
      const row = headRow();
      const table = el.firstElementChild as HTMLElement | null;
      if (!row || !table) return;
      reset();
      src = row;
      clip = document.createElement("div");
      clip.className = "head-clip";
      const copy = document.createElement("table");
      copy.className = table.className;
      const thead = document.createElement("thead");
      thead.appendChild(row.cloneNode(true));
      copy.appendChild(thead);
      clip.appendChild(copy);
      overlay.appendChild(clip);
      measure();
      toggle();
    };

    /** 元の見出しが、画面の上に隠れたときだけ、複製を出す */
    const toggle = () => {
      if (mode !== "fit-overlay" || !src) return;
      overlay.classList.toggle("on", src.getBoundingClientRect().top < 0);
    };
    const onWrapScroll = () => { if (clip) clip.scrollLeft = el.scrollLeft; };
    /** 複製の見出しを押したら、元の見出しを押したことにする */
    const onOverlayClick = (e: MouseEvent) => {
      const th = (e.target as Element | null)?.closest("th");
      if (!th || !src) return;
      const i = Array.from(th.parentElement?.children ?? []).indexOf(th);
      (src.children[i] as HTMLElement | undefined)?.click();
    };

    const fit = () => {
      raf = 0;
      const table = el.firstElementChild as HTMLElement | null;
      if (table) { ro?.observe(table); }   // 表の幅が変わったとき(列の切り替え・絞り込み)も、測り直す
      const overflowing = !!table && table.offsetWidth > el.clientWidth + 1;
      const next = overflowing ? "fit-overlay" : "fit-page";
      if (next !== mode) { reset(); mode = next; }
      el.classList.toggle("fit-page", mode === "fit-page");
      el.classList.toggle("fit-overlay", mode === "fit-overlay");
      if (mode === "fit-overlay") {
        const row = headRow();
        if (!clip || row !== src) build(); else measure();
        toggle();
      }
    };
    const schedule = () => { if (!raf) raf = requestAnimationFrame(fit); };
    const ro = typeof ResizeObserver !== "undefined" ? new ResizeObserver(schedule) : null;
    ro?.observe(el);
    ro?.observe(document.body);   // 絞り込みの開閉などで、表の位置がずれたとき
    // 見出しの中身(並べ替えの矢印など)が変わったら、複製を作り直す
    const mo = typeof MutationObserver !== "undefined" ? new MutationObserver(() => { if (mode === "fit-overlay") build(); }) : null;
    const watchHead = () => { const t = el.firstElementChild?.querySelector("thead"); if (t) mo?.observe(t, { subtree: true, childList: true, characterData: true, attributes: true }); };
    fit();
    watchHead();
    window.addEventListener("resize", schedule);
    window.addEventListener("scroll", toggle, { passive: true });
    el.addEventListener("scroll", onWrapScroll, { passive: true });
    overlay.addEventListener("click", onOverlayClick);
    return () => {
      window.removeEventListener("resize", schedule);
      window.removeEventListener("scroll", toggle);
      el.removeEventListener("scroll", onWrapScroll);
      overlay.removeEventListener("click", onOverlayClick);
      ro?.disconnect();
      mo?.disconnect();
      if (raf) cancelAnimationFrame(raf);
      reset();
      el.classList.remove("fit-page", "fit-overlay");
    };
  }, [ref, overlayRef]);
}
