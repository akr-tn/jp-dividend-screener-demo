import type { DividendCheck } from "../../types";

/** 連続増配・非減配を、どの期から数えたか、飛ばした期・補正があるかを、配当のグラフの下に出す(数字の根拠) */
export default function DividendCheckNote({ check, increase, nocut }: { check: DividendCheck | null | undefined; increase: number; nocut: number }) {
  if (!check || check.from == null || check.to == null) return null;
  return (
    <div className="dv-note sub">
      連続増配 {increase}期・非減配 {nocut}期は、{check.from}〜{check.to}の{check.periods}期の配当から数えています。
      {check.dropped != null && <> {check.dropped}の期は、途中までの配当の可能性があるため、数えていません。</>}
      {check.skipped.map((k) => (
        <div key={k.year} className="dv-skip">
          {k.year}の期は、{k.kind === "回数が多い" ? "配当の回数が前後の期より多く、決算期の変更や臨時の配当の疑いがあるため" : "前後の期より配当が大きく、特別配当・記念配当の疑いがあるため"}、飛ばして数えています
          (前の期と、次の期を、直接くらべています)。
        </div>
      ))}
      {check.note && <div className="dv-skip">{check.note}</div>}
    </div>
  );
}
