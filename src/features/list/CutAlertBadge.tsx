import type { CutAlert } from "../../lib/cutAlert";

/** ウォッチ銘柄の、減配・無配の印(これから・出ていない=赤、直近の確定した期=黄) */
export default function CutAlertBadge({ a }: { a?: CutAlert }) {
  if (!a) return null;
  return <span className={`c-badge ${a.level === "red" ? "c-drop weak" : "c-check"}`} title={a.reason}>{a.label}</span>;
}
