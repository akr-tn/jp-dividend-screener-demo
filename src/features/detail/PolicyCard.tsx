import type { Stock } from "../../types";
import { policyNote } from "../../lib/policy";

/** 配当方針(tickers.json で手動管理)。種類・目標・出典・確認日つき。出典は、会社のIR資料など */
export default function PolicyCard({ s }: { s: Stock }) {
  const t = s.policy_type;
  return (
    <>
      {t && <p style={{ margin: "0 0 4px" }}><span className="badge policy-badge" title={policyNote(t)}>{t}</span>{s.policy_target && <span className="sub"> 目標: {s.policy_target}</span>}</p>}
      <p style={{ margin: 0 }}>{s.policy || (t === "未確認" ? "会社の公式資料で、方針を確認できていません。" : "未登録")}</p>
      <div className="sub" style={{ marginTop: 6 }}>
        {s.policy_source
          ? <>出典: <a href={s.policy_source} target="_blank" rel="noopener noreferrer">{hostOf(s.policy_source)}</a>{s.policy_checked && <>(確認日 {s.policy_checked})</>}。方針は見直されるので、最新はIR資料で確認してください。</>
          : "tickers.json で手動管理。最新はIR資料で確認してください。"}
      </div>
    </>
  );
}

function hostOf(url: string): string {
  try { return new URL(url).hostname; } catch { return url; }
}
