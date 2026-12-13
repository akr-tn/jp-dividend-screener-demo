import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";

const read = () => decodeURIComponent(location.hash.slice(1));

/**
 * URLのハッシュ(#8058)で一覧/詳細を切り替える。空文字なら一覧。
 * 画面の位置も、ここで面倒を見る: 詳細を開いたときは、いちばん上(利回りのグラフ)から表示し、
 * 一覧に戻ったときは、詳細を開く前の位置に戻す(ブラウザ任せだと、一覧の途中の位置のまま、詳細が開いてしまう)。
 */
export function useHashRoute(): [string, (code: string) => void] {
  const [code, setCode] = useState(read);
  const listScroll = useRef(0);      // 一覧を離れるときの、縦の位置
  const prev = useRef(code);
  useEffect(() => {
    const on = () => {
      if (prev.current === "") listScroll.current = window.scrollY;   // 一覧から出る瞬間に、位置を覚える
      setCode(read());
    };
    addEventListener("hashchange", on);
    return () => removeEventListener("hashchange", on);
  }, []);
  useLayoutEffect(() => {
    if (prev.current === code) return;
    window.scrollTo(0, code === "" ? listScroll.current : 0);
    prev.current = code;
  }, [code]);
  const go = useCallback((c: string) => { location.hash = c; }, []);
  return [code, go];
}
