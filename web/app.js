"use strict";
const $ = s => document.querySelector(s);
const fmt = (v, d = 2, suf = "") => v == null || Number.isNaN(v) ? "-" : Number(v).toFixed(d) + suf;
const yen = v => v == null ? "-" : Math.abs(v) >= 1e12 ? (v / 1e12).toFixed(2) + "兆円" : (v / 1e8).toFixed(0) + "億円";
let DATA, sortKey = "score", sortDir = -1;
let favs = new Set(JSON.parse(localStorage.getItem("favs") || "[]"));

fetch("data/stocks.json").then(r => r.json()).then(d => { DATA = d; init(); })
  .catch(() => { $("#meta").textContent = "data/stocks.json を読み込めません"; });

function init() {
  $("#meta").textContent = `更新: ${DATA.generated} / ${DATA.stocks.length}銘柄`;
  if (DATA.sample) { const b = $("#banner"); b.hidden = false; b.textContent = "⚠ これは合成サンプルデータです(実在企業の実績ではありません)。実データは GitHub Actions の取得ジョブで生成されます。"; }
  for (const el of document.querySelectorAll(".toolbar input")) el.addEventListener("input", renderList);
  for (const th of document.querySelectorAll("th[data-k]")) th.onclick = () => {
    const k = th.dataset.k; sortDir = sortKey === k ? -sortDir : (k === "name" || k === "code" ? 1 : -1); sortKey = k; renderList();
  };
  addEventListener("hashchange", route); route();
}

function route() {
  const code = location.hash.slice(1);
  const s = DATA.stocks.find(x => x.code === code);
  $("#list-view").hidden = !!s; $("#detail-view").hidden = !s;
  if (s) renderDetail(s); else renderList();
}

const val = {
  fav: s => favs.has(s.code) ? 1 : 0, code: s => s.code, name: s => s.name, sector: s => s.sector,
  price: s => s.metrics.price, yield: s => s.metrics.yield, avg: s => s.metrics.yield_avg5, inc: s => s.metrics.increase_years,
  nocut: s => s.metrics.nocut_years, payout: s => s.metrics.payout, per: s => s.metrics.per,
  pbr: s => s.metrics.pbr, score: s => s.signal.score,
};

function renderList() {
  const q = $("#q").value.trim().toLowerCase(), my = +$("#minYield").value || 0, mn = +$("#minNocut").value || 0;
  let rows = DATA.stocks.filter(s => (!q || (s.code + s.name).toLowerCase().includes(q))
    && (s.metrics.yield ?? 0) >= my && s.metrics.nocut_years >= mn
    && (!$("#onlyBuy").checked || s.signal.label === "買い時") && (!$("#onlyFav").checked || favs.has(s.code)));
  const f = val[sortKey];
  rows.sort((a, b) => { const x = f(a), y = f(b); if (x == null) return 1; if (y == null) return -1; return (x > y ? 1 : x < y ? -1 : 0) * sortDir; });
  $("#tbl tbody").innerHTML = rows.map(s => { const m = s.metrics; return `<tr data-c="${s.code}">
    <td><span class="star ${favs.has(s.code) ? "on" : ""}" data-f="${s.code}">${favs.has(s.code) ? "★" : "☆"}</span></td>
    <td>${s.code}</td><td>${esc(s.name)}</td><td>${esc(s.sector || "-")}</td><td class="n">${m.price == null ? "-" : m.price.toLocaleString("ja-JP") + "円"}</td><td class="n"><b>${fmt(m.yield, 2, "%")}</b></td><td class="n">${fmt(m.yield_avg5, 2, "%")}</td>
    <td class="n">${m.increase_years}年</td><td class="n">${m.nocut_years}年</td><td class="n">${fmt(m.payout, 0, "%")}</td>
    <td class="n">${fmt(m.per, 1)}</td><td class="n">${fmt(m.pbr, 2)}</td>
    <td class="n">${s.signal.score} <span class="badge b-${s.signal.label}">${s.signal.label}</span></td></tr>`; }).join("")
    || `<tr><td colspan="13">該当する銘柄がありません</td></tr>`;
  for (const tr of document.querySelectorAll("#tbl tbody tr[data-c]")) tr.onclick = e => {
    const fc = e.target.dataset.f;
    if (fc) { favs.has(fc) ? favs.delete(fc) : favs.add(fc); localStorage.setItem("favs", JSON.stringify([...favs])); renderList(); }
    else location.hash = tr.dataset.c;
  };
}

