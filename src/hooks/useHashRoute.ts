import { useCallback, useEffect, useState } from "react";

const read = () => decodeURIComponent(location.hash.slice(1));

/** URLのハッシュ(#8058)で一覧/詳細を切り替える。空文字なら一覧。 */
export function useHashRoute(): [string, (code: string) => void] {
  const [code, setCode] = useState(read);
  useEffect(() => {
    const on = () => setCode(read());
    addEventListener("hashchange", on);
    return () => removeEventListener("hashchange", on);
  }, []);
  const go = useCallback((c: string) => { location.hash = c; }, []);
  return [code, go];
}
