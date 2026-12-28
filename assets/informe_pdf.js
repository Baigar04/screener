/* Screener · fase 27 · Informe PDF profesional: plantilla A4 de 4 páginas (maqueta v2 de TER, 17-dic-2026).
   Todo sale de lo que ya calcula la ficha (fases 17-26): nada nuevo se inventa. Reglas en claude/pdf-f27-reglas.md.
   «Descargar PDF» abre el diálogo de impresión del navegador con estas 4 páginas: elegir «Guardar como PDF». */
(() => {
"use strict";
const H = window.SCR;
const { esc, nf, sgn, fmtDate } = H;
const CSS = "@page{size:A4;margin:0}\n*{box-sizing:border-box}\nbody{margin:0;font-family:\"IBM Plex Sans\",\"Helvetica Neue\",Arial,sans-serif;color:#1f2d3d;font-size:10.2px;line-height:1.42;-webkit-print-color-adjust:exact;print-color-adjust:exact;background:#e9edf2}\n.pg{width:210mm;height:297mm;background:#fff;margin:0 auto 10px;position:relative;overflow:hidden;page-break-after:always;display:flex;flex-direction:column}\n.hd{background:linear-gradient(90deg,#12263f,#1f3f66);color:#fff;padding:13px 22px 11px;display:flex;justify-content:space-between;align-items:flex-end}\n.hd .k{font-size:9px;letter-spacing:.14em;opacity:.75;text-transform:uppercase}\n.hd h1{margin:2px 0 0;font-size:20px;font-weight:700;letter-spacing:-.01em}\n.hd .hr{text-align:right;font-size:9px;opacity:.85}\n.hd .hr .px{font-size:19px;font-weight:700;opacity:1}\n.bd{padding:12px 22px 0;flex:1;display:flex;flex-direction:column;gap:9px}\n.ft{padding:6px 22px 9px;font-size:7.6px;color:#7b8a9a;display:flex;justify-content:space-between;border-top:1px solid #e6ebf1}\nh2{font-size:11.5px;margin:0 0 5px;text-transform:uppercase;letter-spacing:.08em;color:#12263f;display:flex;align-items:center;gap:7px}\nh2 .n{background:#12263f;color:#fff;border-radius:3px;padding:1px 6px;font-size:9.5px}\nh2 small{font-weight:400;text-transform:none;letter-spacing:0;color:#7b8a9a;font-size:9px;margin-left:auto}\n.card{border:1px solid #e2e8ef;border-radius:7px;padding:9px 11px;background:#fff}\n.tint-r{background:#fdf1ef;border-color:#f3c7c0}.tint-g{background:#eef8f3;border-color:#bfe3d0}.tint-a{background:#fdf6e9;border-color:#f1d9a6}.tint-b{background:#eef4fb;border-color:#c7dbef}\n.row{display:flex;gap:9px}.row>*{flex:1}\n.dec{display:grid;grid-template-columns:205px 1fr;gap:10px;align-items:stretch}\n.verd{background:#fdf1ef;border:2px solid #c0392b;border-radius:8px;padding:9px 12px}\n.verd .t{font-size:9px;letter-spacing:.12em;color:#c0392b;font-weight:700}\n.verd .v{font-size:25px;font-weight:800;color:#c0392b;line-height:1.05;margin:3px 0}\n.verd .s{font-size:9.5px}\n.flow{display:grid;grid-template-columns:1fr 22px 1fr 22px 1fr;align-items:center}\n.fbox{border-radius:7px;padding:7px 9px;font-size:9.4px;border:1px solid}\n.fbox b.h{display:block;font-size:8.4px;letter-spacing:.1em;text-transform:uppercase;margin-bottom:2px}\n.arr{font-size:18px;text-align:center;color:#1f2d3d;font-weight:700}\n.stack{display:flex;flex-direction:column;gap:5px}\n.kpis{display:grid;grid-template-columns:1fr 18px 1fr 18px 1fr 1fr 1fr;align-items:stretch}\n.kpi{border-radius:7px;padding:7px 9px;border:1px solid #e2e8ef}\n.kpi .l{font-size:8px;letter-spacing:.09em;text-transform:uppercase;color:#5d6d7e;font-weight:600}\n.kpi .v{font-size:18px;font-weight:800;margin:1px 0}\n.kpi .d{font-size:8.6px;color:#5d6d7e}\n.ka{display:flex;align-items:center;justify-content:center;font-size:16px;font-weight:800;color:#1f2d3d}\n.g{color:#0f8a5f}.r{color:#c0392b}.a{color:#b9770e}.b{color:#1f6fb2}\nsvg.chart{width:100%;height:auto;display:block}\nsvg .ax{font-size:8.5px;fill:#7b8a9a}\nsvg .lv{font-size:9px;fill:#fff;font-weight:700}\nsvg .ev{font-size:9px;fill:#b9770e;font-weight:700}\nsvg .ev2{font-size:8px;fill:#b9770e}\nsvg .arw{font-size:10px;font-weight:800}\nsvg .arw.g{fill:#0f8a5f}svg .arw.r{fill:#c0392b}\nsvg .ma{font-size:8.5px;font-weight:700}\nsvg .ann{font-size:8.5px;fill:#5d6d7e}\nsvg .bv{font-size:8.5px;fill:#1f2d3d;font-weight:600}\nsvg .mg{font-size:8px;fill:#c0392b;font-weight:600}\nsvg .pl{font-size:9px;font-weight:700}\nsvg .pv{font-size:9px;fill:#1f2d3d}\nsvg .arwb{font-size:8.6px;fill:#1f2d3d;font-weight:600}\nsvg.mini{width:100%;height:auto;display:block}\n.leg{font-size:8.3px;color:#5d6d7e;display:flex;gap:12px;flex-wrap:wrap}\n.leg i{display:inline-block;width:14px;height:3px;vertical-align:middle;margin-right:4px}\ntable{width:100%;border-collapse:collapse;font-size:9.2px}\nth{background:#12263f;color:#fff;text-align:left;font-weight:600;padding:4px 6px;font-size:8.5px}\ntd{padding:3.5px 6px;border-bottom:1px solid #eef1f5;vertical-align:top}\ntd.n{text-align:right;white-space:nowrap}\n.pill{display:inline-block;border-radius:10px;padding:0 7px;font-size:8.3px;font-weight:700;line-height:15px}\n.p-r{background:#f8d7d2;color:#a93226}.p-g{background:#cdebdc;color:#0e6e4c}.p-a{background:#f8e5bf;color:#8a5a06}.p-n{background:#e6ebf1;color:#4a5a6b}.p-b{background:#d4e4f5;color:#1a5a92}\n.note{font-size:8.3px;color:#6b7a8a}\nul.t{margin:3px 0 0;padding-left:14px}ul.t li{margin:1.5px 0}\n.mat{display:grid;grid-template-columns:78px 1fr 1fr;gap:4px;font-size:8.8px}\n.mat div{border-radius:5px;padding:5px 6px}\n.mat .hdc{background:#12263f;color:#fff;font-weight:700;font-size:8.3px;text-align:center}\n.mat .rl{background:#e9eef4;font-weight:700;display:flex;align-items:center}\n.tl{display:grid;grid-template-columns:1fr 20px 1fr 20px 1fr;align-items:center}\n.tag{font-size:7.6px;font-weight:700;letter-spacing:.08em;text-transform:uppercase;color:#7b8a9a}\n.big{font-size:15px;font-weight:800}\n.cols3{display:grid;grid-template-columns:1fr 1fr 1fr;gap:9px}\n.cols2{display:grid;grid-template-columns:1.15fr 1fr;gap:9px}\n";
const MES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];
const fd = (iso) => (iso ? `${+iso.slice(8, 10)} ${MES[+iso.slice(5, 7) - 1]}${iso.slice(0, 4) !== new Date().toISOString().slice(0, 4) ? " " + iso.slice(0, 4) : ""}` : "—");
const pct = (v, d = 1) => (v == null || !Number.isFinite(v) ? "—" : `${sgn(v, d)} %`);
const big = (v, mon) => (window.SCRFmt?.big ? window.SCRFmt.big(v, mon) : nf(v / 1e6, 0) + " M");
const cl = (v) => (v == null ? "" : v > 0 ? "g" : v < 0 ? "r" : "");
const secES = (x) => (window.SCRSector ? window.SCRSector(x) : x || "");
const pill = (t, k) => `<span class="pill p-${k}">${esc(t)}</span>`;
const MARK = (id, col) => `<marker id="${id}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="${col}"/></marker>`;

/* ---------- gráfico de velas con niveles y flechas ---------- */
function svgChart(p, F, mur, r) {
  const n0 = p.t.length, N = Math.min(150, n0), T = p.t.slice(-N), O = p.o.slice(-N), Hh = p.h.slice(-N), L = p.l.slice(-N), C = p.c.slice(-N);
  const sma = (k) => { const out = []; for (let i = n0 - N; i < n0; i++) { if (i < k - 1) { out.push(null); continue; } let s = 0; for (let j = i - k + 1; j <= i; j++) s += p.c[j]; out.push(s / k); } return out; };
  const m50 = sma(50), m200 = sma(200);
  const last = T[T.length - 1], ev = F.ev.fecha && F.ev.dias != null && F.ev.dias >= 0 && F.ev.dias <= 70 ? F.ev.fecha : null;
  const fut = []; let d = new Date(last + "T00:00:00Z"); const fin = ev ? new Date(new Date(ev + "T00:00:00Z").getTime() + 3 * 864e5) : new Date(d.getTime() + 28 * 864e5);
  while (d < fin) { d = new Date(d.getTime() + 864e5); if (d.getUTCDay() % 6) fut.push(d.toISOString().slice(0, 10)); }
  const W = 760, Hg = 450, pL = 8, pR = 150, pT = 16, pB = 26, n = N + fut.length;
  const vals = [...Hh, ...L, ...m50.filter((x) => x), ...m200.filter((x) => x), F.res, F.rompe, F.sop].filter((x) => x != null && Number.isFinite(x));
  let lo = Math.min(...vals), hi = Math.max(...vals); const pad = (hi - lo) * 0.06; lo -= pad; hi += pad;
  const X = (i) => pL + (i + 0.5) * (W - pL - pR) / n, Y = (v) => pT + (hi - v) / (hi - lo) * (Hg - pT - pB), bw = (W - pL - pR) / n * 0.62;
  const s = [`<svg viewBox="0 0 ${W} ${Hg}" class="chart" xmlns="http://www.w3.org/2000/svg"><defs>${MARK("ag", "#0f8a5f")}${MARK("ar", "#c0392b")}</defs>`];
  const paso = (hi - lo) > 0 ? 10 ** Math.floor(Math.log10((hi - lo) / 5)) * ([1, 2, 5].find((k) => ((hi - lo) / 5) / (10 ** Math.floor(Math.log10((hi - lo) / 5))) <= k * 1.5) || 10) : 1;
  for (let v = Math.ceil(lo / paso) * paso; v <= hi; v += paso) s.push(`<line x1="${pL}" x2="${W - pR}" y1="${Y(v).toFixed(1)}" y2="${Y(v).toFixed(1)}" stroke="#eef1f5"/><text x="${W - pR + 4}" y="${(Y(v) + 3).toFixed(1)}" class="ax">${nf(v, v >= 100 ? 0 : 2)}</text>`);
  /* fase 28: el primer mes, si empieza a media pantalla de otro, montaba su etiqueta sobre la siguiente («mayjun»): se omite si quedan menos de 24 px */
  const mk = []; let pm = null; T.forEach((t, i) => { if (t.slice(5, 7) !== pm) { mk.push([X(i), MES[+t.slice(5, 7) - 1]]); pm = t.slice(5, 7); } });
  mk.forEach(([x, l], k) => { if (k === 0 && mk[1] && mk[1][0] - x < 24) return; s.push(`<text x="${x.toFixed(1)}" y="${Hg - 8}" class="ax">${l}</text>`); });
  if (F.res != null && F.sop != null) s.push(`<rect x="${pL}" y="${Y(F.res).toFixed(1)}" width="${W - pL - pR}" height="${(Y(F.sop) - Y(F.res)).toFixed(1)}" fill="#f4f7fb"/>`);
  const line = (a, col) => `<polyline points="${a.map((v, i) => (v == null ? null : `${X(i).toFixed(1)},${Y(v).toFixed(1)}`)).filter(Boolean).join(" ")}" fill="none" stroke="${col}" stroke-width="1.6"/>`;
  s.push(line(m200, "#8e44ad"), line(m50, "#e67e22"));
  for (let i = 0; i < N; i++) {
    const up = C[i] >= O[i], col = up ? "#0f8a5f" : "#c0392b";
    s.push(`<line x1="${X(i).toFixed(1)}" x2="${X(i).toFixed(1)}" y1="${Y(Hh[i]).toFixed(1)}" y2="${Y(L[i]).toFixed(1)}" stroke="${col}" stroke-width="0.9"/>`);
    const y1 = Y(Math.max(O[i], C[i])), y2 = Y(Math.min(O[i], C[i]));
    s.push(`<rect x="${(X(i) - bw / 2).toFixed(1)}" y="${y1.toFixed(1)}" width="${bw.toFixed(1)}" height="${Math.max(0.8, y2 - y1).toFixed(1)}" fill="${col}"/>`);
  }
  /* etiquetas a la derecha: se separan si se pisan */
  const tags = [];
  const hl = (v, col, lab, dash = "", w = 1.4, linea = true) => { if (v == null) return; if (linea) s.push(`<line x1="${pL}" x2="${W - pR}" y1="${Y(v).toFixed(1)}" y2="${Y(v).toFixed(1)}" stroke="${col}" stroke-width="${w}" ${dash}/>`); tags.push({ y: Y(v), col, lab }); };
  hl(m200[N - 1], "#8e44ad", `Media 200 · ${nf(m200[N - 1], 2)}`, "", 1, false);
  hl(m50[N - 1], "#e67e22", `Media 50 · ${nf(m50[N - 1], 2)}`, "", 1, false);
  hl(F.rompe, "#0f8a5f", `Ruptura ${nf(F.rompe, 2)}`, 'stroke-dasharray="5 3"');
  hl(F.res, "#1f6fb2", `Resistencia ${nf(F.res, 2)}`);
  hl(F.P, "#1f2d3d", `Precio ${nf(F.P, 2)}`, 'stroke-dasharray="2 2"', 1);
  hl(F.sop, "#c0392b", `Soporte ${nf(F.sop, 2)}`);
  tags.sort((a, b) => a.y - b.y); for (let i = 1; i < tags.length; i++) if (tags[i].y - tags[i - 1].y < 18) tags[i].yt = (tags[i - 1].yt ?? tags[i - 1].y) + 18;
  tags.forEach((g) => { const yt = g.yt ?? g.y; s.push(`<line x1="${W - pR}" x2="${W - pR + 30}" y1="${g.y.toFixed(1)}" y2="${yt.toFixed(1)}" stroke="${g.col}"/><rect x="${W - pR + 30}" y="${(yt - 8).toFixed(1)}" width="118" height="16" rx="3" fill="${g.col}"/><text x="${W - pR + 35}" y="${(yt + 4).toFixed(1)}" class="lv">${esc(g.lab)}</text>`); });
  if (ev) { const ie = N + fut.findIndex((x) => x >= ev); if (ie >= N) s.push(`<line x1="${X(ie).toFixed(1)}" x2="${X(ie).toFixed(1)}" y1="${pT}" y2="${Hg - pB}" stroke="#d68910" stroke-dasharray="3 3"/><text x="${(X(ie) - 4).toFixed(1)}" y="${pT + 10}" class="ev" text-anchor="end">Resultados ${fd(ev)}</text>`);
    const ini = new Date(new Date(ev + "T00:00:00Z").getTime() - 30 * 864e5).toISOString().slice(0, 10), io = N + fut.findIndex((x) => x >= ini);
    if (F.opcUS !== false && ini > last && io >= N) s.push(`<line x1="${X(io).toFixed(1)}" x2="${X(io).toFixed(1)}" y1="${pT + 16}" y2="${Hg - pB}" stroke="#d68910" stroke-opacity=".45" stroke-dasharray="1 3"/><text x="${(X(io) - 4).toFixed(1)}" y="${pT + 26}" class="ev2" text-anchor="end">${fd(ini)}: se leen las opciones</text>`); }
  const xp = X(N - 1) + 10, yp = Y(F.P);
  if (F.res != null) s.push(`<line x1="${xp}" y1="${(yp - 4).toFixed(1)}" x2="${xp}" y2="${(Y(F.res) + 4).toFixed(1)}" stroke="#0f8a5f" stroke-width="1.8" marker-end="url(#ag)"/><text x="${xp + 5}" y="${((yp + Y(F.res)) / 2).toFixed(1)}" class="arw g">${pct((F.res / F.P - 1) * 100)}</text>`);
  if (F.sop != null) s.push(`<line x1="${xp}" y1="${(yp + 4).toFixed(1)}" x2="${xp}" y2="${(Y(F.sop) - 4).toFixed(1)}" stroke="#c0392b" stroke-width="1.8" marker-end="url(#ar)"/><text x="${xp + 5}" y="${((yp + Y(F.sop)) / 2 + 4).toFixed(1)}" class="arw r">${pct((F.sop / F.P - 1) * 100)}</text>`);
  const imx = Hh.indexOf(Math.max(...Hh));
  s.push(`<text x="${(X(imx) + 7).toFixed(1)}" y="${(Y(Hh[imx]) + 9).toFixed(1)}" class="ann">máx. ${nf(Hh[imx], 2)} (${fd(T[imx])}) → hoy ${pct((F.P / Hh[imx] - 1) * 100, 0)}</text>`);
  s.push("</svg>");
  return s.join("");
}
/* ---------- barras de ventas (trimestres de la SEC o ejercicios) ---------- */
function svgBars(c, m) {
  const Z = window.SCRConclusion, q = c.q || [];
  let vals;
  if (q.length >= 4) {
    vals = q.slice(-5).map((x) => [Z.qLabel(x), x[2], x[3] != null && x[2] ? (x[3] / x[2]) * 100 : null]);
    if (m?.ventas?.["0q"]?.[0] > 0) vals.push(["previsto", m.ventas["0q"][0], null]);
  } else {
    const an = c.d?.anual || {}, ys = Object.keys(an).sort().slice(-5);
    vals = ys.filter((y) => an[y]?.ventas > 0).map((y) => [y, an[y].ventas, (an[y].beneficio_neto ?? an[y].bn) != null ? ((an[y].beneficio_neto ?? an[y].bn) / an[y].ventas) * 100 : null]);   /* fase 28: la clave es beneficio_neto */
  }
  if (!vals.length) return '<div class="note">Sin ventas en la fuente.</div>';
  const W = 340, Hh = 150, mx = Math.max(...vals.map((x) => x[1])) * 1.12, step = Math.min(56, 300 / vals.length), bw = step * 0.68;
  const s = [`<svg viewBox="0 0 ${W} ${Hh}" xmlns="http://www.w3.org/2000/svg" class="mini">`];
  vals.forEach(([lab, v, mg], k) => {
    const x = 40 + k * step, h = (v / mx) * 95, est = mg == null && lab === "previsto";
    s.push(`<rect x="${x.toFixed(1)}" y="${(120 - h).toFixed(1)}" width="${bw.toFixed(1)}" height="${h.toFixed(1)}" ${est ? 'fill="#eaf2fb" stroke="#1f6fb2" stroke-dasharray="3 2"' : `fill="${k >= vals.length - 3 ? "#1f6fb2" : "#7a96b3"}"`}/>`);
    s.push(`<text x="${(x + bw / 2).toFixed(1)}" y="${(116 - h).toFixed(1)}" class="bv" text-anchor="middle">${nf(v / 1e6, 0)}</text><text x="${(x + bw / 2).toFixed(1)}" y="134" class="ax" text-anchor="middle">${esc(lab)}</text>`);
    if (mg != null) s.push(`<text x="${(x + bw / 2).toFixed(1)}" y="146" class="mg" text-anchor="middle">${nf(mg, 1)} %</text>`);
  });
  s.push(`${vals.some((x) => x[2] != null) ? '<text x="0" y="146" class="mg">m. neto</text>' : ""}</svg>`);
  return s.join("");
}
function svgReac(R, hab) {
  if (!R.length) return '<div class="note">Sin reacciones a resultados en la historia.</div>';
  const W = 330, Hh = 140, mx = Math.max(10, ...R.map((x) => Math.abs(x.v))) , k = 52 / mx, step = Math.min(39, 310 / R.length);
  const s = [`<svg viewBox="0 0 ${W} ${Hh}" xmlns="http://www.w3.org/2000/svg" class="mini"><line x1="6" x2="${W - 6}" y1="64" y2="64" stroke="#c9d3de"/>`];
  if (hab) { [1, -1].forEach((g) => s.push(`<line x1="6" x2="${W - 6}" y1="${(64 - g * hab * k).toFixed(1)}" y2="${(64 - g * hab * k).toFixed(1)}" stroke="#d68910" stroke-dasharray="3 3" stroke-width=".8"/>`)); s.push(`<text x="${W - 6}" y="${(64 - hab * k - 3).toFixed(1)}" class="ev2" text-anchor="end">± ${nf(hab, 1)} % habitual</text>`); }
  R.slice(-8).forEach((x, i) => {
    const xx = 16 + i * step, h = Math.abs(x.v) * k, y = x.v > 0 ? 64 - h : 64;
    s.push(`<rect x="${xx}" y="${y.toFixed(1)}" width="${(step * 0.62).toFixed(1)}" height="${h.toFixed(1)}" fill="${x.v > 0 ? "#0f8a5f" : "#c0392b"}"/><text x="${(xx + step * 0.31).toFixed(1)}" y="${(x.v > 0 ? y - 3 : y + h + 9).toFixed(1)}" class="bv" text-anchor="middle">${sgn(x.v, 1)}</text><text x="${(xx + step * 0.31).toFixed(1)}" y="${Hh - 2}" class="ax" text-anchor="middle">${esc(x.f.slice(2, 7))}</text>`);
  });
  s.push("</svg>");
  return s.join("");
}
/* ---------- puente de valoración en una recta ---------- */
function svgPuente(E, obj, P, cur) {
  /* fase 28: etiquetas sin solaparse aunque dos puntos estén cerca (XOM y KO, 27-dic: «Analistas 12 m» encima de «+15 % según
     los analistas»). Cada etiqueta va en el primer nivel libre; el % de los analistas va en su propia etiqueta. */
  const pts = [[E.puente.anterior, "#c0392b", "Método anterior", `${nf(E.puente.anterior, 1)} ${cur}`], [E.S[1].px, "#b9770e", "Nuestro valor hoy", `${nf(E.S[1].px, 1)} ${cur}`], [P, "#1f2d3d", "Precio", `${nf(P, 1)} ${cur}`]];
  if (obj) pts.push([obj.media, "#1f6fb2", "Analistas 12 m", `${nf(obj.media, 1)} ${cur} (${pct((obj.media / P - 1) * 100, 0)})`]);
  const vs = pts.map((x) => x[0]).filter((v) => v > 0), hi = Math.max(...vs) * 1.08, lo = 0;
  const W = 700, y0 = 112, x = (v) => 40 + ((Math.max(lo, v) - lo) / (hi - lo)) * (W - 80), cw = 5.6;
  const libre = (occ, lv, a, b) => !(occ[lv] || []).some(([c, d]) => a < d + 8 && b > c - 8);
  const coloca = (occ, cx, txt, max) => { const w = txt.length * cw, a = cx - w / 2, b = cx + w / 2; let lv = 0; while (lv < max - 1 && !libre(occ, lv, a, b)) lv++; (occ[lv] = occ[lv] || []).push([a, b]); return lv; };
  const occA = [], occB = [], top = [], bot = [];
  pts.filter(([v]) => v > 0).sort((a, b) => a[0] - b[0]).forEach(([v, col, a, b]) => { const lv = coloca(occA, x(v), a.length > b.length ? a : b, 4); top.push({ cx: x(v), col, a, b, ya: y0 - 16 - lv * 26 }); });
  const arcs = [];
  const arc = (a, b, col, mk, txt) => { if (!(a > 0) || !(b > 0)) return; const cx = (x(a) + x(b)) / 2, lv = coloca(occB, cx, txt, 3); arcs.push(`<path d="M${(x(a) + (a < b ? 6 : -6)).toFixed(1)},${y0 + 9} Q${cx.toFixed(1)},${y0 + 40} ${(x(b) + (a < b ? -6 : 6)).toFixed(1)},${y0 + 9}" fill="none" stroke="${col}" stroke-width="1.5" stroke-dasharray="4 3" marker-end="url(#${mk})"/>`); bot.push(`<text x="${cx.toFixed(1)}" y="${y0 + 46 + lv * 14}" class="arwb" text-anchor="middle" style="fill:${col}">${esc(txt)}</text>`); };
  const bpx = E.S[1].px;
  arc(E.puente.anterior, bpx, "#1f2d3d", "a2", `año base, margen y consenso: ${sgn(bpx - E.puente.anterior, 1)} ${cur}`);
  arc(bpx, P, bpx < P ? "#c0392b" : "#0f8a5f", "a3", bpx < P ? `el precio está un ${nf((P / bpx - 1) * 100, 0)} % por encima` : `el precio está un ${nf((1 - P / bpx) * 100, 0)} % por debajo`);
  const Hh = y0 + 52 + Math.max(0, occB.length - 1) * 14, yT = Math.min(...top.map((t) => t.ya)) - 20, dy = Math.min(0, yT);
  const s = [`<svg viewBox="0 ${dy} ${W} ${Hh - dy}" xmlns="http://www.w3.org/2000/svg" class="mini"><defs>${MARK("a2", "#1f2d3d")}${MARK("a3", "#c0392b")}${MARK("a4", "#1f6fb2")}</defs><line x1="30" x2="${W - 30}" y1="${y0}" y2="${y0}" stroke="#c9d3de" stroke-width="2"/>`];
  top.forEach((t) => s.push(`<line x1="${t.cx.toFixed(1)}" x2="${t.cx.toFixed(1)}" y1="${t.ya + 3}" y2="${y0 - 6}" stroke="${t.col}" stroke-opacity=".35"/><circle cx="${t.cx.toFixed(1)}" cy="${y0}" r="6" fill="${t.col}"/><text x="${t.cx.toFixed(1)}" y="${t.ya - 12}" class="pl" text-anchor="middle" style="fill:${t.col}">${esc(t.a)}</text><text x="${t.cx.toFixed(1)}" y="${t.ya}" class="pv" text-anchor="middle">${esc(t.b)}</text>`));
  s.push(...arcs, ...bot, "</svg>");
  return s.join("");
}

/* fase 28 (28-dic, AAPL: «CONDICIONADA» se salía del recuadro con la letra del equipo de Borja): el tamaño sale de la palabra más
   larga con un margen para letras anchas (Arial negrita ≈ 0,78 em por mayúscula) y, al abrir el documento, FIT reduce cualquier
   «.fit» que aún no quepa, sea cual sea la letra instalada */
const fsDec = (t) => Math.max(14, Math.min(25, Math.floor(176 / (Math.max(...String(t).toUpperCase().split(/\s+/).map((w) => w.length)) * 0.78))));
const FIT = "<script>window.fitPdf=()=>document.querySelectorAll('.fit').forEach((e)=>{let f=parseFloat(getComputedStyle(e).fontSize);while(e.scrollWidth>e.clientWidth+1&&f>9){f-=0.5;e.style.fontSize=f+'px';}});window.fitPdf();<\/script>";

/* ---------- las 4 páginas ---------- */
async function html(sym) {
  const Pd = window.SCRPdf, Z = window.SCRConclusion;
  if (!Pd || !Z || Pd.c.r.sym !== sym) throw new Error("Abre el informe del valor antes de descargar el PDF.");
  const { c, o, cr, TR, wR, E, cur } = Pd, r = c.r, HZ = Z.HZ, F = HZ.F, C = Z.conclusionHz(F), D = Z.motorDecision(F, C, HZ.T), M = Z.mapaNatenberg(F, HZ.I?.ev?.opc);
  const m = c.d?.m || null, mur = c.d?.murphy || null;
  let p = null; try { p = await window.SCRChart.loadPrices(sym); } catch { p = null; }
  const R = p ? Z.reacciones(p) : [];
  const obj = F.obj ? { media: F.obj.media, up: F.obj.up } : null;
  const CV = Z.crecVentas(m, c), H12 = C.hz.find((x) => x.id === "12m"), HL = C.hz.find((x) => x.id === "largo");
  const q = c.q || [], L = q[q.length - 1], qa = L ? q.find((x) => Math.abs(new Date(x[0]) - new Date(L[0]) - (-365 * 864e5)) <= 20 * 864e5) : null;
  const gV = L && qa && qa[2] > 0 ? (L[2] / qa[2] - 1) * 100 : null, gB = L && qa && qa[8] > 0 && L[8] != null ? (L[8] / qa[8] - 1) * 100 : null;
  const mn = q.slice(-3).map((x) => (x[3] != null && x[2] ? (x[3] / x[2]) * 100 : null)).filter((x) => x != null);
  /* fase 28: sin trimestres SEC (Europa, Asia) las tres cifras salen de las cuentas anuales de Yahoo, con su año a la vista
     (SAN.MC, 27-dic: tres tarjetas vacías «sin trimestres SEC») */
  const An = Object.entries(c.d?.anual || {}).filter(([, v]) => v && v.ventas > 0).sort(([a], [b]) => a.localeCompare(b)), A1 = An[An.length - 1], A0 = An[An.length - 2];
  const gpa = (k) => (A1 && A0 && A1[1][k] != null && A0[1][k] > 0 ? (A1[1][k] / A0[1][k] - 1) * 100 : null);
  const aK = !L && A1 && A0 ? { y: A1[0], y0: A0[0], gV: gpa("ventas"), gB: gpa("bpa") ?? gpa("beneficio_neto"), bTxt: gpa("bpa") != null ? "BPA" : "Beneficio neto",
    mn: [A0, A1].map(([, v]) => (v.beneficio_neto != null ? (v.beneficio_neto / v.ventas) * 100 : null)), v1: A1[1].ventas, v0: A0[1].ventas } : null;
  const n = (k) => cr.filter((x) => x[1] === k).length;
  const kd = D.cls === "ok" ? "g" : D.cls === "te" ? "a" : "r";
  const verd = `<div class="verd" style="border-color:${kd === "g" ? "#0f8a5f" : kd === "a" ? "#b9770e" : "#c0392b"};background:${kd === "g" ? "#eef8f3" : kd === "a" ? "#fdf6e9" : "#fdf1ef"}"><div class="t ${kd}">DECISIÓN HOY · REGLAS</div><div class="v ${kd} fit" style="font-size:${fsDec(D.t)}px">${esc(D.t.toUpperCase())}</div><div class="s"><b>Por qué:</b> ${D.why}</div></div>`;
  const flow = `<div class="flow">
      <div class="fbox tint-b"><b class="h b">Hoy · ${nf(F.P, 2)}</b>${esc(D.t)}: ${esc(D.sub)}.</div><div class="arr">→</div>
      <div class="stack">
        <div class="fbox tint-g"><b class="h g">${F.rompe != null ? `Si cierra &gt; ${nf(F.rompe, 2)}` : "Sin resistencia en 12 meses"}</b>${F.rompe != null ? `Ruptura válida (o 2 cierres &gt; ${nf(F.res, 2)}). <b>Recalcular</b> el plan; entrar solo con R/R ≥ 3 : 1.` : "No hay objetivo para medir la recompensa."}</div>
        <div class="fbox tint-r"><b class="h r">${F.ultMin != null ? `Si cierra &lt; ${nf(F.ultMin, 2)}` : "Sin mínimo de reacción"}</b>${F.ultMin != null ? "Último mínimo de reacción perdido: tendencia girada; <b>cancelar</b> el escenario alcista o salir si se tiene." : "Sin regla de salida técnica."}</div>
      </div><div class="arr">→</div>
      <div class="fbox tint-a"><b class="h a">${F.ev.fecha && F.ev.dias >= 0 ? `${fd(F.ev.fecha)} · resultados` : "Resultados"}</b>${F.ev.fecha && F.ev.dias >= 0 ? `${F.opcUS === false ? `Reacción habitual a resultados: ${F.ev.hab ? `<b>± ${nf(F.ev.hab, 1)} %</b>` : "sin historia suficiente"}. Sin opciones en el screener (solo EE. UU.).` : `${F.ev.dias > 30 ? `Desde el <b>${fd(new Date(new Date(F.ev.fecha + "T00:00:00Z") - 30 * 864e5).toISOString().slice(0, 10))}</b> se leen las opciones.` : "Opciones en lectura."}${F.ev.hab ? ` Si pagan <b>≥ ${nf(F.ev.hab * 1.2, 1)} %</b> (1,2 × su ${nf(F.ev.hab, 1)} % habitual), riesgo del evento <b>alto</b>.` : ""}`}` : "Sin fecha en la fuente."}</div></div>`;
  const kpi = (l, v, d, k) => `<div class="kpi tint-${k}"><div class="l">${l}</div><div class="v ${k === "b" ? "b" : k === "a" ? "a" : k === "r" ? "r" : "g"}">${v}</div><div class="d">${d}</div></div>`;
  const kpis = `<div class="kpis">
      ${aK ? kpi(`Ventas ${aK.y} interanual`, pct(aK.gV), `${big(aK.v1, r.moneda_fin || r.moneda)} frente a ${big(aK.v0, r.moneda_fin || r.moneda)} · cuentas anuales`, aK.gV == null ? "b" : aK.gV >= 0 ? "g" : "r")
        : kpi(L ? `Ventas ${esc(Z.qLabel(L))} interanual` : "Ventas", pct(gV), L ? `${big(L[2], r.moneda_fin || r.moneda)}${qa ? ` frente a ${big(qa[2], r.moneda_fin || r.moneda)}` : ""}` : "sin cuentas", gV == null ? "b" : gV >= 0 ? "g" : "r")}
      <div class="ka">→</div>
      ${aK ? kpi(`${aK.bTxt} ${aK.y} interanual`, pct(aK.gB), aK.gB != null && aK.gV != null ? `crece ${aK.gB > aK.gV ? "<b>más</b>" : "<b>menos</b>"} que las ventas` : "—", aK.gB == null ? "b" : aK.gB >= 0 ? "g" : "r")
        : kpi("BPA diluido interanual", pct(gB), gB != null && gV != null ? `crece ${gB > gV ? "<b>más</b>" : "<b>menos</b>"} que las ventas` : "—", gB == null ? "b" : gB >= 0 ? "g" : "r")}
      <div class="ka">⇢</div>
      ${aK && aK.mn[0] != null && aK.mn[1] != null ? kpi("Margen neto", `${nf(aK.mn[0], 1)} → ${nf(aK.mn[1], 1)} %`, `${aK.y0} → ${aK.y}: ${aK.mn[1] < aK.mn[0] ? "baja" : "sube o se mantiene"}`, aK.mn[1] < aK.mn[0] ? "a" : "g")
        : kpi("Margen neto", mn.length >= 2 ? `${nf(mn[0], 1)} → ${nf(mn[mn.length - 1], 1)} %` : "—", mn.length >= 2 ? (mn[mn.length - 1] < mn[0] ? "baja en los últimos trimestres" : "sube o se mantiene") : "sin cuentas", mn.length >= 2 && mn[mn.length - 1] < mn[0] ? "a" : "g")}
      <div style="margin-left:9px">${kpi("Analistas · 12 meses", obj ? `${nf(obj.media, 0)} <span style="font-size:11px">${esc(cur)}</span>` : "—", obj ? `${pct(obj.up, 0)} · su objetivo, no el nuestro` : "sin objetivo fiable", "b")}</div>
      <div style="margin-left:9px">${kpi("Riesgo · peor crisis", wR?.v != null ? pct(wR.v, 0) : "—", wR ? `${esc(wR.e.etiqueta || wR.e.nombre)}${TR ? ` · tamaño máx. ${nf(TR.p * 100, 1)} %` : ""}` : "sin stress test", "r")}</div></div>`;
  const b = E ? E.S[1] : null;
  const cards = `<div class="cols3">
      <div class="card"><div class="tag">Negocio</div>${esc(secES(r.sector))}${r.industria ? ` · ${esc(r.industria)}` : ""}.${CV["0y"] ? ` Ventas del año en curso previstas: <b>${big(m.ventas["0y"][0], r.moneda_fin || r.moneda)} (${pct(CV["0y"].g)})</b>.` : ""}${CV["+1y"] ? ` El año siguiente, ${pct(CV["+1y"].g)}.` : ""}</div>
      <div class="card"><div class="tag">Valoración</div>${b && b.px > 0 ? `Escenario base <b>${nf(b.px, 2)} ${esc(cur)}</b> (${pct(b.up, 0)} frente al precio). ${esc(HL?.l ? `Largo plazo: ${HL.l}.` : "")}` : esc(E?.na || "Sin valoración por flujo de caja.")}</div>
      <div class="card"><div class="tag">Técnico (Murphy)</div>Tendencia diaria <b class="${F.diaria === "alcista" ? "g" : F.diaria === "bajista" ? "r" : ""}">${esc(F.diaria || "—")}</b>, semanal <b class="${F.semanal === "alcista" ? "g" : F.semanal === "bajista" ? "r" : ""}">${esc(F.semanal || "—")}</b>.${mur?.fr_indice ? ` Fuerza relativa frente a su índice <b class="${mur.fr_indice.sube ? "g" : "r"}">${mur.fr_indice.sube ? "al alza" : "a la baja"}</b> (línea ${mur.fr_indice.sube ? "sobre" : "bajo"} su media de 50 sesiones; ${pct(mur.fr_indice.c3m)} frente al índice en 3 meses).` : ""}${mur?.rsi?.div ? ` Divergencia ${esc(mur.rsi.div.tipo)} ${mur.rsi.div.confirmada ? "confirmada" : "sin confirmar"}.` : ""}</div></div>`;
  const legend = `<div class="leg"><span><i style="background:#e67e22"></i>Media 50</span><span><i style="background:#8e44ad"></i>Media 200</span><span><i style="background:#1f6fb2"></i>Resistencia${mur?.resistencia ? `: ${mur.resistencia.cambio_papel ? "antiguo mínimo" : "máximo"} del ${fd(mur.resistencia.fecha)}` : ""}</span><span><i style="background:#c0392b"></i>Soporte${mur?.soporte ? `: ${mur.soporte.cambio_papel ? "antiguo máximo" : "mínimo"} del ${fd(mur.soporte.fecha)}` : ""}</span><span><i style="background:#0f8a5f"></i>Ruptura válida = resistencia + 3 %</span></div>`;
  const head = (k, h, rr) => `<div class="hd"><div><div class="k">${k}</div><h1>${h}</h1></div><div class="hr">${rr}</div></div>`;
  const foot = (t, i) => `<div class="ft"><span>${t}</span><span>${i} / 4</span></div>`;
  const nom = esc(r.nombre || r.sym);
  const p1 = `<section class="pg">${head(`${nom} · ${esc(r.sym)} · ${esc(secES(r.sector))}`, "Informe de inversión", `<div class="px">${nf(F.P, 2)} ${esc(cur)}</div>cierre del ${fmtDate(F.fechaP)}${r.r1a != null ? ` · 1 año ${pct(r.r1a)}` : ""}${r.r3m != null ? ` · 3 meses ${pct(r.r3m)}` : ""}`)}
    <div class="bd"><div class="dec">${verd}<div><h2>Estrategia <small>qué hacer según lo que pase</small></h2>${flow}</div></div>
      <div><h2><span class="n">1</span> Precio y niveles <small>velas diarias · ${p ? Math.min(150, p.t.length) : 0} sesiones · Murphy</small></h2><div class="card" style="padding:6px 8px 4px">${p && mur ? svgChart(p, F, mur, r) : '<div class="note">Sin velas o sin lectura de Murphy.</div>'}${legend}</div></div>
      ${kpis}${cards}</div>${foot(`Screener de Borja · datos al cierre del ${fmtDate(F.fechaP)} · reglas fijas, sin ventaja demostrada · no es asesoramiento`, 1)}</section>`;
  const li = (x) => { const [t, s] = String(x).split("|"); return `<li>${esc(t)}${s ? ` <span class="note">(${esc(s)})</span>` : ""}</li>`; };
  const sup = E ? `<table><thead><tr><th>Supuesto</th><th>Hoy (fase 24)</th><th>Efecto en el puente</th></tr></thead><tbody>
      <tr><td>Año base</td><td>${esc(E.base?.src || "")} · ${big(E.base?.v, E.moneda)}</td><td class="n ${cl(E.puente.base)}">${sgn(E.puente.base, 2)}</td></tr>
      <tr><td>Margen de caja libre</td><td>${nf(E.mBase, 1)} % · ${E.estable ? "el actual, estable" : `media del actual (${nf(E.mAct, 1)} %) y la mediana (${nf(E.mMed, 1)} %)`}</td><td class="n ${cl(E.puente.margen)}">${sgn(E.puente.margen, 2)}</td></tr>
      <tr><td>Crecimiento</td><td>${E.cons?.g1 != null ? `año 1 ${pct(E.cons.g1)} (consenso) → ${pct(E.gBase)} en el año 5` : `${pct(E.gBase)} 5 años (su historia)`}</td><td class="n ${cl(E.puente.consenso)}">${sgn(E.puente.consenso, 2)}</td></tr>
      <tr><td>Tasa de descuento</td><td>WACC ${nf(E.k, 1)} % (beta ${nf(E.beta, 2)})</td><td class="n">—</td></tr>
      <tr><td>Pagos en acciones</td><td>${E.sbc ? `${nf(E.sbc.pct, 1)} % de las ventas, como gasto` : "sin dato: no se restan"}</td><td class="n">—</td></tr></tbody></table>
      <div class="note" style="margin-top:4px">${E.ciclico ? "<b>Valor cíclico:</b> su historia mide el ciclo y el valor depende de en qué punto esté. " : ""}${E.gi?.g != null ? `El precio pide crecer un <b>${pct(E.gi.g)}</b> al año 5 años desde el año base; la valoración espera ${pct(F.largo?.gm)} (su historia: ${pct(E.cg)}).` : ""} Escenarios por reglas, no precio objetivo.</div>` : `<div class="note">${esc(E?.na || "Sin valoración por flujo de caja.")}</div>`;
  const ventasT = ["0q", "0y", "+1y"].filter((k) => CV[k]).map((k) => `<tr><td>${k === "0q" ? "Trimestre en curso" : k === "0y" ? "Año en curso" : "Año siguiente"}</td><td class="n">${big(m.ventas[k][0], r.moneda_fin || r.moneda)}</td><td class="n ${cl(CV[k].g)}">${pct(CV[k].g)}</td></tr>`).join("");
  const rv = m?.rev?.["+1y"];
  const mk = `<div class="card tint-b"><div class="tag">Qué espera el mercado</div>${obj ? `<div class="big b">${nf(obj.media, 2)} ${esc(cur)} <span style="font-size:10px">(${pct(obj.up, 0)})</span></div>${m?.obj?.n ? `${m.obj.n} analistas · ` : ""}rango ${nf(m?.obj?.min, 0)}-${nf(m?.obj?.max, 0)}` : "Sin objetivo fiable de los analistas."}${m?.obj?.reparto ? `<br>Recomendaciones: <b>${m.obj.reparto[0] || 0}</b> compra fuerte · <b>${m.obj.reparto[1] || 0}</b> compra · <b>${m.obj.reparto[2] || 0}</b> mantener · <b>${(m.obj.reparto[3] || 0) + (m.obj.reparto[4] || 0)}</b> venta` : ""}${rv?.actual != null ? `<br>BPA del año siguiente ${nf(rv.actual, 2)}, revisado <b class="${cl(rv.r90)}">${pct(rv.r90)}</b> en 90 días` : ""}${r.per > 0 ? `<br>Precio / beneficio: <b>${nf(r.per, 1)}×</b> pasado${r.per_fwd > 0 ? ` → <b>${nf(r.per_fwd, 1)}×</b> previsto` : ""}` : ""}</div>`;
  const p2 = `<section class="pg">${head(`${esc(r.sym)} · ${nom}`, "Negocio y valoración", "qué ha pasado · qué vale · qué espera el mercado")}
    <div class="bd"><div class="cols2"><div class="card"><h2><span class="n">2</span> Qué ha pasado <small>${q.length >= 4 ? "ventas trimestrales · SEC" : "ventas anuales"}</small></h2>${svgBars(c, m)}</div>
      <div class="card"><h2>La lectura</h2><ul class="t">${(o.favor || []).slice(0, 4).map(li).join("")}${(o.contra || []).slice(0, 3).map(li).join("")}</ul></div></div>
      <div class="card"><h2><span class="n">3</span> Qué vale · puente de valoración <small>${esc(cur)} por acción</small></h2>${E && b && b.px > 0 ? svgPuente(E, obj, F.P, cur) : ""}${sup}</div>
      <div class="cols3">${mk}<div class="card"><div class="tag">Ventas previstas (calculadas)</div>${ventasT ? `<table><tbody>${ventasT}</tbody></table><div class="note">Crecimiento frente a las ventas reales del mismo periodo (fase 23).</div>` : '<div class="note">Sin consenso de ventas.</div>'}</div>
        <div class="card tint-r"><div class="tag">Qué cambiaría la tesis</div><ul class="t">${(o.inv || []).slice(0, 4).map((x) => `<li>${x}</li>`).join("")}</ul></div></div>
      <div class="card"><h2>Horizontes <small>fase 22 · reglas</small></h2><table><tbody>${C.hz.map((h) => `<tr><td style="width:110px"><b>${esc(h.t)}</b></td><td style="width:95px">${pill(h.l, h.l === "a favor" || h.l === "bajo" ? "g" : h.l === "en contra" || h.l === "alto" ? "r" : h.l === "mixta" || h.l === "normal" ? "a" : "n")}</td><td>${h.f}</td></tr>`).join("")}</tbody></table></div></div>
    ${foot("Fuentes: SEC (10-K, 10-Q), Yahoo Finance vía yfinance (uso personal), módulos del screener", 2)}</section>`;
  const altT = `<table><thead><tr><th>Alternativa</th><th>Qué haría falta</th><th>Decisión</th></tr></thead><tbody>${D.alt.map(([a, bb, cc]) => `<tr><td><b>${esc(a)}</b></td><td>${bb}</td><td>${pill(cc, cc === "Elegida" ? "g" : cc === "Descartada" ? "r" : cc === "Condicionada" || cc === "Pendiente" || cc === "Alternativa" ? "a" : "n")}</td></tr>`).join("")}</tbody></table>`;
  const evIni = F.ev.fecha ? new Date(new Date(F.ev.fecha + "T00:00:00Z") - 30 * 864e5).toISOString().slice(0, 10) : null;
  const tl = `<div class="tl"><div class="fbox tint-b"><b class="h b">Hoy · ${fd(new Date().toISOString().slice(0, 10))}</b>${M.est ? `Lectura fiable: ${esc(M.est)}.` : esc(M.motivo || "sin lectura")}</div><div class="arr">→</div>
      <div class="fbox tint-a">${M.noUS ? '<b class="h a">Sin lectura</b>La cadena de opciones solo se lee para valores de EE. UU.: el riesgo del evento se mide solo con su reacción habitual.' : `<b class="h a">${evIni ? `Desde el ${fd(evIni)}` : "Ventana de lectura"}</b>Movimiento que pagan las opciones (straddle en el dinero) y probabilidades por precio.`}</div><div class="arr">→</div>
      <div class="fbox tint-r"><b class="h r">${F.ev.fecha ? fd(F.ev.fecha) : "Resultados"}</b>Resultados. Reacción habitual: <b>${F.ev.hab ? `± ${nf(F.ev.hab, 1)} %` : "sin historia suficiente"}</b>${R.length ? ` (mediana de ${R.length})` : ""}.</div></div>`;
  const thr = F.ev.hab ? `<table><tbody><tr><td>${pill("alta", "r")}</td><td>≥ <b>${nf(F.ev.hab * 1.2, 1)} %</b></td><td>1,2 × lo habitual: opciones <b>caras</b>.</td></tr><tr><td>${pill("moderada", "a")}</td><td>${nf(F.ev.hab * 0.8, 1)}-${nf(F.ev.hab * 1.2, 1)} %</td><td>En línea con su historia.</td></tr><tr><td>${pill("baja", "g")}</td><td>≤ <b>${nf(F.ev.hab * 0.8, 1)} %</b></td><td>0,8 × lo habitual: opciones <b>baratas</b>.</td></tr></tbody></table>` : '<div class="note">Sin previsión: hacen falta 4 reacciones previas.</div>';
  const NAT = ["bajista", "neutral", "alcista"].map((d) => `<div class="rl">${d}</div>${["baja", "moderada", "alta"].map((v) => { const on = M.dir === d && (M.vol === v || (!M.vol && false)); const t = { "bajista|baja": "Vertical bajista a débito", "bajista|moderada": "No operar (sin cortos)", "bajista|alta": "Vertical bajista a crédito", "neutral|baja": "Comprar straddle", "neutral|moderada": "No operar", "neutral|alta": "Comprar mariposa", "alcista|baja": "Vertical alcista a débito", "alcista|moderada": "Solo la acción", "alcista|alta": "Vertical alcista a crédito" }[`${d}|${v}`]; return `<div class="${on ? "tint-g" : M.dir === d ? "tint-b" : "tint-a"}" style="${on ? "border:2px solid #0f8a5f" : M.dir === d ? "border:1px solid #1f6fb2" : ""}">${t}${on ? " ◀" : ""}</div>`; }).join("")}`).join("");
  const calT = D.cal.length ? `<table><thead><tr><th>Cuándo</th><th>Qué mirar</th><th>Si pasa…</th><th>…entonces</th></tr></thead><tbody>${D.cal.map(([a, bb, cc, dd, k]) => `<tr><td>${a}</td><td>${bb}</td><td>${cc}</td><td class="${k === "pos" ? "g" : k === "neg" ? "r" : "a"}"><b>→ ${dd}</b></td></tr>`).join("")}</tbody></table>` : '<div class="note">Sin niveles ni fechas que vigilar.</div>';
  const p3 = `<section class="pg">${head(`${esc(r.sym)} · ${nom}`, "Estrategia y opciones", "el motor compara alternativas y puede no operar")}
    <div class="bd"><div class="card"><h2><span class="n">4</span> Alternativas evaluadas hoy <small>fase 25</small></h2>${altT}<div class="note" style="margin-top:4px">${D.tengo}</div></div>
      <div class="card"><h2><span class="n">5</span> Opciones · resultados <small>Natenberg, ap. D, p. 454</small></h2>${tl}
        <div class="row" style="margin-top:7px"><div><div class="tag">${M.noUS ? "Reacciones a resultados" : "Cómo se leerá el movimiento implícito"}</div>${M.noUS ? "" : thr}<div style="margin-top:6px">${svgReac(R, F.ev.hab)}</div></div>
          <div><div class="tag">Mapa dirección × volatilidad · riesgo definido</div><div class="mat" style="grid-template-columns:70px 1fr 1fr 1fr"><div></div><div class="hdc">Baja</div><div class="hdc">Moderada</div><div class="hdc">Alta</div>${NAT}</div>
            <div class="note" style="margin-top:5px">→ Con la tendencia <b>${esc(M.dir)}</b>, ${esc(r.sym)} va en esa fila; ${M.vol ? `la volatilidad <b>${esc(M.vol)}</b> (${nf(M.k, 2)} veces lo habitual) da: <b>${esc(M.est)}</b> — ${esc(M.det || "")}; ${esc(M.riesgo || "")}.` : M.noUS ? "la columna no se puede decidir: sin opciones para este valor en el screener." : "la columna la decidirá el movimiento implícito cuando se lea."} Sin ventaja demostrada.</div></div></div></div>
      <div class="card"><h2><span class="n">6</span> Calendario de vigilancia</h2>${calT}</div>
      <div class="card tint-a"><h2>Qué cancela cualquier plan</h2>Cierre por debajo del último mínimo de reacción${F.ultMin != null ? ` (${nf(F.ultMin, 2)})` : ""}, resultados o guía que rebajen el crecimiento previsto, datos de precio con más de 5 días o imposibilidad de fijar una pérdida máxima.${TR ? ` <b>Tamaño máximo por riesgo: ${nf(TR.p * 100, 1)} % de la cartera</b> (límite: ${esc(TR.lim)}).` : ""}</div></div>
    ${foot("Opciones: cadena de Yahoo, straddle en el dinero (Natenberg) · técnico: Murphy, caps. 4, 9, 10 y 16 · Claude no ejecuta operaciones", 3)}</section>`;
  const murT = mur ? `<table><tbody>
      <tr><td>Tendencia diaria</td><td>${pill(mur.diaria || "—", mur.diaria === "alcista" ? "g" : mur.diaria === "bajista" ? "r" : "n")} medias de 50 ${esc(mur.m50_dir || "")} y 200 ${esc(mur.m200_dir || "")}</td><td class="note">cap. 9, pp. 228-229</td></tr>
      <tr><td>Tendencia semanal</td><td>${pill(mur.semanal || "—", mur.semanal === "alcista" ? "g" : mur.semanal === "bajista" ? "r" : "n")} media de 40 semanas ${nf(mur.m40s, 2)}</td><td class="note">cap. 9, p. 240</td></tr>
      <tr><td>Soporte / resistencia</td><td>${mur.soporte ? `${nf(mur.soporte.p, 2)} (${fd(mur.soporte.fecha)})` : "—"} / ${mur.resistencia ? `${nf(mur.resistencia.p, 2)} (${fd(mur.resistencia.fecha)})` : "—"}</td><td class="note">cap. 4, pp. 81-90</td></tr>
      <tr><td>Retroceso</td><td>${mur.retro ? `${nf(mur.retro.pct, 0)} % · ${esc(mur.retro.zona)}` : "—"}</td><td class="note">cap. 4, p. 112</td></tr>
      <tr><td>RSI 14</td><td>${nf(mur.rsi?.v, 1)} · umbrales ${mur.rsi?.alto}/${mur.rsi?.bajo}</td><td class="note">cap. 10, p. 266</td></tr>
      <tr><td>Divergencia</td><td>${mur.rsi?.div ? pill(`${mur.rsi.div.tipo} ${mur.rsi.div.confirmada ? "confirmada" : "sin confirmar"}`, mur.rsi.div.tipo === "alcista" ? "g" : "r") : "ninguna en 60 días"}</td><td class="note">cap. 10, pp. 266-269</td></tr>
      <tr><td>Fuerza relativa</td><td>${mur.fr_indice ? `índice ${mur.fr_indice.sube ? "al alza" : "a la baja"} (${pct(mur.fr_indice.c3m)} en 3 m)` : "—"}${mur.fr_sector ? ` · sector ${mur.fr_sector.sube ? "al alza" : "a la baja"} (${pct(mur.fr_sector.c3m)} en 3 m)` : ""}</td><td class="note">cap. 17, pp. 446-447</td></tr></tbody></table>` : '<div class="note">Sin lectura de Murphy.</div>';
  const rows = (o.rows || []).filter((x) => x.v != null).sort((a2, b2) => a2.v - b2.v).slice(0, 5);
  const riskT = rows.length ? `<table><thead><tr><th>Escenario</th><th class="n">${esc(r.sym)}</th><th class="n">Su bolsa</th><th>Veredicto</th></tr></thead><tbody>${rows.map((x) => `<tr><td>${esc(x.e.etiqueta || x.e.nombre)}</td><td class="n ${cl(x.v)}">${pct(x.v, 0)}</td><td class="n">${pct(x.ref, 0)}</td><td>${pill(x.ver || "—", x.ver === "Rompe" ? "r" : x.ver === "Tensión" ? "a" : "g")}</td></tr>`).join("")}</tbody></table>` : '<div class="note">Sin stress test.</div>';
  const SEMK = { bien: ["bien", "g"], neutro: ["neutro", "n"], ojo: ["vigilar", "a"], mal: ["mal", "r"], sd: ["s. d.", "n"] };
  const crT = `<div style="margin-bottom:4px">${pill(`${n("bien")} bien`, "g")} ${pill(`${n("neutro")} ${n("neutro") === 1 ? "neutro" : "neutros"}`, "n")} ${pill(`${n("ojo")} a vigilar`, "a")} ${pill(`${n("mal")} mal`, "r")} ${pill(`${n("sd")} sin dato`, "n")}</div><table><tbody>${cr.map(([t, k, d2]) => `<tr><td>${pill(SEMK[k][0], SEMK[k][1])}</td><td>${esc(t)}: ${esc(d2)}</td></tr>`).join("")}</tbody></table>`;
  const qT = q.length ? `<table><thead><tr><th>Trimestre</th><th class="n">Ventas</th><th class="n">M. bruto</th><th class="n">M. operativo</th><th class="n">M. neto</th><th class="n">BPA</th></tr></thead><tbody>${q.slice(-5).map((x) => `<tr><td>${esc(Z.qLabel(x))}</td><td class="n">${nf(x[2] / 1e6, 1)}</td><td class="n">${x[5] != null ? nf((x[5] / x[2]) * 100, 1) + " %" : "—"}</td><td class="n">${x[4] != null ? nf((x[4] / x[2]) * 100, 1) + " %" : "—"}</td><td class="n">${x[3] != null ? nf((x[3] / x[2]) * 100, 1) + " %" : "—"}</td><td class="n">${nf(x[8], 2)}</td></tr>`).join("")}</tbody></table><div class="note">Ventas en millones (${esc(r.moneda_fin || r.moneda || "")}).</div>` : '<div class="note">Sin trimestres de la SEC (fuera de EE. UU.).</div>';
  const per = { "0q": "Trimestre en curso", "+1q": "Trimestre siguiente", "0y": "Año en curso", "+1y": "Año siguiente" };
  const bpaT = m?.bpa ? `<table><thead><tr><th>Periodo</th><th class="n">BPA previsto</th><th class="n">Rango</th><th class="n">Analistas</th><th class="n">Revisión 90 d</th></tr></thead><tbody>${Object.keys(per).filter((k) => m.bpa[k]).map((k) => `<tr><td>${per[k]}</td><td class="n">${nf(m.bpa[k][0], 2)}</td><td class="n">${nf(m.bpa[k][1], 2)}-${nf(m.bpa[k][2], 2)}</td><td class="n">${m.bpa[k][3] ?? "—"}</td><td class="n ${cl(m.rev?.[k]?.r90)}">${pct(m.rev?.[k]?.r90)}</td></tr>`).join("")}</tbody></table>${m.sorpresas?.length ? `<div class="note" style="margin-top:4px">Sorpresas de BPA: ${m.sorpresas.slice(-4).map((x) => `${fd(x[0])} ${pct(x[3])}`).join(" · ")}.</div>` : ""}` : '<div class="note">Sin consenso de BPA.</div>';
  const p4 = `<section class="pg">${head(`${esc(r.sym)} · ${nom}`, "Anexo · técnico, riesgo y método", "para comprobar cada cifra")}
    <div class="bd"><div class="cols2"><div class="card"><h2><span class="n">A</span> Lista de Murphy <small>cap. 19, p. 476</small></h2>${murT}</div><div class="card"><h2><span class="n">B</span> Riesgo</h2>${riskT}<div style="margin-top:6px">Balance con el beneficio −30 %: ${o.B?.ver ? pill(o.B.ver.toLowerCase(), o.B.ver === "Aguanta" ? "g" : o.B.ver === "Tensión" ? "a" : "r") : "sin prueba"}.${TR ? `<br>Tamaño máximo: <b>${nf(TR.p * 100, 1)} %</b> (límite: ${esc(TR.lim)}).` : ""}</div></div></div>
      <div class="cols2"><div class="card"><h2><span class="n">C</span> Lista de comprobación <small>${cr.length} criterios</small></h2>${crT}</div>
        <div class="card"><h2><span class="n">D</span> Método y control</h2><ul class="t"><li>Un solo precio de referencia (${nf(F.P, 2)}, cierre del ${fmtDate(F.fechaP)}) para todos los porcentajes.</li><li>Crecimientos previstos calculados frente a las ventas reales, nunca el campo de la fuente.</li><li>Margen de caja = flujo operativo − inversión − pagos en acciones, sobre ventas.</li><li>Cada frase se comprueba contra su dato en todo el universo antes de publicar.</li><li>Ninguna regla técnica ni de opciones tiene ventaja demostrada.</li></ul><div class="note" style="margin-top:6px">Fuentes: SEC EDGAR, Yahoo Finance vía yfinance (uso personal), módulos del screener. Murphy, <i>Análisis técnico de los mercados financieros</i>; Natenberg, <i>Option Volatility and Pricing</i>. Reglas fijas; no es asesoramiento financiero.</div></div></div>
      <div class="cols2"><div class="card"><h2><span class="n">E</span> Trimestres <small>SEC 10-Q / 10-K</small></h2>${qT}</div><div class="card"><h2><span class="n">F</span> Consenso de BPA</h2>${bpaT}</div></div></div>
    ${foot(`Informe generado el ${fmtDate(new Date().toISOString().slice(0, 10))} · 4 páginas`, 4)}</section>`;
  return `<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><title>Informe ${esc(r.sym)} · ${new Date().toISOString().slice(0, 10)}</title><style>${CSS}.fit{white-space:normal;overflow-wrap:normal;overflow:hidden}</style></head><body>${p1}${p2}${p3}${p4}${FIT}</body></html>`;
}
async function imprimir(sym) {
  let h;
  try { h = await html(sym); } catch (e) { alert(e.message); return; }
  const f = document.createElement("iframe");
  f.style.cssText = "position:fixed;right:0;bottom:0;width:0;height:0;border:0";
  document.body.appendChild(f);
  f.contentDocument.open(); f.contentDocument.write(h); f.contentDocument.close();
  setTimeout(() => { f.contentWindow.focus(); f.contentWindow.print(); setTimeout(() => f.remove(), 60000); }, 400);
}
window.SCRInformePDF = { html, imprimir };
})();