const esc = t => String(t ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

function renderDetail(s) {
  const m = s.metrics, g = s.signal;
  const kpi = (l, v) => `<div class="kpi"><div class="l">${l}</div><div class="v">${v}</div></div>`;
  const fin = s.financials.length ? `<table class="fin"><tr><th>年度</th><th class="n">売上高</th><th class="n">営業利益</th><th class="n">純利益</th><th class="n">EPS</th></tr>${
    s.financials.map(r => `<tr><td>${r.year}</td><td class="n">${yen(r.revenue)}</td><td class="n">${yen(r.op_income)}</td><td class="n">${yen(r.net_income)}</td><td class="n">${fmt(r.eps, 1)}</td></tr>`).join("")}</table>` : "<span class='sub'>取得できませんでした</span>";
  $("#detail-view").innerHTML = `
  <button class="back" onclick="location.hash=''">← 一覧へ</button>
  <div class="head"><div><h2>${esc(s.name)} <span class="sub">${s.code} ${esc(s.sector || "")}</span></h2></div>
    <div><span class="score">${g.score}</span> <span class="badge b-${g.label}">${g.label}</span></div></div>
  <div class="grid" style="margin:12px 0">
    ${kpi("株価", fmt(m.price, 0, "円"))}${kpi("配当利回り", fmt(m.yield, 2, "%"))}${kpi("年間配当(直近12ヶ月)", fmt(m.ttm_dividend, 1, "円"))}
    ${kpi("連続増配", m.increase_years + "年")}${kpi("非減配", m.nocut_years + "年")}${kpi("配当性向", fmt(m.payout, 0, "%"))}
    ${kpi("PER", fmt(m.per, 1))}${kpi("PBR", fmt(m.pbr, 2))}${kpi("ROE", fmt(m.roe, 1, "%"))}${kpi("営業利益率", fmt(m.op_margin, 1, "%"))}
    ${kpi("売上成長", fmt(m.revenue_growth, 1, "%"))}${kpi("利益成長", fmt(m.earnings_growth, 1, "%"))}
  </div>
  <div class="two">
    <div class="card"><h3>買い時の根拠</h3><ul class="reasons">${g.reasons.map(r => `<li class="${r.ok ? "" : "ng"}">${esc(r.text)}</li>`).join("")}</ul>
      <div class="sub" style="margin-top:6px">スコア70以上=買い時 / 50以上=検討 / 未満=様子見(目安)</div></div>
    <div class="card"><h3>配当方針</h3><p style="margin:0">${esc(s.policy) || "未登録"}</p><div class="sub" style="margin-top:6px">tickers.json で手動管理。最新はIR資料で確認してください。</div></div>
  </div>
  <div class="two">
    <div class="card"><h3>配当利回りの推移(5年・月末)</h3>${lineChart(s.yield_history, m.yield_avg5, "%")}</div>
    <div class="card"><h3>1株当たり年間配当</h3>${barChart(s.annual_dividends)}</div>
  </div>
  <div class="two">
    <div class="card"><h3>株価推移</h3>${lineChart(s.price_history, null, "")}</div>
    <div class="card"><h3>業績(年次)</h3>${fin}</div>
  </div>`;
}

function lineChart(pts, avg, unit) {
  if (!pts.length) return "<span class='sub'>データなし</span>";
  const W = 480, H = 200, P = { l: 40, r: 8, t: 8, b: 20 };
  const ys = pts.map(p => p[1]); let lo = Math.min(...ys, avg ?? Infinity), hi = Math.max(...ys, avg ?? -Infinity);
  const pad = (hi - lo) * .08 || 1; lo -= pad; hi += pad;
  const t0 = +new Date(pts[0][0]), t1 = +new Date(pts.at(-1)[0]) || t0 + 1;
  const X = d => P.l + (+new Date(d) - t0) / (t1 - t0) * (W - P.l - P.r), Y = v => P.t + (hi - v) / (hi - lo) * (H - P.t - P.b);
  const path = pts.map((p, i) => (i ? "L" : "M") + X(p[0]).toFixed(1) + " " + Y(p[1]).toFixed(1)).join("");
  let g = ""; for (let i = 0; i <= 4; i++) { const v = lo + (hi - lo) * i / 4, y = Y(v); g += `<line x1="${P.l}" x2="${W - P.r}" y1="${y}" y2="${y}" stroke="var(--line)"/><text x="${P.l - 4}" y="${y + 3}" text-anchor="end">${v.toFixed(unit ? 1 : 0)}${unit}</text>`; }
  const yrs = new Set(); let xl = "", lastX = -99;
  for (const p of pts) { const y = p[0].slice(0, 4); if (!yrs.has(y)) { yrs.add(y); const x = X(p[0]); if (x - lastX > 30) { xl += `<text x="${x}" y="${H - 5}">${y}</text>`; lastX = x; } } }
  const a = avg != null ? `<line x1="${P.l}" x2="${W - P.r}" y1="${Y(avg)}" y2="${Y(avg)}" stroke="var(--warn)" stroke-dasharray="4 3"/><text x="${W - P.r}" y="${Y(avg) - 3}" text-anchor="end" style="fill:var(--warn)">平均 ${avg.toFixed(2)}${unit}</text>` : "";
  return `<svg viewBox="0 0 ${W} ${H}" role="img">${g}${xl}${a}<path d="${path}" fill="none" stroke="var(--acc)" stroke-width="1.8"/></svg>`;
}

function barChart(rows) {
  if (!rows.length) return "<span class='sub'>データなし</span>";
  const W = 480, H = 200, P = { l: 40, r: 8, t: 14, b: 20 }, hi = Math.max(...rows.map(r => r.dividend)) * 1.1;
  const bw = (W - P.l - P.r) / rows.length;
  return `<svg viewBox="0 0 ${W} ${H}" role="img">${rows.map((r, i) => {
    const h = r.dividend / hi * (H - P.t - P.b), x = P.l + i * bw, prev = rows[i - 1]?.dividend;
    const col = prev == null || r.dividend >= prev ? "var(--acc)" : "var(--bad)";
    return `<rect x="${x + 3}" y="${H - P.b - h}" width="${bw - 6}" height="${h}" fill="${col}" rx="2"/><text x="${x + bw / 2}" y="${H - P.b - h - 3}" text-anchor="middle">${r.dividend.toFixed(1)}</text><text x="${x + bw / 2}" y="${H - 5}" text-anchor="middle">${r.year}</text>`;
  }).join("")}<line x1="${P.l}" x2="${W - P.r}" y1="${H - P.b}" y2="${H - P.b}" stroke="var(--line)"/></svg>`;
}
