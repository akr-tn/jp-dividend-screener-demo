/** 棒グラフのラベルを、重ならないように選ぶ。
 * centers: 各ラベルの中心のx、width: ラベル1つの幅、priority: 先に残したい順(添字の並び。残りは、新しい側(右)から)
 * 戻り値: 出すラベルの添字の集合。幅が足りるなら、すべて出る */
export function pickLabels(centers: number[], width: number, priority: number[] = []): Set<number> {
  const order = [...new Set([...priority, ...centers.map((_, i) => centers.length - 1 - i)])].filter((i) => i >= 0 && i < centers.length);
  const shown: number[] = [];
  for (const i of order) {
    if (shown.every((j) => Math.abs(centers[i] - centers[j]) >= width)) shown.push(i);
  }
  return new Set(shown);
}
