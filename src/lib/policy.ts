import type { PolicyType, Stock } from "../types";

/** 配当方針の種類と、画面に出す説明(pipeline/metrics.py の POLICY_TYPES と、同じ並び) */
export const POLICY_TYPES: { type: PolicyType; note: string }[] = [
  { type: "累進配当", note: "減配せず、配当を維持か増やす、と会社が掲げている(「累進的な配当」「連続増配を目指す」など)" },
  { type: "安定配当", note: "安定的・継続的な配当を基本とする(下限や増配の約束は、はっきりしない)" },
  { type: "配当性向目標", note: "配当性向(純利益のうち配当に回す割合)の目標・下限を示している(例: 40%以上)" },
  { type: "DOE目標", note: "株主資本配当率(配当 ÷ 自己資本)の目標・下限を示している" },
  { type: "業績連動", note: "業績に連動して、配当を決める(下限や増配の約束は、ない)" },
  { type: "その他", note: "上のどれにも、当てはまらない(配当が少ない・無配・未定など)" },
  { type: "未確認", note: "会社の公式資料で、確認できていない" },
];

/** 一覧の列に出す、短い名前(列が狭いので、2〜3文字)。詳しい説明は、マウスを乗せると出る */
export const POLICY_SHORT: Record<PolicyType, string> = { 累進配当: "累進", 安定配当: "安定", 配当性向目標: "性向", DOE目標: "DOE", 業績連動: "連動", その他: "他", 未確認: "-" };

/** 並べ替えの順(POLICY_TYPES の並び: 累進配当が先頭)。種類が付いていない銘柄は null(いつも末尾) */
export const policyRank = (t: PolicyType | undefined | null): number | null => {
  const i = POLICY_TYPES.findIndex((p) => p.type === t);
  return i < 0 ? null : i;
};

export const isPolicyType = (v: unknown): v is PolicyType => POLICY_TYPES.some((p) => p.type === v);
export const policyNote = (t: PolicyType): string => POLICY_TYPES.find((p) => p.type === t)?.note ?? "";

/** 種類ごとの銘柄数(絞り込みの選択肢に出す)。種類が付いていない銘柄は数えない */
export function policyCounts(stocks: Stock[]): Map<PolicyType, number> {
  const n = new Map<PolicyType, number>();
  for (const s of stocks) if (s.policy_type) n.set(s.policy_type, (n.get(s.policy_type) ?? 0) + 1);
  return n;
}
