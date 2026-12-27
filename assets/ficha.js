/* Screener · Ficha de empresa 2.0 (Fase 6): página propia #/empresa/SYM/<apartado> con 9 apartados en la barra lateral.
   Cada cifra lleva su fuente y su fecha. Datos: data/universe.json (fila), data/t/SYM.json (cuentas: SEC en EE. UU., Yahoo en Europa). */
(() => {
"use strict";
const H = window.SCR;
const { esc, nf, sgn, fmtDate } = H;
const K = () => window.SCRKit;
const DET = {};                 // data/t/SYM.json ya leídos
const today = () => new Date().toISOString().slice(0, 10);
const daysTo = (d) => (d ? Math.round((new Date(d + "T00:00:00Z") - new Date(today() + "T00:00:00Z")) / 864e5) : null);

/* ---------- datos ---------- */
function row(sym) { return K()?.E.uni?.filas.find((x) => x.sym === sym) || null; }
function detail(sym) {
  if (DET[sym] && DET[sym] !== "…") return DET[sym];
  if (!DET[sym]) {
    DET[sym] = "…";
    /* 24: con los datos del mercado (consenso) para que la valoración parta del año en curso */
    const j = (u) => fetch(u).then((x) => (x.ok ? x.json() : null)).catch(() => null);
    Promise.all([j(`data/t/${encodeURIComponent(sym)}.json`), j(`data/m/${encodeURIComponent(sym.replace("/", "_"))}.json`)])
      .then(([d, m]) => { DET[sym] = { ...(d || {}), m: m || null }; if (H.S.ficha?.sym === sym) H.render(); });
  }
  return null;
}
/* trimestres SEC: [fin, presentado, ventas, bn, ebit, bruto, activos, patrimonio, bpa (ajustado por splits), periodo, forma,
   cfo_acumulado, caja + inversiones a corto, deuda financiera, acciones diluidas medias (ajustadas), factor de split aplicado] */
const Q = { fin: 0, pres: 1, v: 2, bn: 3, ebit: 4, bruto: 5, act: 6, pat: 7, bpa: 8, per: 9, forma: 10, cfo: 11, caja: 12, deuda: 13, acc: 14, split: 15 };
/* ejercicios SEC: [fin, presentado, ventas, bn, ebit, patrimonio, deuda, cfo, capex, acciones, activos, bruto, ac, pc,
   caja + inv. cp, pagos con acciones, intereses, vencimientos 12 m, vencimientos año 2, recompras, acciones diluidas medias] */
const FY = { fin: 0, pres: 1, v: 2, bn: 3, ebit: 4, pat: 5, deuda: 6, cfo: 7, capex: 8, acc: 9, act: 10, bruto: 11, ac: 12, pc: 13,
  caja: 14, sbc: 15, int: 16, v1: 17, v2: 18, rec: 19, accd: 20 };
function qLabel(q, short) {
  const p = q[Q.per], m = /^(FY|CY)(\d{4})Q([1-4])$/.exec(p || "");
  if (m) return short ? `T${m[3]} ${m[2].slice(2)}` : `T${m[3]} ${m[1] === "FY" ? "FY" : ""}${m[2]}`;
  const y = +q[Q.fin].slice(0, 4), t = Math.floor((+q[Q.fin].slice(5, 7) - 1) / 3) + 1;
  return short ? `T${t} ${String(y).slice(2)}` : `T${t} ${y}`;
}
const dd = (a, b) => (new Date(b) - new Date(a)) / 864e5;
function yearAgo(rows, i) {   // el mismo trimestre del año anterior (cierre 350-380 días antes)
  for (let j = i - 1; j >= 0; j--) { const g = dd(rows[j][0], rows[i][0]); if (g >= 350 && g <= 380) return j; if (g > 380) break; }
  return -1;
}
const chg = (a, b) => (a == null || b == null || !(b > 0) ? null : (a / b - 1) * 100);
const chgAbs = (a, b) => (a == null || b == null || b === 0 ? null : ((a - b) / Math.abs(b)) * 100);
/* flujo de caja operativo de cada trimestre a partir del acumulado del ejercicio */
function cfoQ(rows) {
  return rows.map((q, i) => {
    const m = /Q([1-4])$/.exec(q[Q.per] || ""); if (q[Q.cfo] == null || !m) return null;
    if (m[1] === "1") return q[Q.cfo];
    const p = rows[i - 1]; if (!p || p[Q.cfo] == null || !p[Q.per] || p[Q.per].slice(0, -1) !== q[Q.per].slice(0, -1)) return null;
    return q[Q.cfo] - p[Q.cfo];
  });
}
function nextLabel(q) {
  const m = /^(FY|CY)(\d{4})Q([1-4])$/.exec(q?.[Q.per] || ""); if (!m) return "";
  const t = +m[3] === 4 ? 1 : +m[3] + 1, y = +m[3] === 4 ? +m[2] + 1 : +m[2];
  return `T${t} ${m[1] === "FY" ? "FY" : ""}${y}`;
}
function ctx(sym) { const r = row(sym); return r ? ctxDe(r, detail(sym)) : null; }
function ctxDe(r, d) {
  const sec = d?.sec, q = (sec?.q || []).filter((x) => x[Q.v] != null || x[Q.bn] != null), fy = sec?.fy || [];
  return { r, d, sec, q, fy, us: !!(sec && q.length), cur: r.moneda_fin || r.moneda || "" };
}

/* ---------- formato ---------- */
const fmtM = (v, cur) => {   // importes de cuentas: millones con separador
  if (v == null) return "—";
  const a = Math.abs(v), c = cur === "USD" ? " $" : cur === "EUR" ? " €" : cur ? " " + cur : "";
  if (a >= 1e9) return nf(v / 1e6, 0) + " M" + c;
  if (a >= 1e6) return nf(v / 1e6, 1) + " M" + c;
  return nf(v, 0) + c;
};
const pill = (v, d = 1, inv) => (v == null ? "" : `<span class="pl ${(inv ? -v : v) > 0 ? "pl-p" : (inv ? -v : v) < 0 ? "pl-n" : ""}">${sgn(v, d)} %</span>`);
const dot = (k) => `<i class="dt dt-${k}" aria-hidden="true"></i>`;
const ago = (d) => { const n = d ? -daysTo(d) : null; return n == null ? "" : n === 0 ? "hoy" : n === 1 ? "ayer" : `hace ${n} días`; };
const ticker = (r) => {
  const b = r.bolsa || "", base = r.sym.replace(/\.[A-Z]+$/, "");
  const ex = /nasdaq/i.test(b) ? "NASDAQ" : /^nyse/i.test(b) ? "NYSE" : b === "MCE" || r.sym.endsWith(".MC") ? "BME" : /xetra|\.DE$/i.test(b + r.sym) ? "XETRA" : b;
  return ex ? `${ex}: ${base}` : r.sym;
};
const box = (title, body, right = "", cls = "") => `<section class="fbox ${cls}"><header><h2>${title}</h2>${right ? `<span class="fbox-r">${right}</span>` : ""}</header>${body}</section>`;

/* ---------- cabecera ---------- */
const PAIS = { "United States": "EE. UU.", Spain: "España", Germany: "Alemania", France: "Francia", Netherlands: "Países Bajos", Italy: "Italia", "United Kingdom": "Reino Unido",
  Switzerland: "Suiza", Belgium: "Bélgica", Sweden: "Suecia", Denmark: "Dinamarca", Finland: "Finlandia", Norway: "Noruega", Ireland: "Irlanda", Portugal: "Portugal", Austria: "Austria",
  Luxembourg: "Luxemburgo", Canada: "Canadá", Taiwan: "Taiwán", China: "China", Japan: "Japón", Israel: "Israel", Bermuda: "Bermudas", "Cayman Islands": "Islas Caimán", Thailand: "Tailandia" };
const IC = {
  star: "M12 3l2.6 5.6 6.1.6-4.6 4.1 1.3 6-5.4-3.1-5.4 3.1 1.3-6-4.6-4.1 6.1-.6z", cmp: "M7 7h13M17 4l3 3-3 3M17 17H4M7 14l-3 3 3 3",
  pen: "M4 20h4L19 9l-4-4L4 16z", link: "M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1" };
const ico = (k) => `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${IC[k]}"/></svg>`;
function sparkSvg(d) {
  const pts = (d?.diario || []).map((x) => x[1]).filter((v) => v != null).slice(-252);
  if (pts.length < 20) return "";
  const W = 150, Hh = 40, mn = Math.min(...pts), mx = Math.max(...pts), y = (v) => 4 + (1 - (v - mn) / (mx - mn || 1)) * (Hh - 12);
  const p = pts.map((v, i) => `${((i / (pts.length - 1)) * W).toFixed(1)},${y(v).toFixed(1)}`).join(" ");
  return `<svg class="fh-sp" width="${W}" height="${Hh}" viewBox="0 0 ${W} ${Hh}" aria-label="Precio 12 meses"><polyline fill="none" stroke="var(--good)" stroke-width="1.3" points="${p}"/><text x="${W}" y="${Hh}" text-anchor="end">12 m</text></svg>`;
}
function head(c) {
  const { r, d } = c, k = K();
  const desc = d?.desc ? d.desc.split(/(?<=\.)\s/)[0] : "";
  const fy = c.us && c.q.length ? (() => { const m = c.fy[c.fy.length - 1]?.[0]; return m && m.slice(5, 7) !== "12" ? `ejercicio fiscal hasta ${["", "enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"][+m.slice(5, 7)]}` : ""; })() : "";
  const meta = [desc && desc.length < 200 ? desc : "", k.sn(r.sector), PAIS[r.pais] || r.pais, fy].filter(Boolean).join(" · ");
  const tv = r.veredicto, w = k.isW(r.sym), cm = k.isC(r.sym), R = reading(c);
  const tk = ticker(r).split(": ");
  return `<div class="fp-head fh">
    <div class="fh-id"><div class="fh-tk">${esc(tk.length > 1 ? `${tk[1]} · ${tk[0]}` : tk[0])}</div><h1>${esc(r.nombre || r.sym)}</h1>
      <div class="fh-meta">${esc(meta)}</div>${R.head ? `<div class="fh-tesis" title="Titular generado con reglas a partir de los datos, sin IA">${esc(R.head)}</div>` : ""}</div>
    <div class="fh-px"><div class="fh-p num">${nf(r.precio, 2)}<small>${esc(r.moneda || "")}</small></div>
      <div class="fh-c num"><span class="${(r.r1d ?? 0) >= 0 ? "pos" : "neg"}">${sgn(r.r1d, 2)} %</span> <span class="fa">hoy · 1 año</span> <span class="${(r.r1a ?? 0) >= 0 ? "pos" : "neg"}">${r.r1a == null ? "—" : sgn(r.r1a, 1) + " %"}</span></div>
      <div class="fh-t">Técnico <span class="${tv === "Alcista" ? "pos" : tv === "Bajista" ? "neg" : "mu"}">${esc(tv || "—")}</span> ${H.evid("h", "r")}</div></div>
    ${sparkSvg(d)}
    <div class="fp-act"><button class="fbtn ${w ? "on" : ""}" data-watch="${esc(r.sym)}">${ico("star")}${w ? "En Watchlist" : "Añadir a Watchlist"}</button>
      <button class="fbtn ${cm ? "on" : ""}" data-cmp-toggle="${esc(r.sym)}">${ico("cmp")}${cm ? "En comparador" : "Comparar"}</button>
      <button class="fbtn pri" data-dnew="${esc(r.sym)}">${ico("pen")}Registrar decisión</button>
      <button class="fbtn ic" data-copylink="${esc(r.sym)}" title="Copiar el enlace directo a esta ficha" aria-label="Copiar enlace">${ico("link")}</button></div></div>`;
}

/* ---------- Resumen en tres columnas (diseño A) ---------- */
const sec2 = (title, body, right = "") => `<section class="fs"><h3>${title}${right ? `<span>${right}</span>` : ""}</h3>${body}</section>`;
const kvt = (rows) => `<table class="kvt">${rows.map(([a, b, tip]) => `<tr><td${tip ? ` data-tip="${esc(tip)}"` : ""}>${a}</td><td class="num">${b}</td></tr>`).join("")}</table>`;
const mm = (v) => (v == null ? "—" : v < 0 ? `(${nf(-v / 1e6, 1)})` : nf(v / 1e6, 1));
const pc = (v, d = 1) => (v == null ? "—" : v < 0 ? `<span class="neg">${sgn(v, d)} %</span>` : `${sgn(v, d)} %`);
function keyData(c) {
  const { r } = c, k = K(), x = (v, s = "×") => (v == null ? "—" : nf(v, 1) + s);
  return sec2("Datos clave", kvt([
    ["Capitalización", r.mcap ? `${nf(r.mcap / 1e6, 0)} M ${esc(r.moneda || "")}` : "—"], ["PER (12 m)", x(r.per)], ["PER previsto", x(r.per_fwd)],
    ["EV/EBITDA", x(r.ev_ebitda)], ["P/VC", x(r.pb)],
    ["Deuda neta/EBITDA", r.deuda_neta_ebitda == null ? "—" : r.deuda_neta_ebitda <= 0 ? '<span class="pos">caja neta</span>' : x(r.deuda_neta_ebitda)],
    ["ROE", r.roe == null ? "—" : nf(r.roe, 1) + " %"], ["Margen operativo", r.margen_op == null ? "—" : nf(r.margen_op, 1) + " %"],
    ["Dividendo", r.div > 0 ? nf(r.div, 2) + " %" : '<span class="mu">no reparte</span>'], ["Beta", r.beta == null ? "—" : nf(r.beta, 2)],
    ["Precio objetivo medio", r.precio_objetivo ? `${nf(r.precio_objetivo, 2)} <span class="fa">(${r.n_analistas ?? "?"} analistas)</span>` : "—"],
  ]), `Yahoo · ${fmtDate(r.fecha_fund)}`);
}
function finTable(c) {
  const cur = esc(c.cur || "");
  if (c.us) {
    const q = c.q.slice(-8), off = c.q.length - q.length, cq = cfoQ(c.q).slice(-8), L = q.length - 1;
    const yoy = (i, col) => { const j = yearAgo(c.q, off + i); return j >= 0 ? chg(q[i][col], c.q[j][col]) : null; };
    const row = (t, f, cls = "") => `<tr class="${cls}"><td>${t}</td>${q.map((x, i) => `<td class="num${i === L ? " last" : ""}">${f(x, i)}</td>`).join("")}</tr>`;
    return sec2("Cuenta de resultados trimestral", `<div class="tbl-wrap"><table class="fin"><thead><tr><th></th>${q.map((x, i) => `<th class="${i === L ? "last" : ""}">${qLabel(x, true)}${x[Q.forma] === "10-K" ? "*" : ""}</th>`).join("")}</tr></thead><tbody>
      ${row("Ingresos", (x) => mm(x[Q.v]), "k")}${row("crec. interanual", (x, i) => pc(yoy(i, Q.v)), "p")}
      ${row("Beneficio bruto", (x) => mm(x[Q.bruto]))}${row("margen bruto", (x) => (mg(x[Q.bruto], x[Q.v]) == null ? "—" : nf(mg(x[Q.bruto], x[Q.v]), 1) + " %"), "p")}
      ${row("Resultado operativo", (x) => mm(x[Q.ebit]))}
      ${row("Beneficio neto", (x) => mm(x[Q.bn]), "k")}${row("margen neto", (x) => (mg(x[Q.bn], x[Q.v]) == null ? "—" : nf(mg(x[Q.bn], x[Q.v]), 1) + " %"), "p")}
      ${row(`BPA diluido (${cur})`, (x) => (x[Q.bpa] == null ? "—" : x[Q.bpa] < 0 ? `(${nf(-x[Q.bpa], 2)})` : nf(x[Q.bpa], 2)))}
      ${row("Flujo de caja operativo", (x, i) => mm(cq[i]))}${row("caja / beneficio", (x, i) => (cq[i] == null || !x[Q.bn] ? "—" : cq[i] / x[Q.bn] < 0 ? `<span class="neg">(${nf(-cq[i] / x[Q.bn], 2)})</span>` : nf(cq[i] / x[Q.bn], 2)), "p")}
      ${row("presentado", (x) => (x[Q.pres] ? fmtDate(x[Q.pres]).replace(/ \d{4}$/, "") : "—"), "p")}
      </tbody></table></div><div class="fsrc">Millones de ${cur} salvo indicación · SEC 10-Q y 10-K originales · * 4.º trimestre deducido del 10-K (BPA aproximado) · negativos entre paréntesis · columna resaltada: último presentado</div>`,
      `M ${cur} · SEC`);
  }
  const an = c.d?.anual || {}, ys = Object.keys(an).sort().slice(-5), L = ys.length - 1;
  if (!ys.length) return sec2("Cuentas anuales", '<div class="nodata">Sin cuentas anuales en la fuente.</div>');
  const row = (t, f, cls = "") => `<tr class="${cls}"><td>${t}</td>${ys.map((y, i) => `<td class="num${i === L ? " last" : ""}">${f(an[y], i)}</td>`).join("")}</tr>`;
  const g = (i, key) => (i ? chg(an[ys[i]][key], an[ys[i - 1]][key]) : null);
  return sec2("Cuentas anuales", `<div class="tbl-wrap"><table class="fin"><thead><tr><th></th>${ys.map((y, i) => `<th class="${i === L ? "last" : ""}">${y}</th>`).join("")}</tr></thead><tbody>
    ${row("Ventas", (a) => mm(a.ventas), "k")}${row("crecimiento", (a, i) => pc(g(i, "ventas")), "p")}
    ${row("EBITDA", (a) => mm(a.ebitda))}${row("margen EBITDA", (a) => (mg(a.ebitda, a.ventas) == null ? "—" : nf(mg(a.ebitda, a.ventas), 1) + " %"), "p")}
    ${row("Beneficio neto", (a) => mm(a.beneficio_neto), "k")}${row("margen neto", (a) => (mg(a.beneficio_neto, a.ventas) == null ? "—" : nf(mg(a.beneficio_neto, a.ventas), 1) + " %"), "p")}
    ${row(`BPA (${cur})`, (a) => (a.bpa == null ? "—" : a.bpa < 0 ? `(${nf(-a.bpa, 2)})` : nf(a.bpa, 2)))}${row("Flujo de caja libre", (a) => mm(a.fcf))}
    </tbody></table></div><div class="fsrc">Millones de ${cur} · Yahoo Finance, cuentas anuales a ${fmtDate(c.r.fecha_fund)} · la fuente no da trimestres comparables en Europa · negativos entre paréntesis</div>`, `M ${cur} · Yahoo`);
}
function chartsRow(c) {
  const strip = (h) => h.replace(/^<section class="fbox ">/, '<div class="fch">').replace(/<\/section>$/, "</div>");
  return `<div class="fchs">${strip(growthBox(c))}${strip(marginsBox(c))}</div>`;
}
function scoreCol(c) {
  const { r } = c, k = K(), f = k.E.sc?.factores?.[r.sym] || {}, U = k.E.uni.filas.filter((x) => x.score != null);
  const sv = r.score, pctU = sv == null ? null : Math.round((100 * U.filter((x) => x.score < sv).length) / Math.max(1, U.length - 1));
  const S = U.filter((x) => x.sector === r.sector).sort((a, b) => b.score - a.score), pos = S.findIndex((x) => x.sym === r.sym) + 1;
  const ord = k.E.sc?.veredicto_lab?.etiqueta === "ordenación", cov = k.coverageOf(f), W = k.E.w, tw = Object.values(W).reduce((a, b) => a + (b || 0), 0) || 1;
  return sec2(`Nota de ordenación ${H.evid("e", "r")}`, `<div class="fsc"><span class="fsc-v num">${sv ?? "s. d."}</span><span class="fsc-t">${sv == null ? "no concluyente: faltan datos" : `percentil ${pctU} del universo<br>${esc(k.sn(r.sector))}: ${pos} de ${S.length}`}</span></div>
    ${ord ? '<div class="fwarn">Ordena empresas; el Laboratorio no ha demostrado que prediga rentabilidad.</div>' : ""}
    <table class="fac">${k.FACT.map(([key, t]) => { const v = f[key]; return `<tr data-tip="${esc(k.FACT_TIP[key])}"><td>${t}</td><td>${v == null ? '<span class="fa">sin dato · cuenta 50</span>' : `<span class="fbr"><i style="width:${v}%;background:${v >= 67 ? "var(--good)" : v <= 33 ? "var(--bad)" : "var(--muted)"}"></i><b></b></span>`}</td><td class="num">${v == null ? "—" : "p" + Math.round(v)}</td><td class="num fa">${Math.round((100 * (W[key] || 0)) / tw)} %</td></tr>`; }).join("")}</table>
    <div class="fsrc">Percentil dentro de su sector · línea = mediana · última columna = peso · cobertura ${cov ?? "—"} %${r.f_fs != null ? ` · F-score ${r.f_fs}/9` : ""} · <button class="link-btn" data-fsec="factores">desglose</button></div>`, `tus pesos · ${U.length} valores`);
}
function valCol(c) {
  const { r } = c, k = K(), st = k.E.sec.stats.Todos, sI = st.industria[r.industria] || {}, sS = st.sector[r.sector] || {};
  const ref = (sI.n || 0) >= 8 ? sI : sS, refN = ref === sI ? "industria" : "sector";
  const line = (t, v, m, suf, lowGood) => { if (v == null || m == null) return [t, "—"]; const d = m ? (v / m - 1) * 100 : null;
    return [t, `${nf(v, 1)}${suf} <span class="fa">vs ${nf(m, 1)}${suf}</span> ${d == null ? "" : `<span class="${(lowGood ? -d : d) > 0 ? "pos" : "neg"}">${sgn(d, 0)} %</span>`}`]; };
  return sec2(`Valoración frente a su ${refN}`, kvt([line("PER", r.per, ref.per, "×", true), line("EV/EBITDA", r.ev_ebitda, ref.ev_ebitda, "×", true), line("P/VC", r.pb, ref.pb, "×", true), line("P/Ventas", r.ps, ref.ps, "×", true)]), `mediana · ${ref.n || "—"} valores`);
}
/* ---------- fase 9 · calidad del beneficio y balance ---------- */
const FIN_SECT = new Set(["Financial Services"]);
const st3 = (v, ok, bad, hiGood = true) => (v == null ? "na" : hiGood ? (v >= ok ? "ok" : v < bad ? "bad" : "warn") : (v <= ok ? "ok" : v > bad ? "bad" : "warn"));
const FIN_CAJA = /bank|insurance|capital markets|credit services|asset management|mortgage|financial conglomerates/i;   // = FIN de tesis.js
const xx = (v, d = 1) => (v == null ? "—" : (v < 0 ? "−" : "") + nf(Math.abs(v), d) + "×");
const pp = (v, d = 1) => (v == null ? "—" : `${sgn(v, d)} %`);
function lastWith(rows, col) { for (let i = rows.length - 1; i >= 0; i--) if (rows[i][col] != null) return i; return -1; }
/* métricas: [grupo, etiqueta, valor mostrado, estado, explicación, fuente] + valores en bruto para la lectura */
function quality(c) {
  const { r } = c, out = [], M = {}, fin = FIN_SECT.has(r.sector);
  const add = (g, t, v, s, tip, src, sv) => out.push({ g, t, v, s, tip, src, sv });
  if (c.us && c.fy.length) {
    const fy = c.fy, L = fy[fy.length - 1], P = fy[fy.length - 2], y = L[0].slice(0, 4), cur = c.cur;
    const g = (x, k) => (x && x[FY[k]] != null ? x[FY[k]] : null);
    /* calidad del beneficio */
    const bn = g(L, "bn"), cfo = g(L, "cfo");
    if (bn != null && cfo != null) {
      M.conv = bn > 0 ? cfo / bn : null;
      add("b", `Conversión en caja ${y}`, bn > 0 ? xx(M.conv, 2) : '<span class="mu">pérdidas</span>', bn > 0 ? st3(M.conv, 0.9, 0.7) : "na",
        "Flujo de caja operativo / beneficio neto. Por encima de 1, el beneficio se cobra; muy por debajo, parte del beneficio son apuntes contables.", "10-K");
    }
    const l3 = fy.slice(-3), sb = l3.reduce((a, x) => a + (g(x, "bn") ?? NaN), 0), sc = l3.reduce((a, x) => a + (g(x, "cfo") ?? NaN), 0);
    if (l3.length === 3 && isFinite(sb) && isFinite(sc) && sb > 0) { M.conv3 = sc / sb; add("b", "Conversión en caja, 3 años", xx(M.conv3, 2), st3(M.conv3, 0.9, 0.7), "Suma de 3 ejercicios: corrige los años con cobros o pagos desplazados.", "10-K"); }
    const a1 = g(L, "act"), a0 = g(P, "act");
    if (bn != null && cfo != null && a1) {
      M.acr = (100 * (bn - cfo)) / (a0 ? (a1 + a0) / 2 : a1);
      add("b", "Devengos (Sloan)", pp(M.acr, 1), st3(M.acr, 0, 7, false), "(Beneficio − caja operativa) / activos medios. Negativo = el beneficio está respaldado por caja; muy alto = beneficio contable que no se cobra (señal de baja calidad, Sloan 1996).", "10-K");
    }
    const capex = g(L, "capex"), v = g(L, "v"), sbc = g(L, "sbc");
    if (cfo != null && capex != null) {
      M.fcf = cfo - capex;
      add("b", `Flujo de caja libre ${y}`, `${mm(M.fcf)} M${v ? ` <span class="fa">· ${nf((100 * M.fcf) / v, 1)} % de ventas</span>` : ""}`, M.fcf > 0 ? "ok" : "bad", "Caja operativa menos inversión en inmovilizado.", "10-K");
    }
    if (sbc != null && v) {
      M.sbc = (100 * sbc) / v;
      add("b", "Pagos con acciones", `${nf(M.sbc, 1)} % de ventas${M.fcf != null ? ` <span class="fa">· FCF tras ellos ${mm(M.fcf - sbc)} M</span>` : ""}`, st3(M.sbc, 5, 10, false),
        "Remuneración en acciones: no sale caja, pero diluye al accionista. Se suma a la caja operativa, por eso el FCF «tras pagos con acciones» es más prudente.", "10-K");
    }
    /* balance (no se interpreta igual en bancos y aseguradoras) */
    if (fin) add("s", "Balance", '<span class="mu">no comparable en financieras</span>', "na", "En bancos y aseguradoras los depósitos y reservas son su materia prima: deuda neta, cobertura y liquidez corriente no se leen como en una industrial.", "");
    else {
      const qi = lastWith(c.q, Q.deuda), qc = lastWith(c.q, Q.caja), qq = qi >= 0 ? c.q[qi] : null;
      const debt = qq ? qq[Q.deuda] : g(L, "deuda"), cash = qc >= 0 ? c.q[qc][Q.caja] : g(L, "caja"), when = qq ? qLabel(qq, true) : y;
      if (debt != null || cash != null) {
        M.nd = (debt || 0) - (cash || 0);
        const cq = cfoQ(c.q).slice(-4), cfoT = cq.length === 4 && cq.every((x) => x != null) ? cq.reduce((a, b) => a + b, 0) : cfo;
        M.ndc = M.nd <= 0 ? 0 : cfoT > 0 ? M.nd / cfoT : null;
        add("s", `Deuda neta (${when})`, M.nd <= 0 ? `<span class="pos">caja neta ${mm(-M.nd)} M</span>` : `${mm(M.nd)} M <span class="fa">· ${M.ndc == null ? "caja operativa negativa" : nf(M.ndc, 1) + " años de caja operativa"}</span>`,
          M.nd <= 0 ? "ok" : M.ndc == null ? "bad" : st3(M.ndc, 2, 4, false), "Deuda financiera (sin arrendamientos) menos caja e inversiones a corto, frente a la caja operativa de 12 meses: cuántos años tardaría en pagarla.", "10-Q/10-K");
      }
      const ebit = g(L, "ebit"), it = g(L, "int");
      if (ebit != null && it != null && it > 0) { M.cov = ebit / it; add("s", "Cobertura de intereses", xx(M.cov, 1), st3(M.cov, 8, 3), "Resultado operativo / gastos financieros del ejercicio. Por debajo de 3, una caída del beneficio compromete el pago de intereses.", "10-K"); }
      else if (ebit != null && debt != null && debt > 0 && it == null) add("s", "Cobertura de intereses", '<span class="mu">sin dato de intereses</span>', "na", "La empresa no publica el gasto financiero con una etiqueta estándar.", "10-K");
      const ac = g(L, "ac"), pcv = g(L, "pc");
      if (ac && pcv) { M.lc = ac / pcv; add("s", "Liquidez corriente", xx(M.lc, 2), st3(M.lc, 1.2, 1), "Activo corriente / pasivo corriente al cierre del ejercicio.", "10-K"); }
      const v1 = g(L, "v1"), v2 = g(L, "v2"), cashY = g(L, "caja");
      if (v1 != null) {
        M.cv = v1 > 0 && cashY != null ? cashY / v1 : null;
        add("s", "Vencimientos de deuda", `${mm(v1)} M a 12 m${v2 != null ? ` · ${mm(v2)} M el 2.º año` : ""}${M.cv != null ? ` <span class="fa">· caja ${nf(M.cv, 1)}×</span>` : ""}`,
          v1 <= 0 ? "ok" : M.cv == null ? "na" : st3(M.cv, 1.5, 1), "Principal de deuda que vence en los próximos 12 meses y en el segundo año (10-K), frente a la caja e inversiones a corto del cierre.", "10-K",
          `${mm(v1)} M a 12 m`);
      }
    }
    /* dilución */
    const qi = lastWith(c.q, Q.acc);
    if (qi >= 0) { const j = yearAgo(c.q, qi); if (j >= 0 && c.q[j][Q.acc]) { M.dil = chg(c.q[qi][Q.acc], c.q[j][Q.acc]);
      add("d", `Acciones diluidas, interanual (${qLabel(c.q[qi], true)})`, pp(M.dil, 1), st3(M.dil, 1, 3, false), "Variación de las acciones diluidas medias frente al mismo trimestre del año anterior. Negativo = recompra neta. Ajustado por splits.", "10-Q"); } }
    const d3 = fy.length >= 4 ? [fy[fy.length - 4], L] : null;
    if (d3 && g(d3[0], "accd") && g(L, "accd")) { M.dil3 = (Math.pow(g(L, "accd") / g(d3[0], "accd"), 1 / 3) - 1) * 100; add("d", "Acciones diluidas, 3 años (anual)", pp(M.dil3, 1), st3(M.dil3, 1, 3, false), "Ritmo anual compuesto de las acciones diluidas medias en 3 ejercicios (ajustado por splits).", "10-K"); }
    const rec = g(L, "rec");
    if (rec != null && rec > 0) add("d", `Recompras ${y}`, `${mm(rec)} M${M.fcf > 0 ? ` <span class="fa">· ${nf((100 * rec) / M.fcf, 0)} % del FCF</span>` : ""}`, M.fcf > 0 && rec > 1.2 * M.fcf ? "warn" : "ok", "Pagos por recompra de acciones propias. Por encima del flujo de caja libre, se financian con deuda o caja acumulada.", "10-K");
    if (c.sec.splits?.length) add("d", "Splits (5 años)", c.sec.splits.map(([d, n]) => `${fmtDate(d)} ${n >= 1 ? nf(n, 0) + ":1" : "1:" + nf(1 / n, 0)}`).join(" · "), "na", "BPA y acciones de los trimestres anteriores se muestran en la base de acciones actual.", "Yahoo");
  } else {
    const an = c.d?.anual || {}, ys = Object.keys(an).sort(), y = ys[ys.length - 1], a = y ? an[y] : null;
    if (a && a.fcf != null && a.beneficio_neto) { M.conv = a.beneficio_neto > 0 ? a.fcf / a.beneficio_neto : null;
      add("b", `FCF / beneficio ${y}`, a.beneficio_neto > 0 ? xx(M.conv, 2) : '<span class="mu">pérdidas</span>', a.beneficio_neto > 0 ? st3(M.conv, 0.8, 0.5) : "na", "Flujo de caja libre / beneficio neto (aproximación: Yahoo no da la caja operativa por separado en todas las europeas).", "Yahoo"); }
    if (!fin && (r.deuda != null || r.caja != null)) { M.nd = (r.deuda || 0) - (r.caja || 0);
      add("s", "Deuda neta", M.nd <= 0 ? `<span class="pos">caja neta ${mm(-M.nd)} M</span>` : `${mm(M.nd)} M${r.deuda_neta_ebitda != null ? ` <span class="fa">· ${nf(r.deuda_neta_ebitda, 1)}× EBITDA</span>` : ""}`,
        M.nd <= 0 ? "ok" : st3(r.deuda_neta_ebitda, 2, 3.5, false), "Deuda total (incluye arrendamientos) menos caja, según Yahoo.", "Yahoo"); }
    if (fin) add("s", "Balance", '<span class="mu">no comparable en financieras</span>', "na", "En bancos y aseguradoras deuda y liquidez no se leen como en una industrial.", "");
    add("d", "Dilución", '<span class="mu">sin dato en la fuente</span>', "na", "Yahoo no da el histórico de acciones de las europeas.", "");
  }
  /* fase 28: en bancos, aseguradoras y gestoras la caja operativa mueve depósitos y préstamos: las métricas de caja no miden la calidad
     del beneficio (JPM y SAN.MC, 27-dic: «conversión en caja −2,59×», «FCF / beneficio −1,60×» en rojo). Se quitan, como en la valoración. */
  if (FIN_CAJA.test(r.industria || "")) {
    for (const k of ["conv", "conv3", "acr", "fcf"]) M[k] = null;
    return { items: out.filter((x) => !/Conversión en caja|Devengos|Flujo de caja libre|FCF/i.test(x.t)), M };
  }
  return { items: out, M };
}
const QG = { b: "Calidad del beneficio", s: "Balance y liquidez", d: "Dilución" };
const qRow = (x) => [`${dot(x.s)} ${x.t.replace(/ \(.*\)$/, "")}`, x.sv || x.v.replace(/ <span class="fa">.*?<\/span>/g, ""), x.tip];
function qualityCol(c) {
  const { items } = quality(c); if (!items.length) return "";
  const pick = ["Conversión en caja", "Devengos", "Deuda neta", "Cobertura", "Vencimientos", "Acciones diluidas, interanual", "FCF / beneficio", "Balance"];
  const sel = items.filter((x) => pick.some((p) => x.t.startsWith(p))).slice(0, 6);
  return sec2("Calidad del beneficio y balance", kvt(sel.map(qRow)) + `<div class="fsrc"><button class="link-btn" data-fsec="fund">detalle en Fundamentales</button></div>`, c.us ? "SEC" : "Yahoo · aproximado");
}
function qualityBlock(c) {
  const { items } = quality(c); if (!items.length) return "";
  const grp = Object.entries(QG).map(([g, t]) => { const xs = items.filter((x) => x.g === g); return xs.length ? `<div>${sec2(t, `<table class="kvt">${xs.map((x) => `<tr><td data-tip="${esc(x.tip + (x.src ? " Fuente: " + x.src + "." : ""))}">${dot(x.s)} ${x.t}</td><td class="num">${x.v}</td></tr>`).join("")}</table>`)}</div>` : ""; }).join("");
  let tbl = "";
  if (c.us && c.fy.length >= 2) {
    const fy = c.fy, g = (x, k) => x[FY[k]];
    const R = [
      ["Beneficio neto", (x) => mm(g(x, "bn"))], ["Caja operativa", (x) => mm(g(x, "cfo"))],
      ["conversión en caja", (x) => (g(x, "bn") > 0 && g(x, "cfo") != null ? xx(g(x, "cfo") / g(x, "bn"), 2) : "—"), "p"],
      ["Flujo de caja libre", (x) => (g(x, "cfo") != null && g(x, "capex") != null ? mm(g(x, "cfo") - g(x, "capex")) : "—")],
      ["Pagos con acciones", (x) => mm(g(x, "sbc"))],
      ["Caja e inversiones a corto", (x) => mm(g(x, "caja"))], ["Deuda financiera", (x) => mm(g(x, "deuda"))],
      ["Deuda neta", (x) => (g(x, "deuda") == null && g(x, "caja") == null ? "—" : mm((g(x, "deuda") || 0) - (g(x, "caja") || 0)))],
      ["cobertura de intereses", (x) => (g(x, "ebit") != null && g(x, "int") > 0 ? xx(g(x, "ebit") / g(x, "int"), 1) : "—"), "p"],
      ["Recompras", (x) => mm(g(x, "rec"))], ["Acciones diluidas (M)", (x) => (g(x, "accd") == null ? "—" : nf(g(x, "accd") / 1e6, 1))],
    ];
    const L = fy.length - 1;
    tbl = sec2("Evolución anual", `<div class="tbl-wrap"><table class="fin"><thead><tr><th></th>${fy.map((x, i) => `<th class="${i === L ? "last" : ""}">${x[0].slice(0, 4)}</th>`).join("")}</tr></thead><tbody>
      ${R.map(([t, f, cls]) => `<tr class="${cls || ""}"><td>${t}</td>${fy.map((x, i) => `<td class="num${i === L ? " last" : ""}">${f(x)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>
      <div class="fsrc">Millones de ${esc(c.cur)} · SEC 10-K originales · deuda financiera sin arrendamientos · acciones ajustadas por splits · negativos entre paréntesis</div>`, "SEC");
  }
  return box("Calidad del beneficio y balance", `<div class="q3">${grp}</div>${tbl}<div class="fsrc">Punto verde = sano · círculo ámbar = vigilar · rojo = débil · gris = no aplica o sin dato. Umbrales fijos y explicados al pasar el ratón; no entran en la nota.</div>`,
    c.us ? "SEC: 10-K y 10-Q con su fecha de presentación" : "Yahoo Finance · aproximado");
}
/* trimestres de respaldo (Yahoo) posteriores al último de la SEC */
function yqBlock(c) {
  const yq = c.d?.yq; if (!yq?.length) return "";
  const lastSec = c.q.length ? c.q[c.q.length - 1][0] : "";
  const xs = yq.filter((x) => x[0] > lastSec); if (!xs.length) return "";
  return sec2("Trimestres posteriores · Yahoo (respaldo)", `<div class="tbl-wrap"><table class="fin"><thead><tr><th></th>${xs.map((x) => `<th>${fmtDate(x[0])}</th>`).join("")}</tr></thead><tbody>
    <tr class="k"><td>Ingresos</td>${xs.map((x) => `<td class="num">${mm(x[1])}</td>`).join("")}</tr><tr class="k"><td>Beneficio neto</td>${xs.map((x) => `<td class="num">${mm(x[2])}</td>`).join("")}</tr>
    <tr><td>BPA diluido</td>${xs.map((x) => `<td class="num">${x[3] == null ? "—" : x[3] < 0 ? `(${nf(-x[3], 2)})` : nf(x[3], 2)}</td>`).join("")}</tr></tbody></table></div>
    <div class="fsrc">La API de la SEC no tiene trimestres de esta empresa posteriores al ${lastSec ? fmtDate(lastSec) : "—"} (presentaciones conjuntas con filiales u otro formato). Cifras de Yahoo sin fecha de presentación: no entran en la nota ni en el Laboratorio.</div>`, "Yahoo");
}
function secResumen(c) {
  return `<div class="f3"><div class="f3a">${keyData(c)}${eventsBox(c)}${qualityBox(c)}</div>
    <div class="f3b">${finTable(c)}${yqBlock(c)}${chartsRow(c)}</div>
    <div class="f3c">${scoreCol(c)}${valCol(c)}${qualityCol(c)}</div></div>${readingBox(c)}`;
}

/* ---------- tarjetas con fuente y fecha ---------- */
function kpis(c) {
  const { r, q, fy } = c, k = K(), out = [];
  const card = (t, v, p, src, tip) => `<div class="fk"${tip ? ` data-tip="${esc(tip)}"` : ""}><span class="fk-t">${t}</span><div class="fk-v num">${v} ${p || ""}</div><div class="fk-s">${src}</div></div>`;
  if (c.us) {
    const i = q.length - 1, L = q[i], j = yearAgo(q, i), P = j >= 0 ? q[j] : null;
    const src = `SEC · ${esc(L[Q.forma] || "10-Q")}${L[Q.forma] === "10-K" ? " (trimestre deducido)" : ""} · presentado ${fmtDate(L[Q.pres])}${P ? ` · vs ${qLabel(P)}` : ""}`;
    out.push(card(`Ingresos ${qLabel(L)}`, fmtM(L[Q.v], c.cur), pill(chg(L[Q.v], P?.[Q.v])), src, "Ventas del trimestre y variación frente al mismo trimestre del año anterior"));
    out.push(card(`Beneficio neto ${qLabel(L, true).split(" ")[0]}`, fmtM(L[Q.bn], c.cur), pill(chgAbs(L[Q.bn], P?.[Q.bn])), `SEC · ${esc(L[Q.forma] || "10-Q")} · presentado ${fmtDate(L[Q.pres])}`));
    if (L[Q.bpa] != null) out.push(card(`BPA diluido ${qLabel(L, true).split(" ")[0]}`, `${nf(L[Q.bpa], 2)} $`, pill(chgAbs(L[Q.bpa], P?.[Q.bpa])), `SEC · ${esc(L[Q.forma] || "10-Q")} · presentado ${fmtDate(L[Q.pres])}${L[Q.forma] === "10-K" ? " · aproximado" : ""}`));
    else out.push(card(`Margen bruto ${qLabel(L, true).split(" ")[0]}`, L[Q.bruto] != null && L[Q.v] ? nf((100 * L[Q.bruto]) / L[Q.v], 1) + " %" : "—", "", `SEC · presentado ${fmtDate(L[Q.pres])} · sin BPA en la caché todavía`));
    const F = fy[fy.length - 1], F0 = fy[fy.length - 2];
    if (F) out.push(card(`Ingresos ejercicio ${F[0].slice(0, 4)}`, fmtM(F[FY.v], c.cur), pill(chg(F[FY.v], F0?.[FY.v])), `SEC · 10-K · presentado ${fmtDate(F[FY.pres])}`, "Ejercicio fiscal cerrado el " + fmtDate(F[0])));
  } else {
    const an = c.d?.anual || {}, ys = Object.keys(an).sort(), y = ys[ys.length - 1], y0 = ys[ys.length - 2];
    const src = `Yahoo Finance · cuentas anuales · a ${fmtDate(r.fecha_fund)}`;
    if (y) {
      out.push(card(`Ventas ${y}`, fmtM(an[y].ventas, c.cur), pill(chg(an[y].ventas, an[y0]?.ventas)), src));
      out.push(card(`Beneficio neto ${y}`, fmtM(an[y].beneficio_neto, c.cur), pill(chgAbs(an[y].beneficio_neto, an[y0]?.beneficio_neto)), src));
      out.push(card(`BPA ${y}`, an[y].bpa == null ? "—" : nf(an[y].bpa, 2), pill(chgAbs(an[y].bpa, an[y0]?.bpa)), src));
    } else out.push(card("Cuentas", "—", "", "Sin cuentas anuales en la fuente"));
    out.push(card("Margen operativo (12 m)", r.margen_op == null ? "—" : nf(r.margen_op, 1) + " %", "", `Yahoo Finance · últimos 12 meses · a ${fmtDate(r.fecha_fund)}`));
  }
  out.push(card("Precio y nota", `${nf(r.precio, 2)} <small>${esc(r.moneda || "")}</small>`, pill(r.r1d, 1),
    `${esc(k.scoreName().replace("Puntuación", "Nota"))} <b>${r.score ?? "—"}</b> · técnico ${esc(r.veredicto || "—")} · cierre ${fmtDate(r.fecha_precio)}`));
  return `<div class="fks">${out.join("")}</div>`;
}

/* ---------- gráficos SVG ---------- */
function bars(items, hiA, hiB, unit) {   // items: [etiqueta, valor]; hiA = último, hiB = comparado
  if (items.length < 2) return '<div class="nodata">Sin serie suficiente.</div>';
  const W = 560, Hh = 210, L = 44, R = 8, T = 34, B = 26, vals = items.map((x) => x[1] || 0), mx = Math.max(...vals, 0) * 1.05 || 1, mn = Math.min(0, ...vals);
  const bw = (W - L - R) / items.length, y = (v) => T + (1 - (v - mn) / (mx - mn)) * (Hh - T - B);
  const ticks = [mn, (mx + mn) / 2, mx].map((v) => `<text x="${L - 6}" y="${y(v) + 3}" text-anchor="end" class="ax">${nf(v / unit, 0)}</text><line x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}" class="gl"/>`).join("");
  const cx = (i) => L + bw * i + bw / 2;
  let h = items.map(([l, v], i) => { const c = i === hiA ? "var(--accent)" : i === hiB ? "var(--good)" : "var(--surface-3, #24406a)";
    return `<rect x="${L + bw * i + bw * 0.18}" y="${Math.min(y(v || 0), y(0))}" width="${bw * 0.64}" height="${Math.abs(y(0) - y(v || 0))}" rx="2" fill="${c}"/>
      ${i === hiA || i === hiB ? `<text x="${cx(i)}" y="${y(v || 0) - 5}" text-anchor="middle" class="bv">${nf(v / unit, 0)}</text>` : ""}
      <text x="${cx(i)}" y="${Hh - 8}" text-anchor="middle" class="ax ${i === hiA || i === hiB ? "on" : ""}">${esc(l)}</text>`; }).join("");
  if (hiA >= 0 && hiB >= 0 && items[hiB][1] > 0) {
    const g = chg(items[hiA][1], items[hiB][1]), yy = T - 14;
    h += `<path d="M${cx(hiB)} ${y(items[hiB][1]) - 18} V${yy} H${cx(hiA)} V${y(items[hiA][1]) - 18}" fill="none" stroke="var(--accent)" stroke-width="1.2"/>
      <rect x="${(cx(hiA) + cx(hiB)) / 2 - 30}" y="${yy - 10}" width="60" height="20" rx="5" fill="var(--surface)" stroke="var(--accent)"/>
      <text x="${(cx(hiA) + cx(hiB)) / 2}" y="${yy + 4}" text-anchor="middle" class="bv" fill="var(--accent)">${sgn(g, 1)} %</text>`;
  }
  return `<svg class="fsvg" viewBox="0 0 ${W} ${Hh}" role="img" aria-label="Barras">${ticks}${h}</svg>`;
}
function lines(labels, series) {   // series: [nombre, color, valores %]
  const all = series.flatMap((s) => s[2]).filter((v) => v != null && isFinite(v));
  if (labels.length < 2 || !all.length) return '<div class="nodata">Sin serie suficiente.</div>';
  const W = 560, Hh = 210, L = 40, R = 14, T = 12, B = 26, pad = Math.max(1, (Math.max(...all) - Math.min(...all)) * 0.15);
  const mn = Math.min(...all) - pad, mx = Math.max(...all) + pad, x = (i) => L + (i / (labels.length - 1)) * (W - L - R), y = (v) => T + (1 - (v - mn) / (mx - mn)) * (Hh - T - B);
  const tk = [0, 1, 2, 3, 4].map((i) => mn + ((mx - mn) * i) / 4).map((v) => `<text x="${L - 6}" y="${y(v) + 3}" text-anchor="end" class="ax">${nf(v, 0)} %</text><line x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}" class="gl"/>`).join("");
  const ln = series.map(([, c, v]) => {
    const p = v.map((z, i) => (z == null || !isFinite(z) ? null : `${x(i).toFixed(1)},${y(z).toFixed(1)}`)).filter(Boolean);
    const li = v.map((z, i) => [z, i]).filter(([z]) => z != null && isFinite(z)).pop();
    return p.length ? `<polyline points="${p.join(" ")}" fill="none" stroke="${c}" stroke-width="2"/>${li ? `<circle cx="${x(li[1])}" cy="${y(li[0])}" r="3.5" fill="${c}"/>` : ""}` : "";
  }).join("");
  return `<svg class="fsvg" viewBox="0 0 ${W} ${Hh}" role="img" aria-label="Líneas">${tk}${ln}${labels.map((l, i) => `<text x="${x(i)}" y="${Hh - 8}" text-anchor="middle" class="ax">${esc(l)}</text>`).join("")}</svg>`;
}
const legend = (items) => `<div class="flg">${items.map(([c, t]) => `<span><i style="background:${c}"></i>${t}</span>`).join("")}</div>`;
const mg = (a, b) => (a == null || !b ? null : (100 * a) / b);

function growthBox(c) {
  if (c.us) {
    const q = c.q.slice(-8), i = q.length - 1, j = yearAgo(q, i);
    return box("Crecimiento reciente", bars(q.map((x) => [qLabel(x, true), x[Q.v]]), i, j, 1e6) + legend([["var(--accent)", "Último trimestre"], ["var(--good)", "Mismo trimestre del año anterior"]]),
      `Ingresos trimestrales (M) · SEC 10-Q/10-K`);
  }
  const an = c.d?.anual || {}, ys = Object.keys(an).sort();
  return box("Crecimiento reciente", bars(ys.map((y) => [y, an[y].ventas]), ys.length - 1, ys.length - 2, 1e6) + legend([["var(--accent)", "Último ejercicio"], ["var(--good)", "Ejercicio anterior"]]),
    "Ventas anuales (M) · Yahoo Finance · la fuente no da trimestres comparables");
}
function marginsBox(c) {
  if (c.us) {
    const q = c.q.slice(-8), S = [["Bruto", "var(--accent)", q.map((x) => mg(x[Q.bruto], x[Q.v]))], ["Operativo", "var(--good)", q.map((x) => mg(x[Q.ebit], x[Q.v]))], ["Neto", "var(--warn)", q.map((x) => mg(x[Q.bn], x[Q.v]))]]
      .filter((s) => s[2].some((v) => v != null));
    const last = (v) => [...v].reverse().find((z) => z != null);
    return box("Márgenes", lines(q.map((x) => qLabel(x, true)), S) + legend(S.map(([t, col, v]) => [col, `${t} ${last(v) == null ? "—" : nf(last(v), 1) + " %"}`])), `Últimos ${q.length} trimestres · SEC`);
  }
  const an = c.d?.anual || {}, ys = Object.keys(an).sort();
  const S = [["EBITDA", "var(--good)", ys.map((y) => mg(an[y].ebitda, an[y].ventas))], ["Neto", "var(--warn)", ys.map((y) => mg(an[y].beneficio_neto, an[y].ventas))]].filter((s) => s[2].some((v) => v != null));
  const last = (v) => [...v].reverse().find((z) => z != null);
  return box("Márgenes", lines(ys, S) + legend(S.map(([t, col, v]) => [col, `${t} ${last(v) == null ? "—" : nf(last(v), 1) + " %"}`])), "Anual · Yahoo Finance (sin margen bruto en la fuente)");
}

/* ---------- calidad y trazabilidad del dato ---------- */
function discrepancy(c) {   // ventas del último ejercicio: SEC frente a Yahoo
  const an = c.d?.anual || {};
  for (const F of [...c.fy].reverse()) {
    const y = F[0].slice(0, 4), a = an[y]?.ventas;
    if (a != null && F[FY.v]) return { y, d: (a / F[FY.v] - 1) * 100 };
  }
  return null;
}
function qualityBox(c) {
  const { r } = c, k = K(), rows = [];
  const add = (t, v, st) => rows.push(`<div class="fq"><span>${t}</span><span class="fq-v">${dot(st)}${v}</span></div>`);
  const st = k.E.sec?.stats?.Todos?.sector?.[r.sector] || {};
  if (c.us) {
    const L = c.q[c.q.length - 1], age = -daysTo(L[Q.pres]);
    add("Resultados", L[Q.forma] === "10-K" ? "SEC 10-K original (trimestre deducido)" : "SEC 10-Q original", "ok");
    add("Presentación", `${fmtDate(L[Q.pres])} (${ago(L[Q.pres])})`, age > 120 ? "warn" : "ok");
    add("Cobertura fundamental", `${c.sec.nq || c.q.length} trimestres · ${c.sec.nfy || c.fy.length} ejercicios`, (c.sec.nq || 0) >= 8 ? "ok" : "warn");
  } else {
    add("Resultados", "Yahoo Finance (cuentas anuales)", "warn");
    add("Actualización", fmtDate(r.fecha_fund) + ` (${ago(r.fecha_fund)})`, -daysTo(r.fecha_fund) > 10 ? "warn" : "ok");
    add("Cobertura fundamental", `${Object.keys(c.d?.anual || {}).length} ejercicios · sin trimestres`, "warn");
  }
  const pa = -daysTo(r.fecha_precio);
  add("Precio", `${esc(r.fuente_precio || "Yahoo")} · cierre ${fmtDate(r.fecha_precio)}`, pa > 4 ? "warn" : "ok");
  add("Valoración", r.per_vs_sector != null ? "PER y EV/EBITDA frente a sector" : "Sin PER comparable", r.per_vs_sector != null ? "ok" : "warn");
  add("Comparables", `${st.n || "—"} valores del sector`, (st.n || 0) >= 8 ? "ok" : "warn");
  add("Histórico «a fecha»", c.us ? "Fechas de presentación SEC" : "No: Yahoo no da fechas de publicación", c.us ? "ok" : "warn");
  const dsc = c.us ? discrepancy(c) : null;
  if (c.us) add("Discrepancias entre fuentes", dsc ? `Ventas ${dsc.y}: Yahoo ${sgn(dsc.d, 1)} % vs SEC` : "Sin segunda fuente comparable", dsc ? (Math.abs(dsc.d) < 1 ? "ok" : "warn") : "na");
  return sec2("Calidad del dato", rows.join(""));
}

/* ---------- factores ---------- */
function factorsBox(c) {
  const { r } = c, k = K(), f = k.E.sc?.factores?.[r.sym] || {}, st = k.E.sec?.stats?.Todos?.sector?.[r.sector] || {};
  const ord = k.E.sc?.veredicto_lab?.etiqueta === "ordenación";
  return box(`Factores y scoring ${H.evid("e", "r")}`, `${ord ? `<div class="fwarn">ⓘ <b>Nota de ordenación</b>: el Laboratorio no ha validado que prediga rentabilidad.</div>` : ""}
    ${k.FACT.map(([key, t]) => { const v = f[key]; return `<div class="fbar" data-tip="${esc(k.FACT_TIP[key])}"><span>${t}</span><span class="tr"><i style="width:${v ?? 0}%;background:${v == null ? "transparent" : v >= 67 ? "var(--good)" : v <= 33 ? "var(--warn)" : "var(--muted)"}"></i></span><b class="num${v == null ? " hint" : ""}">${v == null ? "s. d." : "p" + Math.round(v)}</b></div>`; }).join("")}
    <div class="fq"><span>Comparación sectorial</span><span class="fq-v">${dot(st.n >= 8 ? "ok" : "warn")}${esc(k.sn(r.sector))} · ${st.n || "—"} valores</span></div>
    <div class="fq"><span>Cobertura de la nota</span><span class="fq-v">${(() => { const cv = k.coverageOf(f); return `${dot(cv >= 100 ? "ok" : cv >= 70 ? "warn" : "bad")}${cv ?? "—"} % del peso con dato`; })()}</span></div>
    ${r.f_fs != null ? `<div class="fq"><span>F-score de Piotroski</span><span class="fq-v">${dot(r.f_fs >= 7 ? "ok" : r.f_fs <= 3 ? "bad" : "warn")}${r.f_fs} / 9</span></div>` : ""}
    <button class="link-btn" data-fsec="factores">Ver el desglose de la nota →</button>`);
}

/* ---------- próximos eventos ---------- */
function eventsBox(c) {
  const { r } = c, rows = [], add = (t, v, st) => rows.push(`<div class="fq"><span>${t}</span><span class="fq-v">${st ? dot(st) : ""}${v}</span></div>`);
  const n = daysTo(r.resultados);
  add(`Resultados${c.us ? " " + nextLabel(c.q[c.q.length - 1]) : ""}`, r.resultados ? `<b>${fmtDate(r.resultados)}</b>${n != null && n >= 0 ? ` <span class="pl pl-i">en ${n} días</span>` : ""}` : "Sin fecha en la fuente", r.resultados ? "" : "na");
  const ex = r.exdiv, nx = daysTo(ex);
  add("Dividendo", ex && nx >= 0 ? `Ex-dividendo <b>${fmtDate(ex)}</b> <span class="pl pl-i">en ${nx} días</span>` : r.div > 0 ? `${nf(r.div, 2)} %${ex ? ` · último ex-div. ${fmtDate(ex)}` : ""}` : "No reparte", r.div > 0 ? "ok" : "na");
  const sm = window.SCRSmart, ins = sm?.ins?.(), sd = sm?.data?.();
  if (!r.sym.includes(".")) {
    if (!ins) sm?.ensureIns?.();
    const v = ins?.por_valor?.[r.sym];
    add(`Directivos (${ins?.ventana_dias || 90} días)`, !ins ? "cargando…" : v ? `${v.n_ventas} ventas · ${v.n_compras} compras${v.racimo ? " · racimo" : ""}` : "Sin operaciones", !v ? "na" : v.n_compras > v.n_ventas ? "ok" : v.n_ventas ? "warn" : "na");
  } else add("Directivos", "Formulario 4 solo existe en EE. UU.", "na");
  if (!sd) sm?.ensure?.();
  const p = sd?.por_valor?.[r.sym];
  add("Superinversores", !sd ? "cargando…" : p?.f?.length ? `${p.f.length} gestores (13F)` : "Ninguno en su último 13F", p?.f?.length ? "ok" : "na");
  add("Congreso de EE. UU.", !sd ? "cargando…" : p?.c?.length ? `${p.c.length} operaciones (12 m)` : "Sin operaciones (12 m)", p?.c?.length ? "warn" : "na");
  return sec2("Próximos eventos", rows.join("")) + sec2("Tu investigación", myResearch(c));
}
function myResearch(c) {
  return window.SCRDiario ? window.SCRDiario.fichaBlock(c.r.sym) : '<div class="hint">Cargando el diario…</div>';
}

/* ---------- lectura analítica (reglas, sin IA) ---------- */
function reading(c) {
  const { r } = c, k = K(), f = k.E.sc?.factores?.[r.sym] || {}, txt = [], ev = [], todo = [], M = {};
  if (c.us && c.q.length >= 5) {
    const q = c.q, i = q.length - 1, L = q[i], j = yearAgo(q, i), g = j >= 0 ? chg(L[Q.v], q[j][Q.v]) : null;
    const gs = q.map((_, n) => { const a = yearAgo(q, n); return a >= 0 ? chg(q[n][Q.v], q[a][Q.v]) : null; }).slice(-8).filter((v) => v != null);
    if (g != null) {
      const rank = gs.length >= 4 ? (g >= Math.max(...gs) ? ", el mayor ritmo de los últimos " + gs.length + " trimestres con comparación" : g <= Math.min(...gs) ? ", el menor ritmo de los últimos " + gs.length + " trimestres con comparación" : "") : "";
      txt.push(`Los ingresos del ${qLabel(L)} ${g >= 0 ? "crecen" : "caen"} un ${nf(Math.abs(g), 1)} % interanual${rank}.`);
      ev.push(`Ingresos ${sgn(g, 1)} % interanual en el ${qLabel(L)}${rank ? rank.replace(", el", "; el") : ""}.|${L[Q.forma] || "10-Q"}`);
      M.g = g; M.gs = gs;
      M.gNet = j >= 0 && q[j][Q.bn] > 0 && L[Q.bn] != null ? chg(L[Q.bn], q[j][Q.bn]) : null;   /* 23: beneficio neto interanual, para no decir lo contrario de lo que pasa */
    }
    const mb = q.slice(-4).map((x) => mg(x[Q.bruto], x[Q.v])), mn = q.slice(-4).map((x) => mg(x[Q.bn], x[Q.v]));
    if (mb[3] != null && mb[0] != null) { const d = mb[3] - mb[0]; M.mbD = d; M.mb = mb[3];
      ev.push(`Margen bruto ${Math.abs(d) < 1 ? "estable" : d > 0 ? "al alza" : "a la baja"}: ${nf(mb[0], 1)} % → ${nf(mb[3], 1)} % en cuatro trimestres.|10-Q`); txt.push(`El margen bruto ${Math.abs(d) < 1 ? "se mantiene estable" : d > 0 ? "mejora" : "empeora"} (${nf(mb[0], 1)} % → ${nf(mb[3], 1)} % en cuatro trimestres).`); }
    if (mn[3] != null && mn[2] != null && mn[1] != null) {
      const e = 0.15, down2 = mn[3] < mn[2] - e && mn[2] < mn[1] - e, up2 = mn[3] > mn[2] + e && mn[2] > mn[1] + e;
      const flat = Math.abs(mn[3] - mn[2]) <= e;
      txt.push(flat ? `El margen neto se mantiene en torno al ${nf(mn[3], 1)} %.`
        : `El margen neto ${down2 ? "baja por segundo trimestre consecutivo" : up2 ? "sube por segundo trimestre consecutivo" : mn[3] < mn[2] ? "baja" : "sube"}, de ${nf(mn[2], 1)} % a ${nf(mn[3], 1)} %${down2 && M.gNet != null && g != null && M.gNet < g ? ": el beneficio crece menos que las ventas" : down2 && M.gNet != null && g != null ? `, aunque el beneficio interanual crece más que las ventas (${sgn(M.gNet, 0)} % frente a ${sgn(g, 0)} %)` : ""}.`);
      M.down2 = down2; M.up2 = up2; M.mn = [mn[2], mn[3]];
      if (down2) todo.push("Por qué cae el margen neto (impuestos, costes, mezcla de producto).");
    }
    if (j >= 0 && L[Q.bpa] != null && q[j][Q.bpa] != null) { M.gEps = chgAbs(L[Q.bpa], q[j][Q.bpa]); ev.push(`BPA diluido ${sgn(M.gEps, 1)} % interanual${L[Q.forma] === "10-K" ? " (aproximado)" : ""}.|${L[Q.forma] || "10-Q"}`); }
    const cq = cfoQ(q).slice(-4), bq = q.slice(-4).map((x) => x[Q.bn]);
    const okc = cq.filter((v) => v != null);
    /* fase 28: en bancos, aseguradoras y gestoras la caja operativa mueve depósitos y préstamos y no mide el beneficio (JPM, 27-dic:
       «cubre solo -1,28 veces»); como en la valoración (tesis.js, FIN), no se leen */
    if (okc.length >= 2 && !FIN_CAJA.test(r.industria || "")) {
      const pos = okc.filter((v) => v > 0).length;
      ev.push(`Caja operativa positiva en ${pos} de los ${okc.length} últimos trimestres con dato.|10-Q`);
      const sc = okc.reduce((a, b) => a + b, 0), sb = bq.filter((v, n) => cq[n] != null).reduce((a, b) => a + (b || 0), 0);
      if (sb > 0) M.cr = sc / sb;
      if (sb > 0 && sc < 0.8 * sb) todo.push("Conversión del beneficio en caja: el flujo operativo está por debajo del beneficio.");
    }
  } else {
    const an = c.d?.anual || {}, ys = Object.keys(an).sort(), y = ys[ys.length - 1], y0 = ys[ys.length - 2];
    if (y && y0 && an[y].ventas && an[y0].ventas) { const g = chg(an[y].ventas, an[y0].ventas); M.g = g; txt.push(`Las ventas de ${y} ${g >= 0 ? "crecen" : "caen"} un ${nf(Math.abs(g), 1)} % frente a ${y0}.`); ev.push(`Ventas ${sgn(g, 1)} % en ${y}.|Yahoo`); }
    if (r.margen_op != null) txt.push(`Margen operativo de los últimos 12 meses: ${nf(r.margen_op, 1)} %.`);
    todo.push("Resultados trimestrales o semestrales: la fuente gratuita solo da cuentas anuales.");
  }
  if (r.per_vs_sector != null) {
    txt.push(`Cotiza con un PER un ${nf(Math.abs(r.per_vs_sector), 0)} % ${r.per_vs_sector >= 0 ? "por encima" : "por debajo"} de la mediana de su sector.`);
    if (r.per_vs_sector > 20) todo.push("Si el crecimiento justifica la prima frente a su sector.");
  }
  const best = k.FACT.map(([key, t]) => [t, f[key]]).filter(([, v]) => v != null).sort((a, b) => b[1] - a[1]);
  if (best.length) ev.push(`${best[0][0]} en el percentil ${Math.round(best[0][1])} de su sector.|nota`);
  if (r.f_fs != null) ev.push(`F-score de Piotroski ${r.f_fs} / 9.|10-K`);
  if (r.deuda_neta_ebitda != null && r.deuda_neta_ebitda <= 0) ev.push("Caja neta: no tiene deuda financiera neta.|Yahoo");
  const v = window.SCRSmart?.ins?.()?.por_valor?.[r.sym];
  if (v && v.n_ventas && !v.n_compras) todo.push(`Ventas de directivos (${v.n_ventas}): si son planes 10b5-1 o ventas discrecionales.`);
  if (r.deuda_neta_ebitda != null && r.deuda_neta_ebitda > 3) todo.push(`Capacidad de pago de la deuda (deuda neta/EBITDA ${nf(r.deuda_neta_ebitda, 1)}×).`);
  const n = daysTo(r.resultados);
  if (n != null && n >= 0 && n <= 30) todo.push(`Resultados el ${fmtDate(r.resultados)}: guía de la directiva y cartera de pedidos.`);
  todo.push(c.us ? "Concentración de clientes y riesgos en el último 10-K." : "Concentración de clientes y riesgos en el informe anual.");
  todo.push("Valoración frente a comparables directos (apartado Comparables).");
  /* interpretación (juicio con reglas) y argumentos en contra, separados de lo observado */
  const interp = [], contra = [], pv = r.per_vs_sector, sg = r.crec_ventas;
  const sec = k.E.sec?.stats?.Todos?.sector?.[r.sector] || {};
  if (M.g != null && M.mbD != null && M.g > 5 && Math.abs(M.mbD) < 1) interp.push("El crecimiento lo sostiene el volumen, no el precio: el margen bruto no se mueve.");
  if (M.mbD != null && M.mbD >= 1) interp.push("Gana poder de precios o mejora la mezcla: el margen bruto sube.");
  if (M.mbD != null && M.mbD <= -1) contra.push(`El margen bruto cae ${nf(Math.abs(M.mbD), 1)} puntos en cuatro trimestres.`);
  if (M.down2) contra.push(`El margen neto baja dos trimestres seguidos (${nf(M.mn[0], 1)} % → ${nf(M.mn[1], 1)} %)${M.gNet != null && M.g != null && M.gNet < M.g ? ": el beneficio crece menos que las ventas" : ""}.`);
  if (M.up2) interp.push("El margen neto sube dos trimestres seguidos: apalancamiento operativo.");
  const QM = quality(c).M;
  if (QM.acr != null && QM.acr > 7) contra.push(`Devengos altos (${nf(QM.acr, 1)} % de los activos): buena parte del beneficio no se cobra en caja.`);
  if (QM.conv3 != null && QM.conv3 >= 1.1) interp.push(`Beneficio de calidad: en tres años la caja operativa es ${nf(QM.conv3, 2)} veces el beneficio.`);
  if (QM.dil != null && QM.dil > 3) contra.push(`Dilución: las acciones diluidas crecen un ${nf(QM.dil, 1)} % interanual.`);
  if (QM.dil != null && QM.dil < -2) interp.push(`Recompra neta: las acciones diluidas bajan un ${nf(-QM.dil, 1)} % interanual.`);
  if (QM.cov != null && QM.cov < 3) contra.push(`Cobertura de intereses baja (${nf(QM.cov, 1)}×): poco margen si cae el beneficio.`);
  if (QM.cv != null && QM.cv < 1) contra.push(`La caja no cubre los vencimientos de deuda de los próximos 12 meses (${nf(QM.cv, 1)}×): dependerá de refinanciar.`);
  if (QM.sbc != null && QM.sbc > 10) contra.push(`Pagos con acciones del ${nf(QM.sbc, 1)} % de las ventas: el flujo de caja libre los infla.`);
  if (QM.ndc != null && QM.ndc > 4) contra.push(`Deuda neta de ${nf(QM.ndc, 1)} años de caja operativa.`);
  if (M.cr != null) (M.cr >= 1 ? interp : contra).push(M.cr >= 1 ? `El beneficio se convierte en caja (${nf(M.cr, 2)} veces en los últimos 4 trimestres).` : (M.cr < 0 ? "La caja operativa es negativa en los últimos 4 trimestres con beneficio positivo." : `La caja operativa cubre solo ${nf(M.cr, 2)} veces el beneficio de los últimos 4 trimestres.`));
  if (pv != null) {
    if (pv > 20 && sg != null && sec.crec_ventas != null && sg > sec.crec_ventas + 5) interp.push(`La prima frente a su sector (PER +${nf(pv, 0)} %) se apoya en un crecimiento mayor que el de su sector.`);
    else if (pv > 20) contra.push(`PER un ${nf(pv, 0)} % por encima de la mediana de su sector sin crecer claramente más.`);
    else if (pv < -20) interp.push(`Cotiza con descuento frente a su sector (PER ${nf(pv, 0)} %): el mercado espera menos de ella.`);
  }
  if (v && v.n_ventas && !v.n_compras) contra.push(`${v.n_ventas} ventas de directivos en 90 días y ninguna compra.`);
  if (v && v.n_compras > v.n_ventas) interp.push(`Los directivos compran (${v.n_compras} compras frente a ${v.n_ventas} ventas en 90 días).`);
  if (r.veredicto === "Bajista") contra.push("Técnico bajista: la nota se limita a 60.");
  if (!interp.length) interp.push("Sin una lectura clara con los datos disponibles.");
  /* titular de una línea */
  const hp = [];
  const mbTxt = M.mbD != null && Math.abs(M.mbD) < 1 ? " con margen bruto estable" : M.mbD >= 1 ? " con margen bruto al alza" : M.mbD <= -1 ? " con margen bruto a la baja" : "";
  if (M.g != null) hp.push(`${Math.abs(M.g) < 0.5 ? "Ventas estables" : `Ventas ${M.g > 0 ? "+" : "−"}${nf(Math.abs(M.g), 0)} %`}${mbTxt}`);
  else if (mbTxt) hp.push("Margen bruto" + mbTxt.replace(" con margen bruto", ""));
  if (M.down2) hp.push(M.gNet != null && M.g != null && M.gNet < M.g ? "el beneficio crece menos que las ventas" : "el margen neto baja dos trimestres seguidos");
  else if (M.cr != null && M.cr < 0.8) hp.push("la caja no acompaña al beneficio");
  if (v && v.n_compras > v.n_ventas) hp.push("los directivos compran");
  if (pv != null && Math.abs(pv) >= 15) hp.push(`cotiza un ${nf(Math.abs(pv), 0)} % ${pv > 0 ? "por encima" : "por debajo"} de su sector`);
  if (r.veredicto === "Bajista" && hp.length < 3) hp.push("técnico bajista");
  const head = hp.length ? hp[0] + (hp.length > 1 ? "; " + hp.slice(1).join("; ") : "") + "." : "";
  return { txt: txt.join(" "), ev, todo: todo.slice(0, 5), interp, contra, head };
}
function readingBox(c) {
  const R = reading(c);
  const li = (x) => { const [t, src] = String(x).split("|"); return `<li>${esc(t)}${src ? `<span class="ref">${esc(src)}</span>` : ""}</li>`; };
  const contra = [...R.contra, ...R.todo.map((x) => x)].slice(0, 6);
  return `<section class="rd3" aria-label="Lectura analítica">
    <div><h3><i class="pos">●</i>Observado <span class="evid-t">hechos con su fuente</span></h3><ul>${R.ev.map(li).join("") || "<li>Sin datos suficientes.</li>"}</ul></div>
    <div><h3><i class="ac">●</i>Interpretación ${H.evid("h")} <span class="evid-t">juicio con reglas · sin IA</span></h3><ul>${R.interp.map(li).join("")}</ul></div>
    <div><h3><i class="neg">●</i>En contra · por comprobar</h3><ul>${contra.map(li).join("")}</ul></div></section>`;
}

/* ---------- apartados ---------- */
function secFund(c) {
  const { r, d } = c, k = K(); let h = qualityBlock(c) + yqBlock(c);
  if (c.us) {
    const fy = c.fy, cur = c.cur;
    const rowsF = [["Ventas", (x) => x[FY.v]], ["Beneficio bruto", (x) => x[FY.bruto]], ["Resultado operativo", (x) => x[FY.ebit]], ["Beneficio neto", (x) => x[FY.bn]],
      ["Flujo de caja operativo", (x) => x[FY.cfo]], ["Inversión (capex)", (x) => x[FY.capex]], ["Flujo de caja libre", (x) => (x[FY.cfo] != null && x[FY.capex] != null ? x[FY.cfo] - x[FY.capex] : null)],
      ["Activos", (x) => x[FY.act]], ["Patrimonio neto", (x) => x[FY.pat]], ["Deuda financiera", (x) => x[FY.deuda]]];
    h += box("Cuentas anuales · SEC 10-K", `<div class="tbl-wrap"><table class="ft"><thead><tr><th></th>${fy.map((x) => `<th>${x[0].slice(0, 4)}<div class="hint">${fmtDate(x[0])}</div></th>`).join("")}</tr></thead><tbody>
      ${rowsF.map(([t, f]) => `<tr><td>${t}</td>${fy.map((x) => `<td class="num">${fmtM(f(x), cur)}</td>`).join("")}</tr>`).join("")}
      <tr><td>Acciones (portada)</td>${fy.map((x) => `<td class="num">${x[FY.acc] == null ? "—" : nf(x[FY.acc] / 1e6, 1) + " M"}</td>`).join("")}</tr>
      <tr class="hint"><td>Presentado</td>${fy.map((x) => `<td class="num">${fmtDate(x[FY.pres])}</td>`).join("")}</tr></tbody></table></div>`,
      `<a href="https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=${c.sec.cik}&type=10-K" target="_blank" rel="noopener">Ver en EDGAR</a>`);
    const q = c.q, cq = cfoQ(q);
    h += box("Trimestres · SEC 10-Q (4.º trimestre deducido del 10-K)", `<div class="tbl-wrap"><table class="ft"><thead><tr><th>Trimestre</th><th>Cierre</th><th>Presentado</th><th>Ventas</th><th>Interanual</th><th>M. bruto</th><th>M. operativo</th><th>Beneficio neto</th><th>BPA diluido</th><th>Caja operativa</th></tr></thead><tbody>
      ${q.map((x, i) => { const j = yearAgo(q, i); return `<tr><td>${qLabel(x)}${x[Q.forma] === "10-K" ? ' <span class="hint">10-K</span>' : ""}</td><td class="num">${fmtDate(x[0])}</td><td class="num">${fmtDate(x[Q.pres])}</td>
        <td class="num">${fmtM(x[Q.v], cur)}</td><td class="num">${j >= 0 ? pill(chg(x[Q.v], q[j][Q.v])) : "—"}</td><td class="num">${mg(x[Q.bruto], x[Q.v]) == null ? "—" : nf(mg(x[Q.bruto], x[Q.v]), 1) + " %"}</td>
        <td class="num">${mg(x[Q.ebit], x[Q.v]) == null ? "—" : nf(mg(x[Q.ebit], x[Q.v]), 1) + " %"}</td><td class="num">${fmtM(x[Q.bn], cur)}</td><td class="num">${x[Q.bpa] == null ? "—" : nf(x[Q.bpa], 2)}</td><td class="num">${fmtM(cq[i], cur)}</td></tr>`; }).reverse().join("")}
      </tbody></table></div><div class="method">Cifras del documento original presentado (sin reexpresiones posteriores). BPA del 4.º trimestre: ejercicio menos los tres trimestres (aproximado). Caja operativa: diferencia del acumulado del ejercicio.</div>`);
  }
  const years = Object.keys(d?.anual || {});
  const fl = [["ventas", "Ventas"], ["ebitda", "EBITDA"], ["beneficio_neto", "Beneficio neto"], ["bpa", "BPA"], ["fcf", "Flujo de caja libre"], ["deuda_total", "Deuda total"], ["patrimonio", "Patrimonio neto"]];
  h += years.length ? box(`Cuentas anuales · Yahoo Finance${c.us ? " (segunda fuente)" : ""}`, `<div class="tbl-wrap"><table class="ft"><thead><tr><th></th>${years.map((y) => `<th>${y}</th>`).join("")}</tr></thead><tbody>
      ${fl.map(([key, t]) => `<tr><td>${t}</td>${years.map((y) => `<td class="num">${key === "bpa" ? nf(d.anual[y][key], 2) : fmtM(d.anual[y][key], c.cur)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`, `a ${fmtDate(r.fecha_fund)}`)
    : `<div class="err-box">Sin cuentas anuales de Yahoo para este valor.</div>`;
  h += box("Ratios (últimos 12 meses) · Yahoo Finance", `<div class="kv-grid">${[["roe", "ROE", k.pct], ["roa", "ROA", k.pct], ["margen_bruto", "Margen bruto", k.pct], ["margen_op", "Margen operativo", k.pct], ["margen_neto", "Margen neto", k.pct],
    ["crec_ventas", "Crec. ventas", k.spct], ["crec_bpa", "Crec. BPA", k.spct], ["deuda_neta_ebitda", "Deuda neta/EBITDA", (v) => (v == null ? "—" : nf(v, 1) + "×")],
    ["deuda_patrimonio", "Deuda/patrimonio", (v) => nf(v, 2)], ["payout", "Pay-out", k.pct], ["beta", "Beta", (v) => nf(v, 2)], ["empleados", "Empleados", (v) => (v == null ? "—" : nf(v, 0))]]
    .map(([key, t, f]) => `<div class="kvc"><span${k.tip(key)}>${t}</span><b class="num">${f(r[key])}</b></div>`).join("")}</div>`, `a ${fmtDate(r.fecha_fund)}`);
  return h;
}
function secValoracion(c) {
  const { r } = c, k = K(), st = k.E.sec.stats.Todos, sS = st.sector[r.sector] || {}, sI = st.industria[r.industria] || {};
  const vs = (key, lab, v, ms, mi, f) => `<tr><td${k.tip(key)}>${lab}</td><td class="num">${nf(v, 1)}</td><td class="num">${nf(ms, 1)}</td><td class="num">${nf(mi, 1)}</td><td class="num chg ${k.cls(f == null ? null : -f)}">${k.spct(f, 0)}</td></tr>`;
  const up = r.precio_objetivo && r.precio ? (r.precio_objetivo / r.precio - 1) * 100 : null;
  return `<div class="fg2">${box("Múltiplos frente a su sector e industria", `<table class="ft"><thead><tr><th></th><th>Empresa</th><th>Sector</th><th>Industria</th><th>Dif. sector</th></tr></thead><tbody>
      ${vs("per", "PER", r.per, sS.per, sI.per, r.per_vs_sector)}${vs("per_fwd", "PER previsto", r.per_fwd, sS.per_fwd, sI.per_fwd, null)}${vs("ev_ebitda", "EV/EBITDA", r.ev_ebitda, sS.ev_ebitda, sI.ev_ebitda, r.ev_ebitda_vs_sector)}${vs("pb", "P/VC", r.pb, sS.pb, sI.pb, r.pb_vs_sector)}${vs("ps", "P/V", r.ps, sS.ps, sI.ps, null)}
      </tbody></table><div class="method">Medianas de su sector (${sS.n || "—"} valores) y de su industria (${sI.n || "—"}). Verde = cotiza con descuento. Yahoo Finance a ${fmtDate(r.fecha_fund)}.</div>`)}
    ${box("Mercado y analistas", `<div class="kv-grid">${[["mcap", "Capitalización", k.big(r.mcap, r.moneda)], ["div", "Dividendo", k.pct(r.div)], ["per_fwd", "PER previsto", nf(r.per_fwd, 1)],
      ["precio_objetivo", "Precio objetivo medio", r.precio_objetivo ? `${nf(r.precio_objetivo, 2)} <span class="hint">${k.spct(up)}</span>` : "—"], ["n_analistas", "Analistas", r.n_analistas ?? "—"], ["r1a", "Rent. 1 año", k.spct(r.r1a)]]
      .map(([key, t, v]) => `<div class="kvc"><span${k.tip(key)}>${t}</span><b class="num">${v}</b></div>`).join("")}</div><div class="method">El precio objetivo es la media de los analistas que recoge Yahoo: referencia, no estimación propia.</div>`)}</div>
    ${window.SCRMult && !c.us ? `<div id="fesef"></div>` : ""}
    ${window.SCRMult ? `<div id="fmult"><div class="skel" style="height:220px"></div></div>` : ""}
    ${window.SCRTesis ? `<div id="ftesis"></div>` : ""}`;
}
function secFactores(c) { const k = K(); return `<div class="fg2"><div>${k.scoreBox(c.r)}</div><div>${k.percentilesBox(c.r)}${k.academicBox(c.r)}</div></div>`; }
function secResultados(c) {
  let h = "";
  if (c.us) {
    const q = c.q.slice(-8);
    h += box("Últimos trimestres · SEC", `<div class="tbl-wrap"><table class="ft"><thead><tr><th>Trimestre</th><th>Presentado</th><th>Ventas</th><th>Interanual</th><th>Beneficio neto</th><th>BPA diluido</th><th>BPA interanual</th></tr></thead><tbody>
      ${q.map((x, i) => { const all = c.q, n = all.length - q.length + i, j = yearAgo(all, n); return `<tr><td>${qLabel(x)}</td><td class="num">${fmtDate(x[Q.pres])}</td><td class="num">${fmtM(x[Q.v], c.cur)}</td><td class="num">${j >= 0 ? pill(chg(x[Q.v], all[j][Q.v])) : "—"}</td>
        <td class="num">${fmtM(x[Q.bn], c.cur)}</td><td class="num">${x[Q.bpa] == null ? "—" : nf(x[Q.bpa], 2)}</td><td class="num">${j >= 0 ? pill(chgAbs(x[Q.bpa], all[j][Q.bpa])) : "—"}</td></tr>`; }).reverse().join("")}</tbody></table></div>`,
      `<a href="https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=${c.sec.cik}&type=10-Q" target="_blank" rel="noopener">Documentos en EDGAR</a>`);
  }
  return h + `<div id="fnews"><div class="skel" style="height:220px"></div></div>`;
}
function peers(r) {
  const U = K().E.uni.filas, same = (x) => x.sym !== r.sym && x.mcap_usd;
  let p = U.filter((x) => same(x) && x.industria && x.industria === r.industria);
  if (p.length < 4) p = p.concat(U.filter((x) => same(x) && x.sector === r.sector && x.industria !== r.industria));
  const m = Math.log(r.mcap_usd || r.mcap || 1);
  return p.sort((a, b) => Math.abs(Math.log(a.mcap_usd) - m) - Math.abs(Math.log(b.mcap_usd) - m)).slice(0, 8);
}
function secComparables(c) {
  const { r } = c, k = K(), P = peers(r), all = [r, ...P];
  const cols = [["score", "Nota", (v) => k.scoreBadge(v)], ["mcap_usd", "Cap. ($)", (v) => k.big(v)], ["per", "PER", (v) => nf(v, 1)], ["ev_ebitda", "EV/EBITDA", (v) => nf(v, 1)],
    ["margen_op", "M. operativo", k.pct], ["crec_ventas", "Crec. ventas", k.spct], ["roe", "ROE", k.pct], ["r1a", "Rent. 1 año", k.spct], ["veredicto", "Técnico", (v) => esc(v || "—")]];
  const med = (key) => { const v = P.map((x) => x[key]).filter((z) => typeof z === "number").sort((a, b) => a - b); return v.length ? v[Math.floor(v.length / 2)] : null; };
  const others = k.E.cmp.filter((s) => s !== r.sym);
  return box(`Comparables · ${esc(P.some((x) => x.industria === r.industria) ? r.industria : k.sn(r.sector))}`, P.length ? `<div class="tbl-wrap"><table class="ft"><thead><tr><th>Empresa</th>${cols.map(([key, t]) => `<th${k.tip(key)}>${t}</th>`).join("")}</tr></thead><tbody>
      ${all.map((x) => `<tr ${x.sym === r.sym ? 'class="me"' : `data-sym="${esc(x.sym)}"`}><td><b>${esc(x.sym)}</b> <span class="nm">${esc((x.nombre || "").slice(0, 26))}</span></td>${cols.map(([key, , f]) => `<td class="num">${f(x[key])}</td>`).join("")}</tr>`).join("")}
      <tr class="hint"><td>Mediana de los comparables</td>${cols.map(([key, , f]) => `<td class="num">${key === "veredicto" || key === "score" ? "" : typeof med(key) === "number" ? f(med(key)) : "—"}</td>`).join("")}</tr></tbody></table></div>
      <div class="bar" style="margin-top:10px"><button class="chip" data-gocmp="${esc([r.sym, ...P.slice(0, 3).map((x) => x.sym)].join(","))}">Comparar con los 3 más parecidos →</button>${others.length ? `<button class="chip" data-gocmp="${esc([r.sym, ...others].slice(0, 4).join(","))}">Comparar con tu selección (${others.length}) →</button>` : ""}</div>
      <div class="method">Misma industria (si hay menos de 4, se completa con su sector), ordenadas por tamaño más parecido. Pulsa una fila para abrir su ficha.</div>`
    : '<div class="nodata">Sin comparables en el universo del screener.</div>', `${P.length} valores`);
}
/* ---------- fase 3 · Riesgo y escenarios: stress test (stress.js) y estrés del balance con beneficio −30 % ---------- */
function balanceStress(c) {
  const { r } = c, fin = FIN_SECT.has(r.sector), mmv = (v) => (v == null ? "—" : `${nf(v / 1e6, 0)} M ${esc(c.cur || "")}`);
  if (fin) return { html: '<div class="hint">No aplica en bancos y aseguradoras: su deuda es su materia prima y el estrés se mide con capital y morosidad, que no están en las fuentes públicas usadas.</div>', ver: null };
  let cash, v1 = null, v2 = null, it = null, ebit = null, fcf = null, debt = null, src, when;
  if (c.us && c.fy.length) {
    const L = c.fy[c.fy.length - 1], g = (k) => (L[FY[k]] != null ? L[FY[k]] : null);
    cash = g("caja"); v1 = g("v1"); v2 = g("v2"); it = g("int"); ebit = g("ebit"); debt = g("deuda");
    fcf = g("cfo") != null && g("capex") != null ? g("cfo") - g("capex") : null;
    src = `SEC, 10-K del ejercicio ${L[0].slice(0, 4)}`; when = L[1];
  } else {
    cash = r.caja ?? null; debt = r.deuda ?? null; fcf = r.fcf_ttm ?? null;
    const yrs = Object.keys(c.d?.anual || {}).sort(), A = yrs.length ? c.d.anual[yrs[yrs.length - 1]] : null;
    ebit = A?.ebitda ?? null;
    src = `Yahoo Finance, cuentas anuales a ${fmtDate(r.fecha_fund)} (EBITDA en lugar de EBIT; sin vencimientos ni intereses)`; when = r.fecha_fund;
  }
  if (cash == null && debt == null && ebit == null) return { html: '<div class="hint">Sin datos de balance suficientes.</div>', ver: null };
  const ebitS = ebit != null ? ebit * 0.7 : null;
  const fcfS = fcf != null && ebit != null ? fcf - 0.3 * Math.max(0, ebit) * 0.75 : fcf;
  const cov = ebit != null && it > 0 ? ebit / it : null, covS = ebitS != null && it > 0 ? ebitS / it : null;
  const need = v1 != null && fcfS != null ? v1 - fcfS : null;
  const months = need != null ? (need <= 0 ? Infinity : cash != null ? cash / (need / 12) : null) : null;
  const nd = debt != null ? debt - (cash || 0) : null, yrsND = nd != null && fcfS > 0 ? nd / fcfS : null;
  let ver;
  if (c.us && v1 != null) ver = (covS != null && covS < 1.5) || (months != null && months < 12) ? "Rompe" : (covS != null && covS < 3) || (months != null && months < 24) ? "Tensión" : "Aguanta";
  else ver = nd == null ? null : nd <= 0 ? "Aguanta" : fcfS == null ? null : fcfS <= 0 ? "Rompe" : yrsND > 6 ? "Tensión" : "Aguanta";
  const row = (t, v, cls = "") => `<tr><td>${t}</td><td class="num ${cls}">${v}</td></tr>`;
  const html = `<table class="rsk-kv st-bal">${row("Caja e inversiones a corto", mmv(cash))}${debt != null ? row("Deuda financiera", mmv(debt)) : ""}
    ${v1 != null ? row("Vencimientos de deuda a 12 meses", mmv(v1)) : ""}${v2 != null ? row("Vencimientos el 2.º año", mmv(v2)) : ""}
    ${row(c.us ? "Flujo de caja libre → con beneficio −30 %" : "Flujo de caja libre 12 m → con beneficio −30 %", `${mmv(fcf)} → ${mmv(fcfS)}`, fcfS != null && fcfS < 0 ? "neg" : "")}
    ${cov != null ? row("Cobertura de intereses (EBIT / intereses)", `${nf(cov, 1)}× → ${nf(covS, 1)}×`, covS < 3 ? "warn" : "pos") : ""}
    ${months != null ? row("Meses de autonomía sin financiación", months === Infinity ? "no la necesita" : months > 36 ? "> 36" : nf(months, 0), months < 12 ? "neg" : months < 24 ? "warn" : "pos") : yrsND != null ? row("Años para pagar la deuda neta con el FCF estresado", nf(yrsND, 1), yrsND > 6 ? "warn" : "pos") : ""}</table>
    <div class="st-verd">${window.SCRStress ? `<span class="ui-pill ${{ Rompe: "ko", "Tensión": "te", Aguanta: "ok" }[ver] || "nu"}">${ver || "s. d."}</span>` : ""}
    <span>${ver === "Aguanta" ? (months === Infinity || (nd != null && nd <= 0) ? "genera o tiene caja de sobra para su deuda aun con el beneficio −30 %" : "la caja y el flujo cubren la deuda con margen aun con el beneficio −30 %") : ver === "Tensión" ? "aguanta, pero con poco margen si el beneficio cae un 30 %" : ver === "Rompe" ? "con el beneficio −30 % dependería de refinanciar en menos de un año o no cubriría sus intereses" : "faltan datos para un veredicto"}</span></div>
    <div class="fsrc">${esc(src)}${when ? ` · ${fmtDate(when)}` : ""} · beneficio −30 % = el resultado operativo cae un 30 % y el flujo de caja libre cae esa cantidad tras impuestos (25 %)</div>`;
  return { html, ver };
}
function secRiesgo(c) {
  const B = balanceStress(c);
  const bal = `<section class="rsk-p"><h3>Estrés del balance <span>beneficio −30 %</span></h3>${B.html}
    ${H.S.mode === "x" ? `<div class="rsk-exp"><b>Reglas.</b> Con datos de la SEC: «Rompe» si con el beneficio −30 % la cobertura de intereses baja de 1,5× o la caja dura menos de 12 meses frente a los vencimientos que el flujo no cubre; «Tensión» por debajo de 3× o de 24 meses. Sin vencimientos (Yahoo): «Rompe» si el flujo estresado es negativo con deuda neta; «Tensión» si tardaría más de 6 años en pagar la deuda neta.</div>` : ""}</section>`;
  const pb = window.SCRProb ? window.SCRProb.fichaPanel(c.r) : "";
  return pb + (window.SCRStress ? window.SCRStress.fichaHTML(c.r, bal) : `<div class="err-box">Módulo de stress tests no disponible.</div>`);
}
function secInvest(c) {
  const { r, d } = c, links = [];
  if (c.sec?.cik) links.push(`<a href="https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=${c.sec.cik}&type=10-K" target="_blank" rel="noopener">Informes en la SEC (EDGAR)</a>`);
  links.push(`<a href="https://finance.yahoo.com/quote/${encodeURIComponent(r.sym)}" target="_blank" rel="noopener">Yahoo Finance</a>`);
  if (d?.web) links.push(`<a href="${esc(d.web)}" target="_blank" rel="noopener">Web de la empresa</a>`);
  return `${readingBox(c)}<div class="fg2">${box("Tu investigación", myResearch(c))}
    ${box("Qué hace la empresa", `${d?.desc ? `<p class="fdesc">${esc(d.desc)}</p><div class="method">Descripción de Yahoo Finance (en inglés en la fuente original si no hay traducción).</div>` : '<div class="hint">La descripción llega con la próxima actualización semanal de sus fundamentales.</div>'}
      <div class="bar" style="margin-top:8px">${links.join(" · ")}</div>`)}</div>`;
}


/* ---------- R2 · Informe del valor (portada de la ficha) ----------
   Junta en una página lo que antes estaba repartido: veredicto por reglas, tres horizontes con su fiabilidad, tesis a favor y en
   contra con su fuente, riesgo aplicado al valor, catalizadores y qué invalidaría la tesis. Nada nuevo se inventa: cada cifra
   sale de los módulos ya publicados (riesgo, probabilidad, estrés, geopolítica, nota, técnico, cuentas). */
const PILLV = { Favorable: "ok", Vigilar: "te", Desfavorable: "ko" };
function informeVeredicto(c, X) {
  const { r } = c, pts = [], why = [];
  const add = (v, t) => { pts.push(v); why.push(`${v > 0 ? "+" : v < 0 ? "−" : "±"}${nf(Math.abs(v), Number.isInteger(v) ? 0 : 1)} ${t}`); };   /* 23: coma decimal */
  if (r.score != null) { if (r.score >= 70) add(1, `nota ${r.score}`); else if (r.score <= 40) add(-1, `nota ${r.score}`); }
  if (r.veredicto === "Alcista") add(1, "técnico alcista"); else if (r.veredicto === "Bajista") add(-1, "técnico bajista");
  if (X.bal === "Rompe") add(-1, "balance rompe con beneficio −30 %"); else if (X.bal === "Tensión") add(-0.5, "balance en tensión");
  if (r.per_vs_sector != null) { if (r.per_vs_sector > 30) add(-0.5, "PER muy por encima de su sector"); else if (r.per_vs_sector < -20) add(0.5, "PER por debajo de su sector"); }
  if (X.corto?.validado && X.corto.p >= X.corto.alerta) add(-1, "su bolsa en alerta a 3 meses");
  if (X.nRompe >= 3) add(-0.5, `rompe en ${X.nRompe} escenarios`);
  const t = pts.reduce((a, b) => a + b, 0);
  const label = t >= 1.5 ? "Favorable" : t <= -1 ? "Desfavorable" : "Vigilar";
  return { label, score: t, why };
}
function informeFrase(c, X) {
  const { r } = c, k = K(), parts = [];
  if (r.score != null) parts.push(`${r.score >= 70 ? "Nota alta" : r.score >= 50 ? "Nota media" : "Nota baja"} (${r.score}/100 frente a su sector)`);
  if (r.per_vs_sector != null) parts.push(`PER con beneficio pasado ${Math.abs(r.per_vs_sector) < 10 ? "en línea con" : r.per_vs_sector > 0 ? `un ${nf(r.per_vs_sector, 0)} % por encima de` : `un ${nf(-r.per_vs_sector, 0)} % por debajo de`} su sector${r.per_fwd > 0 ? ` (${nf(r.per_fwd, 1)} veces el beneficio previsto)` : ""}`);
  if (r.veredicto) parts.push(`técnico ${r.veredicto.toLowerCase()}`);
  if (X.bal) parts.push(`balance que ${X.bal === "Aguanta" ? "aguanta" : X.bal === "Tensión" ? "queda en tensión" : "se rompe"} con el beneficio −30 %`);
  return parts.length ? parts.join("; ") + "." : "Sin datos suficientes para una lectura.";
}
function hzCard(title, pill, big, sub, body, foot) {
  return `<div class="inf-hz"><div class="inf-hz-h">${title}<span>${pill}</span></div><div class="inf-hz-big num">${big}</div><div class="inf-hz-s">${sub}</div>${body || ""}${foot ? H.ui.exp(foot, "Por qué esta cifra y su fiabilidad") : ""}</div>`;
}
/* bases del Informe (su bolsa a 3 meses, stress tests, balance y etiqueta): las usan el Informe y la comprobación de la fase 22 */
function baseInforme(c) {
  const { r } = c, RS = window.SCRStress, RP = window.SCRProb, RR = window.SCRRisk;
  const V = RS?.data?.()?.valores?.[r.sym], mk = V?.m || RP?.of?.(r.sym)?.mk;
  const T0 = mk && RR?.data?.()?.mercados?.[mk];
  const h3 = T0?.h3 ? { ...T0.h3.actual, nombre: T0.nombre, alerta: T0.h3.umbrales?.alerta ?? 30, examen: T0.h3.precision?.examen } : null;   /* sin plazo de 3 meses: «sin datos» (no se mezcla con el de 12) */
  const rows = RS?.symRows?.(r.sym) || null;
  const nRompe = rows ? rows.filter((x) => x.ver === "Rompe").length : 0;
  const B = balanceStress(c);
  const X = { corto: h3, bal: B.ver, nRompe };
  return { V, h3, rows, nRompe, B, X, VD: informeVeredicto(c, X) };
}
function secInforme(c, modo = "evidencia") {
  const { r } = c, k = K(), RS = window.SCRStress, RP = window.SCRProb, RR = window.SCRRisk, RG = window.SCRGeo;
  RS?.ensure?.(); RP?.ensure?.(); RR?.ensure?.(); RG?.ensure?.();
  const { V, h3, rows, B, X, VD } = baseInforme(c);
  /* horizontes */
  const corto = h3 ? hzCard("Corto · 3 meses", H.ui.pill(h3.validado ? h3.regimen : null, h3.validado).replace("Sin ventaja", "Sin ventaja demostrada"),
      `${nf(h3.p, 0)} %`, `probabilidad de que ${esc(h3.nombre)} caiga más de un 10 % (media histórica ${nf(h3.base, 0)} %)`,
      `<div class="inf-l">Técnico: <b class="${r.veredicto === "Alcista" ? "pos" : r.veredicto === "Bajista" ? "neg" : ""}">${esc((r.veredicto || "—").toLowerCase())}</b>${r.rsi != null ? ` · RSI ${nf(r.rsi, 0)}` : ""}${r.sobre_mm200 != null ? ` · ${r.sobre_mm200 === true ? "sobre" : "bajo"} su media de 200 sesiones${r.sma200 ? ` (${nf(r.sma200, 2)})` : ""}` : ""}</div>`,
      h3.validado ? `El termómetro a 3 meses de ${esc(h3.nombre)} superó el examen con datos desde 2016 que no vio al diseñarse${h3.examen ? ` (mejora ${sgn(h3.examen.skill, 1)} %, calibración ${nf(h3.examen.ece, 1)} pp)` : ""}. Es una cifra de su bolsa, no de la acción.` : `En ${esc(h3.nombre)} el termómetro no mejora a su media histórica en el examen: la referencia útil es la media (${nf(h3.base, 0)} %). El técnico es un filtro sin ventaja demostrada.`)
    : hzCard("Corto · 3 meses", `<span class="ui-pill nu">Sin datos</span>`, "—", "su bolsa no tiene termómetro de riesgo", "", null);
  const P = RP?.of?.(r.sym);
  let medio;
  if (P) {
    const F = RP.data().factores || [], fac = F.map((f, j) => [f.nombre, P.c[j]]).sort((a, b) => Math.abs(b[1]) - Math.abs(a[1])).slice(0, 4), mx = Math.max(2, ...fac.map((x) => Math.abs(x[1])));
    const bars = fac.map(([n, v]) => `<div class="inf-f"><span>${esc(n.replace(" frente al índice", ""))}</span><span class="pb-fb"><i class="${v < 0 ? "n" : "p"}" style="${v < 0 ? "right:50%" : "left:50%"};width:${((Math.abs(v) / mx) * 50).toFixed(1)}%"></i></span><b class="num ${v < 0 ? "neg" : v > 0 ? "pos" : ""}">${sgn(v, 1)}</b></div>`).join("");
    medio = hzCard("Medio · 12 meses", P.ok ? `<span class="ui-pill ok">Validado</span>` : `<span class="ui-pill nu">Sin ventaja demostrada</span>`,
      `${nf(P.ok ? P.p : P.M.base_hoy, 0)} %`, P.ok ? `probabilidad de batir a ${esc(P.M.nombre)} con dividendos (intervalo ${nf(P.lo, 0)}–${nf(P.hi, 0)} %)` : `tasa base: valores de ${esc(P.M.nombre)} que baten a su índice con dividendos en 12 meses · el modelo da ${nf(P.p, 0)} % (orientativo)`,
      `<div class="inf-fs">${bars}</div>`,
      `Examen ${esc(P.M.examen.desde?.slice(0, 4) || "")}–${esc(P.M.examen.hasta?.slice(0, 4) || "")}: el modelo mejora un ${sgn(P.M.examen.skill, 1)} % a la tasa base (mínimo exigido +3 %), calibración ${nf(P.M.examen.ece, 1)} pp. Las barras muestran qué factores alejan su cifra de la media de su mercado (puntos).`);
  } else medio = hzCard("Medio · 12 meses", `<span class="ui-pill nu">Sin datos</span>`, "—", "sin historia suficiente (hacen falta 3 años de precios)", "", null);
  const E = window.SCRTesis?.escenarios?.(r, c.d || {});
  let largo;
  if (E && !E.na) {
    const b = E.S[1], cur = esc(E.moneda === "GBp" ? "p" : E.moneda || "");
    const tbl = `<table class="ft inf-t inf-sc"><thead><tr><th></th><th class="num">Ventas</th><th class="num">Margen</th><th class="num">Valor</th><th class="num">vs precio</th></tr></thead><tbody>
      ${E.S.map((x) => `<tr class="${x.t === "Base" ? "b" : ""}"><td>${x.t}</td><td class="num">${sgn(x.g, 1)} %</td><td class="num">${nf(x.m, 1)} %</td><td class="num">${x.px > 0 ? nf(x.px, 2) : "neg."}</td><td class="num ${x.up == null ? "" : x.up >= 0 ? "pos" : "neg"}">${x.up == null ? "—" : sgn(x.up, 0) + " %"}</td></tr>`).join("")}</tbody></table>`;
    const capInt = /utilities|real estate|telecom/i.test((r.sector || "") + " " + (r.industria || ""));
    const aviso = b.px <= 0 ? `<div class="inf-l hint">La deuda neta supera el valor de su flujo libre con estos supuestos: pasa en empresas en plena inversión (eléctricas, telecos, infraestructuras), donde el flujo libre de hoy infravalora el negocio. Aquí el método mide mal.</div>`
      : capInt ? `<div class="inf-l hint">Sector intensivo en inversión: el flujo libre puede infravalorar el negocio; míralo junto a la valoración frente a su historia.</div>` : "";
    const gi = aviso + (E.gi?.g != null ? `<div class="inf-l">El precio descuenta ventas a <b class="num">${sgn(E.gi.g, 1)} %</b> anual 5 años · su historia ${sgn(E.cg, 1)} % (${esc(E.desde)}-${esc(E.hasta)})</div>` : `<div class="inf-l">${esc(window.SCRTesis.lecturaLargo(E))}</div>`);
    largo = hzCard("Largo · 3-5 años", `<span class="ui-pill te">Escenarios, no probabilidad</span>`, b.up == null ? "neg." : `${sgn(b.up, 0)} %`,
      `valor del escenario base (${b.px > 0 ? nf(b.px, 2) + " " + cur : "negativo"}) frente al precio (${nf(r.precio, 2)} ${cur})`, gi + tbl,
      `<b>Reglas fijadas antes de mirar resultados (fase 24).</b> ${reglasValor(E, cur)} Descuento ${nf(E.k, 1)} % = ${esc(E.rf.src)} ${nf(E.rf.v, 2)} % + beta ${nf(E.beta, 2)} × 5 % (beta acotada entre 0,8 y 2). ${E.fxs ? `Cuentas en otra divisa: ${esc(E.fxs)}. ` : ""}Deuda neta ${E.nd == null ? "sin dato (se toma 0)" : window.SCRFmt?.big ? window.SCRFmt.big(E.nd, r.moneda) : nf(E.nd / 1e6, 0) + " M"}. Cuentas: ${esc(E.src)}. Con el bono a 10 años alto y una prima de mercado del 5 %, muchos valores salen por debajo del precio: el mercado aplica hoy una prima menor. Compara la exigencia entre valores parecidos más que el signo. Son escenarios para ver qué tiene que pasar, no una probabilidad ni un precio objetivo: no hay examen que los valide.`);
  } else largo = hzCard("Largo · 3-5 años", `<span class="ui-pill nu">${E?.neg ? "Sin flujo positivo" : "No aplica"}</span>`, "—", esc(E?.na || "Módulo de valoración no disponible."), "", null);
  /* tesis */
  const R = reading(c);
  const li = (x) => { const [t, src] = String(x).split("|"); return `<li>${esc(t)}${src ? ` <span class="tag">${esc(src)}</span>` : ""}</li>`; };
  const ins = window.SCRSmart?.ins?.()?.por_valor?.[r.sym];
  const favor = [...R.ev, ...R.interp], contra = [...R.contra];
  if (ins?.n_compras && !ins.n_ventas) favor.push(`Directivos: ${ins.n_compras} compra(s) reciente(s) y ninguna venta.|Form 4`);
  if (ins?.n_ventas && !ins.n_compras) contra.push(`Directivos: ${ins.n_ventas} venta(s) reciente(s) y ninguna compra.|Form 4`);
  if (rows) { const w = rows.filter((x) => x.v != null).sort((a, b) => a.v - b.v)[0]; if (w && w.ver !== "Aguanta") contra.push(`Peor escenario: ${w.e.etiqueta || w.e.nombre}${w.q === 0.5 ? " (estimado: no cotizaba)" : ""} ${sgn(w.v, 0)} % frente a ${sgn(w.ref, 0)} % de su bolsa.|stress test`); }
  /* riesgo aplicado */
  const pick = rows ? ["c2008", "c2020", "c2022"].map((id) => rows.find((x) => x.e.id === id)).filter(Boolean) : [];
  const wc = rows ? rows.filter((x) => x.e.tipo === "choque" && x.v != null).sort((a, b) => a.v - b.v)[0] : null;
  if (wc) pick.push(wc);
  const VCL = { Rompe: "ko", "Tensión": "te", Aguanta: "ok" };
  const g = RG?.data?.()?.sens_valores?.[r.sym];
  const riesgo = `<div class="inf-rk"><div class="tbl-wrap">${pick.length ? `<table class="ft inf-t"><thead><tr><th>Escenario</th><th class="num">${esc(r.sym)}</th><th class="num">Su bolsa</th><th>Veredicto</th></tr></thead><tbody>
      ${pick.map((x) => `<tr><td>${esc(x.e.etiqueta || x.e.nombre)}${x.q === 0.5 ? ` <span class="hint" data-tip="No cotizaba en esa crisis: se estima con su beta frente a su bolsa (${x.b != null ? nf(x.b, 2) : "—"}) aplicada a la caída de su bolsa">· estimado</span>` : ""}</td><td class="num ${x.v < 0 ? "neg" : "pos"}">${sgn(x.v, 0)} %</td><td class="num hint">${x.ref == null ? "—" : sgn(x.ref, 0) + " %"}</td><td>${x.ver ? `<span class="ui-pill ${VCL[x.ver]}">${x.ver}</span>` : "—"}</td></tr>`).join("")}</tbody></table>` : '<div class="hint">Sin stress test (historia de precios insuficiente).</div>'}</div>
    <div><table class="ft inf-t"><tbody>
      <tr><td>Su bolsa ahora (3 meses)</td><td class="num">${h3 ? H.ui.pill(h3.regimen, h3.validado) : "—"}</td></tr>
      <tr><td>Balance con beneficio −30 %</td><td class="num">${B.ver ? `<span class="ui-pill ${VCL[B.ver]}">${B.ver}</span>` : "s. d."}</td></tr>
      <tr><td>Geopolítica: sobresalto de +2σ</td><td class="num ${g && Math.abs(g[1]) >= 2 ? (g[0] >= 0 ? "pos" : "neg") : "hint"}">${g ? (Math.abs(g[1]) >= 2 ? `${sgn(g[0], 1)} %` : "sin efecto claro") : "—"}</td></tr>
      <tr><td>Divisa</td><td class="num">${esc(r.moneda || "—")}</td></tr>
      <tr><td>Beta frente a su bolsa</td><td class="num">${V?.b != null ? nf(V.b, 2) : "—"}</td></tr></tbody></table></div></div>`;
  /* qué invalidaría */
  const inv = [];
  if (r.score != null) inv.push(`La nota baja de ${Math.max(40, r.score - 15)} (hoy ${r.score}).`);
  if (r.veredicto === "Alcista" && r.invalidacion) inv.push(`El precio cierra por debajo de ${nf(r.invalidacion, 2)} ${esc(r.moneda || "")} (invalida el técnico alcista).`);
  else if (r.veredicto === "Bajista" && r.sma200) inv.push(`Recupera su media de 200 sesiones (${nf(r.sma200, 2)}): dejaría de ser bajista.`);
  if (h3?.validado) inv.push(`${esc(h3.nombre)} pasa a «alerta» en el termómetro a 3 meses (umbral ${nf(h3.alerta, 0)} %).`);
  if (B.ver === "Aguanta") inv.push("El flujo de caja libre pasa a negativo con deuda neta.");
  inv.push("Ventas netas de directivos o salida de superinversores.");
  if (r.resultados && r.resultados >= new Date().toISOString().slice(0, 10)) inv.push(`Resultados del ${fmtDate(r.resultados)} por debajo de lo esperado o con guía a la baja.`);
  if (modo === "decision") return decision(c, { VD, X, h3, B, E, rows, favor, contra, todo: R.todo, inv, li, riesgo, P });
  const det = window.SCRProb || window.SCRStress ? `<details class="ui-det inf-det"><summary>Detalle completo: probabilidad, stress test con los 12 escenarios y estrés del balance</summary><div class="ui-det-b">${secRiesgo(c)}</div></details>` : "";
  return `<div class="inf">
    <div class="inf-print">Informe del valor · ${esc(r.nombre || r.sym)} (${esc(r.sym)}) · ${new Date().toISOString().slice(0, 10)} · cierre ${fmtDate(r.fecha_precio)} · Screener de Borja (baigar04.github.io/screener). Cifras con su fuente; las etiquetas y escenarios son reglas, no recomendaciones.</div>
    <div class="inf-verd"><span class="ui-pill ${PILLV[VD.label]}" data-tip="${esc(`Lectura por reglas (no es una recomendación ni una probabilidad): ${VD.why.join(" · ") || "sin señales fuertes"}`)}">${VD.label}</span>
      <div><div class="inf-verd-t">${esc(informeFrase(c, X))}</div><div class="hint">Corto: ${h3 ? (h3.validado ? `su bolsa en ${esc(h3.regimen.toLowerCase())}` : "su bolsa sin modelo validado") : "sin datos"} · Medio: ${P ? (P.ok ? "probabilidad validada" : "sin ventaja demostrada, cuenta la tasa base") : "sin datos"} · Largo: ${E && !E.na ? `escenario base ${E.S[1].up == null ? "negativo" : sgn(E.S[1].up, 0) + " % frente al precio"}` : "sin escenarios"}</div></div>
      <button class="icon-btn" data-infpdf="${esc(r.sym)}" title="Abre el diálogo de impresión con el Informe completo: elige «Guardar como PDF»">Descargar PDF</button></div>
    ${H.ui.exp(`<b>Cómo se forma la etiqueta.</b> Suma de reglas fijas: nota ≥ 70 (+1) o ≤ 40 (−1); técnico alcista (+1) o bajista (−1); balance que rompe con el beneficio −30 % (−1) o en tensión (−0,5); PER más de un 30 % sobre su sector (−0,5) o más de un 20 % por debajo (+0,5); su bolsa en alerta a 3 meses con modelo validado (−1); rompe en 3 o más escenarios (−0,5). Favorable desde +1,5; desfavorable desde −1. Es una forma de resumir lo que dice la página, no una probabilidad: ninguna de estas reglas ha demostrado por sí sola batir al mercado.`, "Cómo se forma la etiqueta")}
    <div class="inf-3">${corto}${medio}${largo}</div>
    <div class="inf-2 inf-tesis"><section class="fbox"><header><h2>Tesis a favor</h2><span class="fbox-r">hechos con su fuente</span></header><ul class="inf-ul">${favor.slice(0, 6).map(li).join("") || "<li class=\"hint\">Sin argumentos con datos suficientes.</li>"}</ul></section>
      <section class="fbox"><header><h2>Tesis en contra y por comprobar</h2><span class="fbox-r">hechos y dudas abiertas</span></header><ul class="inf-ul">${[...contra, ...R.todo].slice(0, 6).map(li).join("")}</ul></section></div>
    <div class="inf-2 inf-rc">${box("Riesgo aplicado a la acción", riesgo, "su bolsa, escenarios, balance, geopolítica")}${box("Catalizadores", `<div id="fcat"><div class="skel" style="height:140px"></div></div>`, "resultados, directivos, noticias")}</div>
    <div class="inf-2 inf-rc">${box("Qué invalidaría la tesis", `<ul class="inf-ul">${inv.map((x) => `<li>${x}</li>`).join("")}</ul><div class="method keep">Se recalcula con cada actualización.</div>`)}${box("Tu investigación", `<div class="f-ev">${myResearch(c)}</div>`, "diario de decisiones")}</div>
    ${apuestaBox(c, E, rows)}
    ${box("Modas y dependencias", modasDep(r.sym), "Radar y red de contagio · solo contexto")}
    ${det}
    <h2 class="sec">Tu investigación</h2>${secInvest(c)}</div>`;
}



/* ---------- Fase 19 · Lectura rápida (reglas en claude/lectura-f19-reglas.md) ----------
   Cada bloque abre con 1-3 frases salidas de los datos con plantillas fijas: conectores, la cifra clave en negrita y
   colores con un solo significado (verde favorable, rojo desfavorable, ámbar dudoso o a vigilar). Si falta un dato, la
   frase lo dice. Son funciones puras para poder probarlas caso a caso y sobre todo el universo. */
const LB = (t, cls = "") => `<b${cls ? ` class="${cls}"` : ""}>${t}</b>`;
const lecP = (html) => `<p class="lec">${html}</p>`;
const lecDet = (html, n = "Ver detalle") => `<details class="lec-det"><summary>${n}</summary><div class="lec-det-b">${html}</div></details>`;
function lecTecnico(r, m, cur = "") {
  if (!r || !r.veredicto) return `${LB("Sin lectura técnica")} (faltan precios).`;
  const v = r.veredicto.toLowerCase(), cv = r.veredicto === "Alcista" ? "pos" : r.veredicto === "Bajista" ? "neg" : "";
  const mm = r.sobre_mm200 == null ? "" : r.sobre_mm200 === true ? `, con el precio ${LB("sobre", "pos")} su media de 200 sesiones` : `, con el precio ${LB("bajo", "neg")} su media de 200 sesiones`;
  /* fase 28: con lectura de Murphy, ella abre la frase (es la que usan la estrategia y el PDF); el veredicto corto del screener va
     después y con su nombre (AVGO, 27-dic: «Técnico neutral… tendencia alcista en diario y en semanal») */
  if (m) return `${lecMurphy(m, cur)} Señal corta del screener (medias y RSI): ${LB(v, cv)}${mm}. Sin ventaja demostrada.`;
  const rsi = r.rsi == null ? "" : r.rsi > 70 ? `; ${LB(`RSI ${nf(r.rsi, 0)}: sobrecompra`, "warn")}, el impulso puede agotarse` : r.rsi < 30 ? `; ${LB(`RSI ${nf(r.rsi, 0)}: sobreventa`, "warn")}, el impulso puede girar` : `; RSI ${nf(r.rsi, 0)}, sin extremos`;
  const ra = r.r1a == null ? "" : ` En un año, ${LB(`${sgn(r.r1a, 0)} %`, r.r1a >= 0 ? "pos" : "neg")}.`;
  return `Técnico ${LB(v, cv)}${mm}${rsi}.${ra} Filtro sin ventaja demostrada.`;
}
/* 21 · lectura según Murphy (reglas y páginas en claude/murphy-f21-reglas.md) */
const TCLS = (t) => (t === "alcista" ? "pos" : t === "bajista" ? "neg" : "");
function lecMurphy(m, cur = "") {
  const p = [], u = cur ? " " + cur : "";
  const d = m.diaria, w = m.semanal;
  if (d && w) p.push(d === w && d !== "mixta" ? `Según Murphy, la tendencia es ${LB(d, TCLS(d))} en diario y en semanal: ${LB("coinciden", TCLS(d))}, tendencia fuerte.`
    : `Según Murphy, la tendencia diaria es ${LB(d, TCLS(d))} y la semanal ${LB(w, TCLS(w))}${d === "mixta" || w === "mixta" ? "" : ": no coinciden"}.`);
  if (m.lateral) p.push(`Las medias están ${LB("planas", "warn")} y el precio las cruza: en mercado lateral las medias dan señales falsas.`);
  const S = m.soporte, R = m.resistencia;
  if (S && R) p.push(`El precio (${nf(m.precio, 2)}) está entre el ${LB(`soporte ${nf(S.p, 2)}`)} (${S.cambio_papel ? "antiguo máximo" : "mínimo"} del ${fmtDate(S.fecha)}, ${sgn(S.dist, 1)} %) y la ${LB(`resistencia ${nf(R.p, 2)}`)} (${R.cambio_papel ? "antiguo mínimo" : "máximo"} del ${fmtDate(R.fecha)}, ${sgn(R.dist, 1)} %).`);
  else if (R) p.push(`${LB("Sin soporte", "warn")} en el último año: el precio está en mínimos de 12 meses; la resistencia más cercana es ${LB(nf(R.p, 2))} (${sgn(R.dist, 1)} %).`);
  else if (S) p.push(`${LB("Sin resistencia")} en el último año: el precio está en máximos de 12 meses; el soporte más cercano es ${LB(nf(S.p, 2))} (${sgn(S.dist, 1)} %).`);
  if (R) p.push(`Por tanto, la ruptura al alza solo vale con un ${LB(`cierre sobre ${nf(R.rompe, 2)}${u}`)} (3 % más allá) o dos cierres seguidos sobre ${nf(R.p, 2)}; el intradía no basta.`);
  if (m.ruptura) p.push(`${LB(m.ruptura.lado === "alcista" ? "Acaba de romper al alza" : "Acaba de romper a la baja", m.ruptura.lado === "alcista" ? "pos" : "neg")} el nivel ${nf(m.ruptura.nivel, 2)}: al inicio de un movimiento el RSI pesa poco.`);
  const t = m.retro;
  if (t && t.pct != null && t.zona !== "sin retroceso") {
    const z = t.zona === "33-50 %" ? `dentro de la zona normal (33-50 %)${t.sube ? ", donde Murphy sitúa la zona de compra en tendencia alcista" : ""}` : t.zona === "menos de un tercio" ? "menos de un tercio, una corrección pequeña" : t.zona === "50-66 %" ? "entre la mitad y dos tercios" : t.zona === "más de dos tercios" ? "más de dos tercios, el máximo habitual: el tramo se debilita" : "más del 100 %: el tramo queda anulado";
    p.push(`Ha devuelto el ${LB(`${nf(t.pct, 0)} %`, t.zona === "33-50 %" ? "" : t.pct > 66 ? "warn" : "")} de su último tramo ${t.sube ? "alcista" : "bajista"}, ${z}.`);
  }
  const q = m.rsi;
  if (q?.v != null) {
    let x = q.estado === "sobrecompra" ? `${LB(`RSI ${nf(q.v, 0)}: sobrecompra`, "warn")} (umbral ${q.alto}${q.alto === 80 ? ", porque la tendencia es fuerte" : ""})${m.fuerte ? "; en tendencia fuerte vender solo por esto es prematuro" : ""}`
      : q.estado === "sobreventa" ? `${LB(`RSI ${nf(q.v, 0)}: sobreventa`, "warn")} (umbral ${q.bajo}${q.bajo === 20 ? ", porque la tendencia es fuerte" : ""})${m.fuerte ? "; en tendencia fuerte comprar solo por esto es prematuro" : ""}`
      : `RSI ${nf(q.v, 0)}, sin extremos (umbrales ${q.alto}/${q.bajo})`;
    if (q.div) x += `; además, ${LB(`divergencia ${q.div.tipo}`, q.div.tipo === "alcista" ? "pos" : "neg")} ${q.div.confirmada ? "confirmada" : "sin confirmar"} (precio ${q.div.tipo === "bajista" ? "más alto" : "más bajo"} con el RSI de ${nf(q.div.r1, 0)} a ${nf(q.div.r2, 0)})`;
    p.push(x + ".");
  }
  const fi = m.fr_indice, fs = m.fr_sector;
  if (fi || fs) {
    /* fase 28: «mejor/peor» es la línea de fuerza relativa frente a su media de 50 sesiones, no el cambio de 3 meses; dicho junto
       a un +11,6 % parecía contradictorio (KO, 27-dic). Se nombran las dos cosas por separado. */
    const one = (f, ref) => `${`frente a ${ref}`.replace("frente a el ", "frente al ")} ${LB(f.sube ? "al alza" : "a la baja", f.sube ? "pos" : "neg")} (línea ${f.sube ? "sobre" : "bajo"} su media de 50 sesiones; ${sgn(f.c3m, 1)} % en 3 meses)`;
    p.push(`Fuerza relativa ${[fi && one(fi, m.ref_nombre || "su índice"), fs && one(fs, "su sector")].filter(Boolean).join(" y ")}.`);
  }
  return p.join(" ");
}
function tabMurphy(m, cur = "", res = null) {
  if (!m) return '<div class="hint">Sin lectura de Murphy (historia de precios insuficiente).</div>';
  const u = esc(cur || ""), lvl = (x, t) => !x ? `<tr><td>${t}</td><td colspan="4" class="hint">${t === "Resistencia" ? "Sin resistencia en el último año (máximos de 12 meses)" : "Sin soporte en el último año (mínimos de 12 meses)"}</td></tr>`
    : `<tr><td>${t}</td><td><b>${nf(x.p, 2)}</b></td><td>${fmtDate(x.fecha)} · ${x.cambio_papel ? (t === "Soporte" ? "antiguo máximo (cambio de papeles)" : "antiguo mínimo (cambio de papeles)") : x.origen} · cierre ${nf(x.cierre, 2)}</td><td class="${x.dist >= 0 ? "pos" : "neg"}">${sgn(x.dist, 1)} %</td><td>${nf(x.rompe, 2)}</td></tr>`;
  const niv = `<div class="apu-s">Niveles (velas diarias, último año)</div><div class="rsk-scroll"><table class="ft inf-t"><thead><tr><th></th><th>Nivel (intradía)</th><th>Origen</th><th>Distancia</th><th>Ruptura válida (3 %)</th></tr></thead><tbody>${lvl(m.resistencia, "Resistencia")}${lvl(m.soporte, "Soporte")}</tbody></table></div>
    <div class="hint">Soporte = mínimo de reacción previo; resistencia = máximo de reacción previo (extremo de ±20 sesiones); un nivel roto cambia de papel (Murphy, cap. 4, pp. 81-89). La ruptura vale con un cierre un 3 % más allá o dos cierres seguidos (pp. 97-98).${m.ult_min || m.ult_max ? ` Último mínimo de reacción: ${m.ult_min ? `${nf(m.ult_min.p, 2)} (${fmtDate(m.ult_min.fecha)})` : "—"}; último máximo: ${m.ult_max ? `${nf(m.ult_max.p, 2)} (${fmtDate(m.ult_max.fecha)})` : "—"}. Romperlos es el primer aviso de cambio de tendencia (pp. 83-84).` : ""}</div>`;
  const t = m.retro;
  const ret = t ? `<div class="apu-s" style="margin-top:8px">Retroceso del último tramo</div><table class="ft inf-t"><tbody>
      <tr><td>Tramo</td><td>${t.sube ? "Subida" : "Bajada"} de ${nf(t.desde[1], 2)} (${fmtDate(t.desde[0])}) a ${nf(t.hasta[1], 2)} (${fmtDate(t.hasta[0])}) · tramos de más del ${nf(t.filtro, 0)} %</td></tr>
      <tr><td>Devuelto</td><td><b>${nf(t.pct, 0)} %</b> · ${esc(t.zona)}</td></tr>
      <tr><td>Niveles</td><td>33 %: ${nf(t.n33, 2)} · 50 %: ${nf(t.n50, 2)} · 66 %: ${nf(t.n66, 2)}</td></tr></tbody></table>
    <div class="hint">Las correcciones suelen devolver entre un tercio y la mitad del tramo; dos tercios es el máximo habitual (Murphy, cap. 4, p. 112).</div>` : "";
  const g = (x) => (x == null ? "—" : x);
  const lista = [["Tendencia diaria (medias de 50 y 200)", `${g(m.diaria)} · media de 50 ${g(m.m50_dir)}, de 200 ${g(m.m200_dir)}`, "cap. 9, pp. 228-229"],
    ["Tendencia semanal (media de 40 semanas)", `${g(m.semanal)} · media ${g(m.m40s_dir)}${m.m40s ? ` (${nf(m.m40s, 2)})` : ""}`, "cap. 9, p. 240"],
    ["Soporte y resistencia", `${m.soporte ? nf(m.soporte.p, 2) : "—"} / ${m.resistencia ? nf(m.resistencia.p, 2) : "—"}`, "cap. 4, pp. 81-90"],
    ["Retroceso 33-50-66 %", t ? `${nf(t.pct, 0)} %` : "sin tramo claro", "cap. 4, p. 112"],
    ["Osciladores (RSI 14)", m.rsi?.v != null ? `${nf(m.rsi.v, 1)} · umbrales ${m.rsi.alto}/${m.rsi.bajo}` : "—", "cap. 10, pp. 266-268"],
    ["Divergencias", m.rsi?.div ? `${m.rsi.div.tipo} ${m.rsi.div.confirmada ? "confirmada" : "sin confirmar"} (${fmtDate(m.rsi.div.f1)} y ${fmtDate(m.rsi.div.f2)})` : "ninguna en 60 días", "cap. 10, pp. 266-269"],
    ["Fuerza relativa", [m.fr_indice && `índice ${m.fr_indice.sube ? "al alza" : "a la baja"} (${sgn(m.fr_indice.c3m, 1)} % en 3 m)`, m.fr_sector && `sector ${m.fr_sector.sube ? "al alza" : "a la baja"} (${sgn(m.fr_sector.c3m, 1)} % en 3 m)`].filter(Boolean).join(" · ") || "—", "cap. 17, pp. 446-447"]];
  const lis = `<div class="apu-s" style="margin-top:8px">Lista de comprobación de Murphy (cap. 19, p. 476)</div><div class="rsk-scroll"><table class="ft inf-t"><tbody>${lista.map(([a, b, c]) => `<tr><td>${a}</td><td>${esc(b)}</td><td class="hint">${c}</td></tr>`).join("")}</tbody></table></div>
    <div class="hint">No cubierto todavía: volumen, huecos, figuras de precio, ondas de Elliott, Fibonacci, ciclos, punto y figura y opinión contraria. Konkorde no está en Murphy: sin lectura en el informe (sigue en el gráfico).</div>`;
  const P = m.plan, nr = res ? daysTo(res) : null;
  const plan = P ? `<div class="apu-s" style="margin-top:8px">${nr != null && nr >= 0 && nr <= 30 ? `Plan tras resultados (${fmtDate(res)})` : "Plan por reglas"}</div><table class="ft inf-t"><tbody>
      <tr><td>Entrada</td><td>${nf(m.precio, 2)} ${u}${nr != null && nr >= 0 && nr <= 30 ? " · con resultados en " + nr + " días, recalcula con el primer cierre después de publicarlos" : ""}</td></tr>
      <tr><td>Protección</td><td>${nf(P.stop, 2)} (soporte menos 1 vez la volatilidad diaria, ${nf(m.atr, 2)}) · riesgo ${nf(P.riesgo_pct, 1)} %</td></tr>
      <tr><td>Objetivo</td><td>${nf(P.objetivo, 2)} (resistencia) · recorrido ${sgn(P.premio_pct, 1)} %</td></tr>
      <tr><td>Recompensa / riesgo</td><td><b class="${P.ok ? "pos" : "warn"}">${nf(P.rr, 1)} a 1</b> · ${P.ok ? "llega al 3 a 1 que exige Murphy" : "no llega al 3 a 1 que exige Murphy"}${m.diaria === "bajista" ? ' · <span class="warn">la tendencia diaria es bajista: comprar iría contra ella</span>' : ""}</td></tr></tbody></table>
    <div class="hint">Murphy: solo operaciones con recompensa al menos 3 veces el riesgo; protección según la volatilidad; riesgo máximo por valor, 5 % del capital, y compromiso, 10-15 % (cap. 16, pp. 417-419). Informativo, sin ventaja demostrada; no es asesoramiento.</div>` : "";
  return niv + ret + plan + lis;
}
function lecLista(cr) {
  const n = (k) => cr.filter((x) => x[1] === k).length;
  const mal = cr.filter((x) => x[1] === "mal").map((x) => x[0].toLowerCase()), ojo = cr.filter((x) => x[1] === "ojo").map((x) => x[0].toLowerCase());
  const lista = (xs) => xs.length > 1 ? `${xs.slice(0, -1).join(", ")} y ${xs[xs.length - 1]}` : xs[0];
  let t = `${LB(`${n("bien")} de ${cr.length} criterios`, n("bien") >= cr.length / 2 ? "pos" : "")} están bien.`;
  if (mal.length) t += ` ${mal.length === 1 ? "Falla" : "Fallan"} ${LB(lista(mal), "neg")}.`;
  if (ojo.length) t += ` ${mal.length ? "Además, hay" : "Hay"} que vigilar ${LB(lista(ojo), "warn")}.`;
  if (!mal.length && !ojo.length) t += " Ninguno en contra.";
  if (n("sd")) t += ` ${n("sd")} sin dato.`;
  return t;
}
function lecValor(E, precio, cur) {
  if (!E || E.na) return `${LB("Sin valoración por flujo de caja")} (${esc(E?.na || "sin datos")})${E?.na === "financiera" ? ": en bancos y aseguradoras el flujo de caja libre no mide el negocio; mira la valoración frente a su sector y su historia" : ""}.`;
  const b = E.S[1];
  if (!(b.px > 0)) return `Con estos supuestos el escenario base sale ${LB("negativo", "neg")}: la deuda pesa más que el flujo de caja; el método mide mal este valor.`;
  const up = b.up, cls = up >= 15 ? "pos" : up <= -15 ? "neg" : "";
  let t = `Según sus cuentas, el escenario base vale ${LB(`${nf(b.px, 2)} ${cur}`)} ${LB("hoy")}, un ${LB(`${nf(Math.abs(up), 0)} %`, cls)} ${up >= 0 ? "por encima del" : "por debajo del"} precio (${nf(precio, 2)}).`;
  if (E.base) t += ` Parte de ${LB(baseTxt(E))}${E.cons?.g1 != null ? `, con el ${sgn(E.cons.g1, 0)} % que prevén los analistas para el año siguiente` : ""} y de un margen de caja del ${LB(`${nf(E.mBase, 1)} %`)} (${E.estable ? "el actual, estable" : "media del actual y su historia"}).`;   /* 24 */
  if (E.ciclico) t += ` ${LB("Valor cíclico:", "warn")} su historia mide el ciclo y el valor depende de en qué punto esté.`;
  if (E.gi?.g != null) {
    const g = E.gi.g, h = E.cg, exige = h != null && g > h + 2;
    t += ` ${exige ? "Por tanto, para justificar el precio" : "Para justificar el precio"} sus ventas tendrían que crecer un ${LB(`${sgn(g, 1)} %`, exige ? "warn" : "")} al año durante 5 años, ${h == null ? "" : `frente al ${sgn(h, 1)} % de su historia`}${exige ? ": el mercado pide más de lo que ha hecho" : h != null && g < h - 2 ? ": menos de lo que ha hecho" : ""}.`;
  } else if (E.gi?.above) t += ` Ni creciendo un 60 % al año llegaría al precio: el mercado ${LB("descuenta mucho más", "warn")} de lo que da su historia.`;
  else if (E.gi?.below) t += ` Incluso cayendo un 30 % al año valdría más que el precio.`;
  if (E.wacc) t += ` Se descuenta al ${LB(`${nf(E.k, 1)} %`)} (coste medio del capital)${E.sbc ? ` y ${LB("los pagos en acciones se restan como gasto")} (${nf(E.sbc.pct, 1)} % de las ventas)` : ", sin dato de pagos en acciones"}.`;
  if (E.adq?.length) t += ` ${LB("Aviso:", "warn")} sus ventas saltaron más de un 40 % en ${E.adq.join(", ")} (posible adquisición): el crecimiento histórico puede estar inflado.`;
  return t;
}
function lecRiesgo(w, B, T) {
  const p = [];
  if (w && w.v != null) p.push(`En su peor escenario (${esc(w.e.etiqueta || w.e.nombre)}${w.q === 0.5 ? ", estimado" : ""}) ${w.v < 0 ? "caería" : "subiría"} un ${LB(`${nf(Math.abs(w.v), 0)} %`, w.ver === "Rompe" ? "neg" : w.ver === "Tensión" ? "warn" : "")}${w.ref != null ? `, frente al ${sgn(w.ref, 0)} % de su bolsa` : ""}.`);
  else p.push(`${LB("Sin stress test")} (historia de precios insuficiente).`);
  if (B?.ver) p.push(`Con el beneficio −30 % su balance ${LB(B.ver === "Aguanta" ? "aguanta" : B.ver === "Tensión" ? "entra en tensión" : "rompe", B.ver === "Aguanta" ? "pos" : B.ver === "Tensión" ? "warn" : "neg")}.`);
  if (T) p.push(`Por tanto, tamaño máximo ${LB(`${nf(T.p * 100, 1)} %`)} de la cartera (límite: ${esc(T.lim)}${T.alerta ? "; su bolsa en alerta, la mitad" : ""}).`);
  return p.join(" ");
}
function lecEvento(x) {
  /* x: { fecha, momento, nReac, habitual, opc: {mov, fiable} | null, bat, conDato } */
  if (!x.fecha) return `${LB("Sin fecha")} de próximos resultados en la fuente.${x.nReac >= 4 ? ` Tras resultados suele moverse un ${LB(`${nf(x.habitual, 1)} %`)} (mediana de ${x.nReac}).` : ""}`;
  let t = `Publica resultados el ${LB(fmtDate(x.fecha))}${x.momento && x.momento !== "?" ? ` (${MOMENTO[x.momento]})` : ""}.`;
  if (x.nReac >= 4) t += ` Tras resultados suele moverse un ${LB(`${nf(x.habitual, 1)} %`)} (mediana de ${x.nReac})${x.conDato ? ` y batió el BPA esperado ${LB(`${x.bat} de ${x.conDato}`, x.bat / x.conDato >= 0.75 ? "pos" : x.bat / x.conDato < 0.5 ? "neg" : "")} veces` : ""}.`;
  else if (x.nReac) t += ` Solo ${x.nReac} reacciones previas: pocas para hablar de movimiento habitual.`;
  if (x.opc?.fiable) {
    const k = x.nReac >= 4 && x.habitual ? x.opc.mov / x.habitual : null;
    t += ` Las opciones pagan ${LB(`± ${nf(x.opc.mov, 1)} %`)}${k == null ? "" : k >= 1.2 ? `, ${LB("más de lo habitual", "warn")} (${nf(k, 2)} veces): el mercado espera un movimiento grande` : k <= 0.8 ? `, ${LB("menos de lo habitual", "warn")} (${nf(k, 2)} veces): el mercado espera un movimiento pequeño` : `, ${LB("en línea con lo habitual")} (${nf(k, 2)} veces)`}.`;
  } else if (x.opc === null) t += " Sin cadena de opciones fiable para este evento.";
  return t;
}
function lecMercado(m, nos12, cur, P0 = null) {   /* 23: P0 = el único precio de referencia del informe (cierre de los datos) */
  /* m: datos del mercado (data/m) o null; nos12: nuestro valor a 12 meses */
  if (!m) return `${LB("Sin datos del mercado")} para este valor todavía.`;
  const o = m.obj || {}, P = P0 || m.precio_ref, p = [];
  if (o.media == null) p.push(`${LB("Ningún analista")} publica precio objetivo en la fuente.`);
  else if (!o.usable) p.push(`El objetivo medio de la fuente ${LB("no es fiable", "warn")} (${esc((o.avisos || [])[0] || "aviso")}): no se compara.`);
  else {
    const ua = P ? (o.media / P - 1) * 100 : null;
    if (nos12 > 0 && P) {
      const un = (nos12 / P - 1) * 100, mas = o.media > nos12;
      p.push(`${LB(mas ? "Los analistas ven más recorrido que nosotros." : "Los analistas ven menos recorrido que nosotros.")} Su objetivo medio a 12 meses${o.n ? ` (${o.n} analistas)` : ""} es ${LB(`${nf(o.media, 2)} ${cur} (${sgn(ua, 0)} %)`, ua >= 0 ? "pos" : "neg")}, ${mas ? "mientras que" : "y"} nuestro valor a 12 meses es ${LB(`${nf(nos12, 2)} ${cur} (${sgn(un, 0)} %)`, un >= 0 ? "pos" : "neg")}.`);
    } else p.push(`Los analistas${o.n ? ` (${o.n})` : ""} ponen un objetivo medio a 12 meses de ${LB(`${nf(o.media, 2)} ${cur}${ua != null ? ` (${sgn(ua, 0)} %)` : ""}`, ua >= 0 ? "pos" : "neg")}; nosotros no tenemos valor a 12 meses para comparar.`);
  }
  const rv = m.rev?.["+1y"] || m.rev?.["0y"], r90 = rv?.r90;
  const comp = /más recorrido/.test(p[0] || "") ? 1 : /menos recorrido/.test(p[0] || "") ? -1 : 0;
  const con = !comp || Math.abs(r90 ?? 0) < 1 ? "Además" : (comp > 0) === (r90 > 0) ? "Además" : "Sin embargo";
  if (r90 != null) p.push(`${p.length ? con + ", en" : "En"} 90 días el consenso ${Math.abs(r90) < 1 ? `${LB("no cambia")} su previsión de beneficio` : `${LB(r90 > 0 ? "sube" : "baja", r90 > 0 ? "pos" : "neg")} su previsión de beneficio un ${LB(`${nf(Math.abs(r90), 1)} %`, r90 > 0 ? "pos" : "neg")}`} del ${m.rev?.["+1y"] ? "año próximo" : "año en curso"}.`);
  return p.join(" ");
}
/* Fase 20 · descomposición del objetivo de los analistas frente a nuestro valor a 12 meses (claude/valoracion-f20-reglas.md):
   pagos en acciones + crecimiento de los próximos 2 años del consenso + resto = diferencia total, siempre. */
function descomp(x) {
  /* x: { obj, nos12, k (%), base, pxSin, pxCons } → null si no se puede */
  if (!(x.obj > 0) || !(x.nos12 > 0) || !(x.base > 0)) return null;
  const f = 1 + x.k / 100, D = x.obj - x.nos12;
  const a = x.pxSin != null ? (x.pxSin - x.base) * f : 0, b = x.pxCons != null ? (x.pxCons - x.base) * f : null;
  if (b == null) return null;
  return { D, partes: [["pagos en acciones (los restamos como gasto; los analistas suelen usar beneficio ajustado)", a], ["crecimiento de los próximos 2 años que prevé el consenso", b], ["el resto (crecimiento y márgenes a largo plazo y el múltiplo que pagan los analistas)", D - a - b]] };
}
function lecDescomp(R, cur) {
  if (!R) return "";
  const pc = (v) => (Math.abs(R.D) > 1e-9 ? (v / R.D) * 100 : 0);
  const p = R.partes.map(([t, v]) => `${t}: ${LB(`${sgn(v, 2)} ${cur}`, "")} (${sgn(pc(v), 0)} %)`);
  return `La diferencia de ${LB(`${sgn(R.D, 2)} ${cur}`)} entre el objetivo y nuestro valor a 12 meses se reparte así: ${p[0]}; ${p[1]}; y ${p[2]}.`;
}
window.SCRLectura = { lecTecnico, lecMurphy, tabMurphy, lecLista, lecValor, lecRiesgo, lecEvento, lecMercado, descomp, lecDescomp };
/* ---------- 23 · crecimiento de las ventas previstas, calculado por nosotros ----------
   El campo «growth» de Yahoo llega roto en ventas (TER, 16-dic: 0 % y +100 % en vez de +21 % y +64 %). Base, por orden:
   1) EE. UU.: ventas reales de la SEC del mismo periodo del año anterior (trimestre que cierra unos 365 días antes del
   trimestre previsto; año = último 10-K); 2) ventas del año anterior que da la propia fuente (lecturas desde el 27-dic);
   3) solo el año siguiente: frente a la previsión del año en curso. Nunca el campo de Yahoo. */
function crecVentas(m, c) {
  const V = m?.ventas || {}, out = {};
  const av = (p) => (V[p] && V[p][0] > 0 ? V[p][0] : null);
  const q = c?.q || [], L = q.length ? q[q.length - 1] : null;
  const dq = (k) => {   /* trimestre previsto k (1 = el siguiente al último publicado): el que cerró un año antes */
    if (!L) return null;
    const t = new Date(L[Q.fin] + "T00:00:00Z").getTime() + k * 91 * 864e5 - 365 * 864e5;
    const x = q.find((r) => Math.abs(new Date(r[Q.fin] + "T00:00:00Z").getTime() - t) <= 20 * 864e5 && r[Q.v] > 0);
    return x ? [x[Q.v], `SEC, ${qLabel(x)}`] : null;
  };
  const fy = c?.fy?.length ? c.fy[c.fy.length - 1] : null;
  const base = {
    "0q": dq(1) || (V["0q"]?.[5] > 0 ? [V["0q"][5], "fuente, mismo trimestre del año anterior"] : null),
    "+1q": dq(2) || (V["+1q"]?.[5] > 0 ? [V["+1q"][5], "fuente, mismo trimestre del año anterior"] : null),
    "0y": fy && fy[FY.v] > 0 ? [fy[FY.v], `SEC, ejercicio ${fy[FY.fin].slice(0, 4)}`] : V["0y"]?.[5] > 0 ? [V["0y"][5], "fuente, año anterior"] : null,
    "+1y": av("0y") ? [av("0y"), "previsión del año en curso"] : null,
  };
  /* si la SEC y la fuente no hablan del mismo año (más de un 10 % de diferencia), manda la fuente: es su mismo periodo */
  if (base["0y"] && /^SEC/.test(base["0y"][1]) && V["0y"]?.[5] > 0 && Math.abs(base["0y"][0] / V["0y"][5] - 1) > 0.1) base["0y"] = [V["0y"][5], "fuente, año anterior (la SEC no coincide con su periodo)"];
  /* desde una base minúscula (empresas casi sin ventas: biotecnológicas, eVTOL…) el % no informa: si la previsión es más de
     20 veces la base o menos de 1/20, no se da crecimiento y se dice por qué (27-dic: ABUS +1.753 %, ACHR +5.669 %) */
  for (const p of ["0q", "+1q", "0y", "+1y"]) {
    const a = av(p), b = base[p];
    if (!a || !b) { out[p] = null; continue; }
    const q = a / b[0];
    out[p] = q > 20 || q < 0.05 ? { g: null, base: b[0], src: b[1], sinComp: true } : { g: (q - 1) * 100, base: b[0], src: b[1] };
  }
  return out;
}
/* ---------- 22 · Conclusión por horizonte y señales (reglas en claude/conclusion-f22-reglas.md) ----------
   hechosHz junta los datos ya calculados (17, 18, 20, 21, directivos, smart money, etiqueta); conclusionHz los convierte en
   frases y lecturas; contradiccionesHz vuelve a calcular cada lectura por su cuenta y comprueba que ninguna frase contradice
   su dato. La comprobación de pantalla la pasa por todo el universo. */
function hechosHz({ r, E, mur, B, m, ev, ins, insOk = true, insErr = false, sm, VD, cur }) {
  const P = r?.precio || null, b = E && !E.na ? E.S[1] : null;
  const n12 = b?.px > 0 && E.k != null && P ? b.px * (1 + E.k / 100) : null;
  const o = m?.obj || {}, vivo = m && m.f && Math.round((Date.now() - new Date(m.f + "T00:00:00Z")) / 864e5) <= MK_CADUCA;
  const Pr = P || m?.precio_ref;   /* 23: el mismo precio de referencia que el resto del informe */
  const obj = vivo && o.media != null && o.usable && Pr ? { media: o.media, up: (o.media / Pr - 1) * 100 } : null;
  const dias = ev?.fecha ? daysTo(ev.fecha) : null;
  const mov = ev?.opc?.fiable ? ev.opc.mov : null, hab = ev?.nReac >= 4 && ev?.habitual ? ev.habitual : null;
  return {
    sym: r?.sym, P, cur: cur || "",
    nos12: n12 ? { px: n12, up: (n12 / P - 1) * 100 } : null, obj,
    semanal: mur?.semanal || null, diaria: mur?.diaria || null,
    sop: mur?.soporte?.p ?? null, res: mur?.resistencia?.p ?? null, rompe: mur?.resistencia?.rompe ?? null,
    opcUS: r.region ? r.region === "EE. UU." : !String(r.sym || "").includes("."), rr: mur?.plan?.rr ?? null, stop: mur?.plan?.stop ?? null, riesgoPct: mur?.plan?.riesgo_pct ?? null, ultMin: mur?.ult_min?.p ?? null,
    fechaP: r?.fecha_precio || null, edadP: r?.fecha_precio ? -daysTo(r.fecha_precio) : null,   /* 25: motor de decisión */
    ev: { fecha: ev?.fecha || null, dias, momento: ev?.momento || null, mov, hab, nReac: ev?.nReac || 0, k: mov != null && hab ? mov / hab : null },
    /* fase 28: gm = crecimiento medio del camino de la valoración 2.0 (consenso que converge a su base); con él se compara lo que
       pide el precio, como hace la propia valoración (ASML, 27-dic: base +13 % sobre el precio y largo plazo «en contra» por comparar
       solo con la historia) */
    largo: E && !E.na ? { g: E.gi?.g ?? null, h: E.cg ?? null, gm: Array.isArray(E.camino) && E.camino.length === 5 ? ((E.camino.reduce((a, x) => a * (1 + x / 100), 1)) ** (1 / 5) - 1) * 100 : null, above: !!E.gi?.above, below: !!E.gi?.below } : null, bal: B?.ver || null,
    us: !!r && !String(r.sym || "").includes("."),
    insOk: !!insOk, insErr: !!insErr,
    ins: ins ? { nc: ins.n_compras || 0, nv: ins.n_ventas || 0, c: ins.compras || 0, v: ins.ventas || 0, vp: ins.ventas_plan || 0, quien: ins.compradores || 0, racimo: !!ins.racimo } : null,
    sm: sm ? { p: sm.p ?? null, n: sm.n ?? 0, cong: sm.cong ?? 0 } : null,
    vd: VD ? { label: VD.label, score: VD.score, why: VD.why || [] } : null,
  };
}
const HZCLS = { "a favor": "pos", "en contra": "neg", mixta: "warn", alto: "neg", normal: "", bajo: "pos" };
const usdHz = (v) => (v >= 1e6 ? `${nf(v / 1e6, 1)} M $` : v >= 1e3 ? `${nf(v / 1e3, 0)} mil $` : `${nf(v, 0)} $`);
function conclusionHz(F) {
  const out = [], u = F.cur ? " " + F.cur : "";
  /* hasta resultados: riesgo del evento, no dirección */
  const e = F.ev, cerca = e.fecha && e.dias != null && e.dias >= 0 && e.dias <= 30;
  let rl = "sin evento", rf;
  const niv = F.sop != null || F.res != null ? ` En precio, ${F.sop != null && F.res != null ? `entre el soporte ${LB(nf(F.sop, 2))} y la resistencia ${LB(nf(F.res, 2))}` : F.res != null ? `sin soporte en 12 meses y con la resistencia en ${LB(nf(F.res, 2))}` : `sin resistencia en 12 meses y con el soporte en ${LB(nf(F.sop, 2))}`}${F.rompe != null ? `; la ruptura al alza vale con un cierre sobre ${nf(F.rompe, 2)}${u}` : ""}.` : "";
  if (cerca) {
    rl = e.mov == null ? "sin dato de opciones" : e.k != null ? (e.k >= 1.2 ? "alto" : e.k <= 0.8 ? "bajo" : "normal") : e.mov >= 8 ? "alto" : "normal";
    rf = `Publica el ${LB(fmtDate(e.fecha))} (en ${e.dias} días)${e.mov == null ? "; sin cadena de opciones fiable" : `; las opciones pagan ${LB(`± ${nf(e.mov, 1)} %`)}${e.k != null ? `, ${nf(e.k, 2)} veces su movimiento habitual (± ${nf(e.hab, 1)} %)` : " (pocas reacciones previas para comparar)"}`}: riesgo del evento ${LB(rl, HZCLS[rl])}.${niv}`;
  } else rf = `${e.fecha && e.dias >= 0 ? `Sin resultados en los próximos 30 días (siguientes el ${fmtDate(e.fecha)}).` : "Sin fecha de próximos resultados en la fuente."}${niv}`;
  out.push({ id: "res", t: cerca ? "Hasta resultados" : "Próximas semanas", l: rl, f: rf, pts: [] });
  /* 12 meses: puntos de nuestro valor, los analistas y la tendencia semanal */
  const pts = [];
  if (F.nos12) pts.push(["nuestro valor a 12 meses", F.nos12.up >= 15 ? 1 : F.nos12.up <= -15 ? -1 : 0, `${sgn(F.nos12.up, 0)} %`]);
  if (F.obj) pts.push(["objetivo de los analistas", F.obj.up >= 10 ? 1 : F.obj.up <= 0 ? -1 : 0, `${sgn(F.obj.up, 0)} %`]);
  if (F.semanal) pts.push(["tendencia semanal", F.semanal === "alcista" ? 1 : F.semanal === "bajista" ? -1 : 0, F.semanal]);
  const t12 = pts.reduce((a, x) => a + x[1], 0), l12 = !pts.length ? "sin datos" : t12 >= 2 ? "a favor" : t12 <= -2 ? "en contra" : "mixta";
  const f12 = !pts.length ? "Sin valoración, sin objetivo fiable de los analistas y sin tendencia semanal." :
    `${LB(l12.charAt(0).toUpperCase() + l12.slice(1), HZCLS[l12])} (${t12 > 0 ? "+" : t12 < 0 ? "−" : ""}${Math.abs(t12)}): ${pts.map(([n, v, x]) => `${n} ${LB(x, v > 0 ? "pos" : v < 0 ? "neg" : "")}`).join(", ")}.`;
  out.push({ id: "12m", t: "12 meses", l: l12, f: f12, pts, total: t12 });
  /* largo plazo: lo que descuenta el precio frente a su historia, y el balance */
  const L = F.largo;
  let ll = "sin datos", lf = "Sin escenarios por flujo de caja para este valor.";
  if (L && (L.g != null || L.above || L.below)) {
    const ref = L.gm ?? L.h, pide = L.g != null && ref != null ? L.g - ref : null;
    const contra = L.above || (pide != null && pide >= 2) || F.bal === "Rompe";
    const favor = !contra && (L.below || (pide != null && pide <= -2)) && F.bal === "Aguanta";
    ll = contra ? "en contra" : favor ? "a favor" : "mixta";
    const q = L.above ? "ni creciendo un 60 % al año llegaría al precio" : L.below ? "incluso cayendo un 30 % al año valdría más que el precio" :
      `el precio pide crecer un ${LB(`${sgn(L.g, 1)} %`)} al año 5 años${L.gm != null ? ` frente al ${sgn(L.gm, 1)} % que espera la valoración (consenso y reglas${L.h != null ? `; su historia: ${sgn(L.h, 1)} %` : ""})` : L.h != null ? ` frente al ${sgn(L.h, 1)} % de su historia` : ""}`;
    lf = `${LB(ll.charAt(0).toUpperCase() + ll.slice(1), HZCLS[ll])}: ${q}; ${F.bal ? `balance que ${F.bal === "Aguanta" ? "aguanta" : F.bal === "Tensión" ? "entra en tensión" : "rompe"} con el beneficio −30 %` : "balance sin prueba (banco, aseguradora o sin datos)"}.`;
  }
  out.push({ id: "largo", t: "Largo plazo", l: ll, f: lf, pts: [] });
  /* señales */
  const I = F.ins, sen = [];
  if (I && (I.nc || I.nv)) sen.push(`Directivos (90 días): ${I.nc ? `${LB(`${I.nc} ${I.nc === 1 ? "compra" : "compras"}`, "pos")} por ${usdHz(I.c)} (${I.quien} ${I.quien === 1 ? "directivo" : "directivos"}${I.racimo ? ", en racimo" : ""})` : "ninguna compra"}${I.nv ? `; ${LB(`${I.nv} ${I.nv === 1 ? "venta" : "ventas"}`, "neg")} por ${usdHz(I.v)}, el ${nf(I.v ? (100 * I.vp) / I.v : 0, 0)} % programadas (plan 10b5-1)` : "; ninguna venta"}. Las ventas programadas dicen poco; lo estudiado son compras de varios directivos, sin ventaja en nuestro examen (−1,6 % al año).`);
  else sen.push(!F.us ? "Directivos: sin datos (los formularios 4 solo existen en EE. UU.)." : F.insErr ? "Directivos: no se pudieron cargar los datos." : !F.insOk ? "Directivos: cargando…" : "Directivos: ninguna compra ni venta en mercado abierto en 90 días.");
  sen.push(F.sm?.p != null ? `Smart money ${LB(`percentil ${Math.round(F.sm.p)}`)}: su posición en todo el universo por superinversores que lo tienen (${F.sm.n}), sus compras y ventas del trimestre${F.sm.cong ? ` y ${F.sm.cong} operaciones del Congreso` : " y el Congreso"}. No es el porcentaje de fondos que lo tienen; los 13F llegan hasta 45 días tarde.`
    : "Smart money: ningún superinversor lo tiene ni hay operaciones del Congreso; en la nota cuenta 50.");
  if (F.vd) sen.push(`Etiqueta ${LB(`«${F.vd.label}»`)}: suma ${F.vd.score > 0 ? "+" : F.vd.score < 0 ? "−" : ""}${nf(Math.abs(F.vd.score), 1)}${F.vd.why.length ? ` (${F.vd.why.join(", ")})` : " (ninguna señal fuerte)"}; Favorable desde +1,5 y Desfavorable desde −1.`);
  return { hz: out, sen };
}
function contradiccionesHz(F, C) {
  /* segunda cuenta, independiente de conclusionHz: cada lectura y cada cifra contra su dato */
  const bad = [], txt = (h) => h.replace(/<[^>]+>/g, ""), H = Object.fromEntries(C.hz.map((x) => [x.id, x]));
  const e = F.ev;
  if (e.fecha && e.dias >= 0 && e.dias <= 30) {
    const want = e.mov == null ? "sin dato de opciones" : e.mov / (e.hab || NaN) >= 1.2 ? "alto" : e.mov / (e.hab || NaN) <= 0.8 ? "bajo" : !e.hab && e.mov >= 8 ? "alto" : "normal";
    if (H.res.l !== want) bad.push(`evento: lectura «${H.res.l}» y los datos dan «${want}»`);
    if (e.mov != null && !txt(H.res.f).includes(`± ${nf(e.mov, 1)} %`)) bad.push("evento: el movimiento de las opciones no está en la frase");
  } else if (H.res.l !== "sin evento") bad.push("evento: lectura sin resultados en 30 días");
  if (F.sop != null && !txt(H.res.f).includes(nf(F.sop, 2))) bad.push("evento: falta el soporte");
  if (F.res != null && !txt(H.res.f).includes(nf(F.res, 2))) bad.push("evento: falta la resistencia");
  let s = 0, n = 0;
  if (F.nos12) { n++; s += F.nos12.up >= 15 ? 1 : F.nos12.up <= -15 ? -1 : 0; if (!txt(H["12m"].f).includes(`${sgn(F.nos12.up, 0)} %`)) bad.push("12 meses: falta nuestro valor"); }
  if (F.obj) { n++; s += F.obj.up >= 10 ? 1 : F.obj.up <= 0 ? -1 : 0; if (!txt(H["12m"].f).includes(`${sgn(F.obj.up, 0)} %`)) bad.push("12 meses: falta el objetivo"); }
  if (F.semanal) { n++; s += F.semanal === "alcista" ? 1 : F.semanal === "bajista" ? -1 : 0; }
  const w12 = !n ? "sin datos" : s >= 2 ? "a favor" : s <= -2 ? "en contra" : "mixta";
  if (H["12m"].l !== w12) bad.push(`12 meses: lectura «${H["12m"].l}» y los puntos dan «${w12}» (${s})`);
  const L = F.largo;
  if (L && (L.g != null || L.above || L.below)) {
    const p = L.g != null && (L.gm ?? L.h) != null ? L.g - (L.gm ?? L.h) : null;
    const c = L.above || F.bal === "Rompe" || (p != null && p >= 2), f = !c && F.bal === "Aguanta" && (L.below || (p != null && p <= -2));
    const wl = c ? "en contra" : f ? "a favor" : "mixta";
    if (H.largo.l !== wl) bad.push(`largo plazo: lectura «${H.largo.l}» y los datos dan «${wl}»`);
    if (L.g != null && !L.above && !L.below && !txt(H.largo.f).includes(`${sgn(L.g, 1)} %`)) bad.push("largo plazo: falta el crecimiento que pide el precio");
  } else if (H.largo.l !== "sin datos") bad.push("largo plazo: lectura sin escenarios");
  const st = txt(C.sen.join(" "));
  if (F.us && F.insOk && !F.ins && !st.includes("ninguna compra ni venta")) bad.push("directivos: sin operaciones y la frase dice otra cosa");
  if (st.includes("ninguna compra ni venta") && (!F.insOk || F.ins?.nc || F.ins?.nv)) bad.push("directivos: dice «ninguna» sin datos cargados o con operaciones");
  if (F.ins?.nv && F.ins.v > 0 && !st.includes(`el ${nf((100 * F.ins.vp) / F.ins.v, 0)} % programadas`)) bad.push("directivos: el % programado no cuadra");
  if (F.ins?.nc && !st.includes(`${F.ins.nc} ${F.ins.nc === 1 ? "compra" : "compras"}`)) bad.push("directivos: el número de compras no cuadra");
  if (F.sm?.p != null && !st.includes(`percentil ${Math.round(F.sm.p)}`)) bad.push("smart money: el percentil no cuadra");
  if (F.vd) {
    const wl = F.vd.score >= 1.5 ? "Favorable" : F.vd.score <= -1 ? "Desfavorable" : "Vigilar";
    if (wl !== F.vd.label) bad.push(`etiqueta: «${F.vd.label}» con suma ${F.vd.score}`);
  }
  return bad;
}
/* ---------- 25 · Motor de decisión (acciones) · reglas en claude/decision-f25-reglas.md ----------
   La primera regla que se cumple decide. Sin ventaja demostrada; no es asesoramiento. */
const DEC = { viejos: ["No operar", "datos viejos", "nu"], evento: ["No operar", "resultados inminentes", "te"], compra: ["Comprar por reglas", "condiciones cumplidas", "ok"], ruptura: ["Condicionada", "esperar la ruptura", "te"], nada: ["No operar", "sin niveles útiles", "nu"] };
function motorDecision(F, C, T) {
  const u = F.cur ? " " + F.cur : "", l12 = (C?.hz || []).find((x) => x.id === "12m")?.l;
  let k;
  if (F.edadP == null || F.edadP > 5) k = "viejos";
  else if (F.ev.fecha && F.ev.dias != null && F.ev.dias >= 0 && F.ev.dias <= 5) k = "evento";
  else if (F.diaria === "alcista" && F.semanal !== "bajista" && F.rr != null && F.rr >= 3 && l12 !== "en contra") k = "compra";
  else if (F.res != null) k = "ruptura";
  else k = "nada";
  const contra = F.diaria === "bajista" && F.semanal === "bajista";
  const why = {
    viejos: `el último cierre (${F.fechaP ? fmtDate(F.fechaP) : "sin fecha"}) tiene más de 5 días.`,
    evento: `publica resultados el ${fmtDate(F.ev.fecha)} (en ${F.ev.dias} días): el salto puede saltarse cualquier protección.`,
    compra: `tendencia diaria alcista, semanal ${F.semanal || "sin dato"}, recompensa/riesgo ${nf(F.rr, 1)} : 1 (≥ 3 : 1) y 12 meses «${l12 || "sin datos"}».`,
    ruptura: `${contra ? "tendencia bajista en diario y semanal: comprar ahora iría contra ella" : F.diaria !== "alcista" ? `tendencia diaria ${F.diaria || "sin dato"}` : F.rr == null ? "sin plan de recompensa/riesgo" : F.rr < 3 ? `recompensa/riesgo ${nf(F.rr, 1)} : 1, por debajo del 3 : 1` : `12 meses «${l12}»`}. Se estudia la compra solo tras un cierre sobre ${nf(F.rompe, 2)}${u} o dos cierres sobre ${nf(F.res, 2)}.`,
    nada: "sin resistencia en 12 meses no hay objetivo para medir la recompensa.",
  }[k];
  const tengo = F.ultMin == null ? "Sin último mínimo de reacción: sin regla de salida técnica."
    : F.P < F.ultMin ? `Si la tienes: el cierre (${nf(F.P, 2)}) está por debajo del último mínimo de reacción (${nf(F.ultMin, 2)}): la regla de Murphy da la tendencia por girada, salir o reducir.`
    : `Si la tienes: mantener mientras no cierre por debajo de ${nf(F.ultMin, 2)}${u} (último mínimo de reacción).`;
  const alt = [
    ["Comprar ahora", F.rr != null ? `recompensa/riesgo ${nf(F.rr, 1)} : 1${F.stop != null ? ` · protección ${nf(F.stop, 2)}` : ""}${F.res != null ? ` · objetivo ${nf(F.res, 2)}` : ""}` : "sin plan medible", k === "compra" ? "Elegida" : "Descartada"],
    ["Comprar en la ruptura", F.res != null ? `cierre > ${nf(F.rompe, 2)} o 2 cierres > ${nf(F.res, 2)}; recalcular el plan` : "sin resistencia en 12 meses", k === "ruptura" ? "Elegida" : F.res != null ? "Condicionada" : "No aplica"],
    (() => { const M = F._nat; if (!M || !M.est) return ["Opciones sobre resultados", M?.motivo || "cadena fiable a 30 días o menos de resultados", M?.noUS ? "No disponible" : "Pendiente"];
      return ["Opciones sobre resultados", `${M.est} (${M.dir}, volatilidad ${M.vol}, ${nf(M.k, 2)} veces lo habitual): ${M.det}; ${M.riesgo}. Sin ventaja demostrada`, M.est === "No operar" ? "No aplica" : "Alternativa"]; })(),
    ["Vender en corto", "cuenta de efectivo: no permite cortos", "No disponible"],
    ["No operar", "0 de riesgo nuevo", ["viejos", "evento", "nada"].includes(k) ? "Elegida" : "Alternativa"],
  ];
  const cal = [];
  if (F.res != null) cal.push(["Cada cierre", `precio frente a ${nf(F.res, 2)} / ${nf(F.rompe, 2)}`, `cierre > ${nf(F.rompe, 2)} o 2 cierres > ${nf(F.res, 2)}`, "recalcular el plan de compra", "pos"]);
  if (F.ultMin != null) cal.push(["Cada cierre", `precio frente a ${nf(F.ultMin, 2)}`, `cierre < ${nf(F.ultMin, 2)}`, "tendencia girada: cancelar el escenario alcista; salir si se tiene", "neg"]);
  if (F.ev.fecha && F.ev.dias != null && F.ev.dias >= 0) {
    const ini = new Date(new Date(F.ev.fecha + "T00:00:00Z").getTime() - 30 * 864e5).toISOString().slice(0, 10);
    if (F.ev.dias > 30 && F.opcUS !== false) cal.push([fmtDate(ini), "primera lectura de opciones", "movimiento ≥ 1,2 / ≤ 0,8 veces el habitual", "riesgo del evento alto / bajo", "warn"]);
    cal.push([fmtDate(F.ev.fecha), "resultados: margen, guía y reacción", `reacción mayor que ${F.ev.hab ? `± ${nf(F.ev.hab, 1)} %` : "lo habitual"}`, "revisar la tesis y el tamaño", "warn"]);
  }
  return { k, t: DEC[k][0], sub: DEC[k][1], cls: DEC[k][2], why, tengo, alt, cal, contra, T: ["compra", "ruptura"].includes(k) ? T : null };
}
function contradiccionesDec(F, C, D) {
  /* segunda cuenta independiente de la decisión */
  const l12 = (C?.hz || []).find((x) => x.id === "12m")?.l, bad = [];
  const want = F.edadP == null || F.edadP > 5 ? "viejos" : F.ev.fecha && F.ev.dias >= 0 && F.ev.dias <= 5 ? "evento"
    : F.diaria === "alcista" && F.semanal !== "bajista" && F.rr >= 3 && l12 !== "en contra" ? "compra" : F.res != null ? "ruptura" : "nada";
  if (D.k !== want) bad.push(`decisión «${D.k}» y las reglas dan «${want}»`);
  const el = D.alt.filter((x) => x[2] === "Elegida").map((x) => x[0]);
  const wantAlt = want === "compra" ? "Comprar ahora" : want === "ruptura" ? "Comprar en la ruptura" : "No operar";
  if (el.length !== 1 || el[0] !== wantAlt) bad.push(`alternativa elegida ${el.join("/")} frente a ${wantAlt}`);
  if (F.ultMin != null && F.P < F.ultMin && !/salir o reducir/.test(D.tengo)) bad.push("cierre bajo el último mínimo y no dice salir");
  return bad;
}
/* ---------- 26 · Mapa de Natenberg (ap. D, fig. D-1, p. 454) · reglas en claude/natenberg-f26-reglas.md ----------
   Volatilidad: lo que pagan las opciones frente a su movimiento habitual (nuestra previsión, p. 453). Dirección: Murphy.
   Solo estructuras de riesgo definido; vender el subyacente no es posible en una cuenta de efectivo. */
const NAT = { "bajista|baja": "Vertical bajista a débito", "bajista|moderada": "No operar", "bajista|alta": "Vertical bajista a crédito", "neutral|baja": "Comprar straddle", "neutral|moderada": "No operar", "neutral|alta": "Comprar mariposa en el dinero", "alcista|baja": "Vertical alcista a débito", "alcista|moderada": "Solo la acción", "alcista|alta": "Vertical alcista a crédito" };
function mapaNatenberg(F, o) {
  const dir = F.diaria === "alcista" && F.semanal !== "bajista" ? "alcista" : F.diaria === "bajista" && F.semanal !== "alcista" ? "bajista" : "neutral";
  /* fase 28: el módulo de opciones solo lee valores de EE. UU.; fuera no se promete una lectura que nunca llegará (SAN.MC, 27-dic) */
  if (F.opcUS === false) return { dir, vol: null, est: null, noUS: true, motivo: "sin opciones en el screener: la cadena solo se lee para valores de EE. UU." };
  if (!o || !o.fiable || F.ev.mov == null) return { dir, vol: null, est: null, motivo: "sin cadena de opciones fiable (se lee con resultados a 30 días o menos, solo EE. UU.)" };
  if (!F.ev.hab) return { dir, vol: null, est: null, motivo: `sin previsión: solo ${F.ev.nReac || 0} reacciones previas (hacen falta 4)` };
  const k = F.ev.mov / F.ev.hab, vol = k >= 1.2 ? "alta" : k <= 0.8 ? "baja" : "moderada";
  const P = o.precio || F.P, K = o.strike ?? (o.interp ? (o.interp.k_lo + o.interp.k_hi) / 2 : P), m = F.ev.mov / 100;
  const up = nf(P * (1 + m), 2), dn = nf(P * (1 - m), 2), atm = nf(K, 2);
  const det = {
    "bajista|baja": [`comprar put ${atm}, vender put cerca de ${dn}`, "pérdida máxima: lo pagado"],
    "bajista|moderada": ["vender el subyacente no es posible en una cuenta de efectivo", "—"],
    "bajista|alta": [`vender call ${atm}, comprar call cerca de ${up}`, "pérdida máxima: la anchura menos el crédito"],
    "neutral|baja": [`comprar call y put ${atm}`, "pérdida máxima: lo pagado"],
    "neutral|moderada": ["sin opinión sobre la volatilidad ni la dirección («irse de vacaciones»)", "—"],
    "neutral|alta": [`comprar ${dn}, vender 2 × ${atm}, comprar ${up} (calls o puts); equivale a vender una iron butterfly (ap. E)`, "pérdida máxima: lo pagado"],
    "alcista|baja": [`comprar call ${atm}, vender call cerca de ${up}`, "pérdida máxima: lo pagado"],
    "alcista|moderada": ["comprar la acción con su plan de la fase 25", "la del plan"],
    "alcista|alta": [`vender put ${atm}, comprar put cerca de ${dn}`, "pérdida máxima: la anchura menos el crédito"],
  }[`${dir}|${vol}`];
  return { dir, vol, k, est: NAT[`${dir}|${vol}`], det: det[0], riesgo: det[1], venc: o.venc || null };
}
function contradiccionesNat(F, M) {
  const bad = [];
  const dir = F.diaria === "alcista" && F.semanal !== "bajista" ? "alcista" : F.diaria === "bajista" && F.semanal !== "alcista" ? "bajista" : "neutral";
  if (M.dir !== dir) bad.push(`dirección «${M.dir}» y Murphy da «${dir}»`);
  if (M.vol != null) {
    const r = F.ev.mov / F.ev.hab, v = r >= 1.2 ? "alta" : r <= 0.8 ? "baja" : "moderada";
    if (M.vol !== v) bad.push(`volatilidad «${M.vol}» y la razón ${r.toFixed(2)} da «${v}»`);
    if (M.est !== NAT[`${dir}|${v}`]) bad.push(`estrategia «${M.est}» fuera de su celda`);
  }
  return bad;
}
function htmlNat(M, ex) {
  const cel = (d, v) => { const on = M.dir === d && M.vol === v; return `<td class="${on ? "nat-on" : ""}">${NAT[`${d}|${v}`]}${on ? " ◀" : ""}</td>`; };
  const exTxt = !ex ? "examen sin datos todavía" : ex.aprueba ? `examen aprobado: ${ex.operados} eventos, media ${sgn(ex.media, 2)} % por evento (t ${nf(ex.t, 2)})` : `sin ventaja demostrada: ${ex.operados} eventos operados de los ${ex.eventos} con resultado (hacen falta 30, media positiva y t ≥ 2)${ex.operados ? `; media ${sgn(ex.media, 2)} %` : ""}`;
  return `<div class="apu-s" style="margin-top:8px">Mapa de Natenberg · dirección × volatilidad (ap. D, p. 454), solo riesgo definido</div><div class="rsk-scroll"><table class="ft inf-t nat-t"><thead><tr><th></th><th>Baja</th><th>Moderada</th><th>Alta</th></tr></thead><tbody>
    ${["bajista", "neutral", "alcista"].map((d) => `<tr><td><b>${d}</b></td>${cel(d, "baja")}${cel(d, "moderada")}${cel(d, "alta")}</tr>`).join("")}</tbody></table></div>
    <div class="hint">Volatilidad = lo que pagan las opciones frente a su movimiento habitual tras resultados (alta desde 1,2 veces, baja hasta 0,8). Dirección = tendencia de Murphy. Fuera del mapa: ventas sin cobertura y estructuras de riesgo abierto. Eje de volatilidad: ${exTxt}. El de dirección no se examina (necesitaría la cadena completa).</div>`;
}
function htmlDec(D, cur, M = null, EX = null) {
  const pill = { Elegida: "ok", Descartada: "ko", Condicionada: "te", Pendiente: "te", "No disponible": "nu", "No aplica": "nu", Alternativa: "nu" };
  return `<div class="dec-h"><span class="ui-pill ${D.cls}">${esc(D.t)}</span> <span class="hint">${esc(D.sub)}</span></div>
    ${lecP(`${LB(D.t + ":", D.cls === "ok" ? "pos" : D.cls === "te" ? "warn" : "")} ${D.why} ${D.tengo}${D.T ? ` Tamaño máximo por riesgo: ${LB(`${nf(D.T.p * 100, 1)} %`)} de la cartera.` : ""} Reglas fijas, sin ventaja demostrada.`)}
    ${lecDet(`<div class="rsk-scroll"><table class="ft inf-t"><thead><tr><th>Alternativa</th><th>Qué haría falta</th><th>Decisión</th></tr></thead><tbody>${D.alt.map(([a, b, c]) => `<tr><td>${a}</td><td>${b}</td><td><span class="ui-pill ${pill[c] || "nu"}">${c}</span></td></tr>`).join("")}</tbody></table></div>
      ${D.cal.length ? `<div class="apu-s" style="margin-top:8px">Calendario de vigilancia</div><div class="rsk-scroll"><table class="ft inf-t"><thead><tr><th>Cuándo</th><th>Qué mirar</th><th>Si pasa…</th><th>…entonces</th></tr></thead><tbody>${D.cal.map(([a, b, c, d, k]) => `<tr><td>${a}</td><td>${b}</td><td>${c}</td><td class="${k}"><b>→ ${d}</b></td></tr>`).join("")}</tbody></table></div>` : ""}
      ${M ? htmlNat(M, EX) : ""}
      <div class="hint">Primera regla que se cumple: datos de más de 5 días → no operar; resultados en 5 días o menos → no operar; tendencia diaria alcista, semanal no bajista, recompensa/riesgo ≥ 3 : 1 y 12 meses no «en contra» → comprar por reglas; si hay resistencia → esperar la ruptura; si no → no operar. Murphy, caps. 4 y 16. Claude no ejecuta operaciones.</div>`, "Ver alternativas y calendario de vigilancia")}`;
}
function htmlHz(C) {
  /* lectura, no tabla de datos (fase 19: las tablas van plegadas) */
  return `<div class="hz-l">${C.hz.map((x) => `<div class="hz-r" data-hz="${x.id}"><b class="hz-t">${x.t}</b><span><span class="ui-pill ${x.l === "a favor" || x.l === "bajo" ? "ok" : x.l === "en contra" || x.l === "alto" ? "ko" : x.l === "mixta" || x.l === "normal" ? "te" : "nu"}">${esc(x.l)}</span></span><span class="hz-f">${x.f}</span></div>`).join("")}</div>
    ${lecDet(`<ul class="inf-ul">${C.sen.map((x) => `<li>${x}</li>`).join("")}</ul><div class="hint">12 meses: +1 / −1 por nuestro valor (±15 %), el objetivo fiable de los analistas (+10 % / 0 %) y la tendencia semanal de Murphy; a favor desde +2, en contra desde −2. Largo plazo: a favor si el precio pide al menos 2 puntos menos de crecimiento que su historia y el balance aguanta; en contra si pide 2 más o el balance rompe. Hasta resultados: riesgo del evento por lo que pagan las opciones frente a su movimiento habitual (alto desde 1,2 veces). Lecturas por reglas, sin ventaja demostrada; no es asesoramiento.</div>`, "Ver directivos, smart money, de dónde sale la etiqueta y las reglas")}`;
}
const HZ = { F: null };
function pintaHz() {
  const el = document.getElementById("fhz"); if (!el || !HZ.F) return;
  const C = conclusionHz(HZ.F); el.innerHTML = htmlHz(C); el._C = C;
  HZ.F._nat = mapaNatenberg(HZ.F, HZ.I?.ev?.opc);   /* 26 */
  const ed = document.getElementById("fdec"); if (ed) ed.innerHTML = htmlDec(motorDecision(HZ.F, C, HZ.T), HZ.F.cur, HZ.F._nat, HZ.EX);   /* 25 */
}
/* entradas de la conclusión de un valor sin abrir su ficha (comprobación de pantalla por todo el universo) */
function entradasHz(r, d, m, o) {
  const c = ctxDe(r, d || {}), b = baseInforme(c), cur = esc(r.moneda === "GBp" ? "p" : r.moneda || "");
  return { r, E: window.SCRTesis?.escenarios?.(r, d || {}), mur: d?.murphy || null, B: b.B, m: m || null,
    ev: { fecha: o?.fiable ? o.fecha_res : r.resultados || null, opc: o?.fiable ? o : null, nReac: 0, habitual: null },
    ins: window.SCRSmart?.ins?.()?.por_valor?.[r.sym] || null, insOk: !!window.SCRSmart?.ins?.(), sm: { p: window.SCRFactors?.(r.sym)?.smart ?? null, n: r.n_smart ?? 0, cong: r.n_cong ?? 0 }, VD: b.VD, cur };
}
window.SCRCrecVentas = crecVentas;
window.SCRConclusion = { HZ, crecVentas, qLabel, hechosHz, conclusionHz, contradiccionesHz, motorDecision, contradiccionesDec, mapaNatenberg, contradiccionesNat, entradasHz, reacciones: (d) => reacciones(d), mediana: (a) => mediana(a) };
/* Resumen del bloque 1: una cláusula corta por bloque; mercado y evento se completan al cargar (#flec-mkt, #flec-evt) */
function lecResValor(E, cur) {
  if (!E || E.na) return "sin valoración por flujo de caja";
  const b = E.S[1];
  if (!(b.px > 0)) return `valoración por flujo de caja ${LB("negativa", "neg")} (el método mide mal este valor)`;
  return `según sus cuentas vale ${LB(`${nf(b.px, 2)} ${cur} hoy (${sgn(b.up, 0)} %)`, b.up >= 15 ? "pos" : b.up <= -15 ? "neg" : "")}`;
}
function lecResMercado(m, nos12, P0 = null) {
  const o = m?.obj || {}, P = P0 || m?.precio_ref;
  if (!m || o.media == null || !o.usable || !P) return "";
  const ua = (o.media / P - 1) * 100;
  return nos12 > 0 ? `; los analistas ven ${LB(o.media > nos12 ? "más" : "menos")} recorrido que nosotros (objetivo ${LB(`${sgn(ua, 0)} %`, ua >= 0 ? "pos" : "neg")} a 12 meses)` : `; objetivo de los analistas ${LB(`${sgn(ua, 0)} %`, ua >= 0 ? "pos" : "neg")} a 12 meses`;
}
function lecResEvento(x) {
  if (!x.fecha) return "";
  const k = x.opc?.fiable && x.nReac >= 4 && x.habitual ? x.opc.mov / x.habitual : null;
  return `; publica el ${LB(fmtDate(x.fecha))}${x.opc?.fiable ? ` y las opciones pagan ${LB(`± ${nf(x.opc.mov, 1)} %`)}${k == null ? "" : k >= 1.2 ? " (más de lo habitual)" : k <= 0.8 ? " (menos de lo habitual)" : " (lo habitual)"}` : ""}`;
}
function lecResumen(x) {
  /* x: { label, cls, valor, w, B, T, tec } */
  const riesgo = [x.w && x.w.v != null ? `peor escenario ${LB(`${sgn(x.w.v, 0)} %`, x.w.ver === "Rompe" ? "neg" : x.w.ver === "Tensión" ? "warn" : "")}` : "", x.B?.ver ? `balance que ${LB(x.B.ver === "Aguanta" ? "aguanta" : x.B.ver === "Tensión" ? "entra en tensión" : "rompe", x.B.ver === "Aguanta" ? "pos" : x.B.ver === "Tensión" ? "warn" : "neg")}` : "", x.T ? `tamaño máximo ${LB(`${nf(x.T.p * 100, 1)} %`)}` : ""].filter(Boolean).join(", ");
  const tv = x.tec ? `técnico ${LB(x.tec.toLowerCase(), x.tec === "Alcista" ? "pos" : x.tec === "Bajista" ? "neg" : "")}` : "";
  return `${LB(x.label + ".", x.cls)} ${x.valor.charAt(0).toUpperCase() + x.valor.slice(1)}<span id="flec-mkt"></span><span id="flec-evt"></span>.${riesgo ? ` En riesgo, ${riesgo}.` : ""}${tv ? ` ${tv.charAt(0).toUpperCase() + tv.slice(1)}.` : ""}`;
}

/* 24 · reglas de la valoración en una frase (Evidencia y bloque 6) */
const baseTxt = (E) => { const s = E.base?.src || "último ejercicio"; return (/^año en curso/.test(s) ? "las ventas del año en curso según el consenso" : /^últimos 12/.test(s) ? `las ventas de los últimos 12 meses (SEC, hasta el ${fmtDate(E.base.fin)})` : `las ventas del ${s}`); };
function reglasValor(E, cur) {
  const big = (v) => (window.SCRFmt?.big ? window.SCRFmt.big(v, E.moneda) : `${nf(v / 1e6, 0)} M`);
  const ventas = E.cons?.g1 != null
    ? `año 1 al ${sgn(E.cons.g1, 1)} % (consenso de ${E.cons.n1} analistas), convergiendo en línea recta hasta el ritmo de su historia (${sgn(E.gBase, 1)} %) en el año 5`
    : `5 años al ritmo de su historia (${sgn(E.gBase, 1)} %)`;
  const marg = E.estable
    ? `el actual, ${nf(E.mAct, 1)} % (${esc(E.mActSrc)}), porque es estable: el actual y los dos últimos ejercicios (el último, ${nf(E.mUlt, 1)} %) están a menos de un 25 % de su media`
    : `la media entre el actual, ${nf(E.mAct, 1)} % (${esc(E.mActSrc)}), y la mediana de 5 años, ${nf(E.mMed, 1)} %: ${nf(E.mBase, 1)} %`;
  return `Año base: ${baseTxt(E)}, ${big(E.base?.v)}. Ventas: ${ventas}; luego, hacia el ${nf(E.gt, 1)} % en los años 6-10. Ritmo de su historia = media entre su crecimiento compuesto (${sgn(E.cg, 1)} %, ${esc(E.desde)}-${esc(E.hasta)}) y el del último ejercicio (${E.last == null ? "sin dato" : sgn(E.last, 1) + " %"}), entre −5 % y 25 %; bajista y alcista, el mismo camino ∓ ${nf(E.sig, 1)} puntos. Margen de caja libre (operativo − inversión − pagos en acciones): ${marg}.${/SEC/.test(E.mActSrc || "") ? " La inversión y los pagos en acciones de los 12 meses se estiman con su peso del último ejercicio: los 10-Q estructurados no dan la inversión trimestral." : ""}${E.ciclico ? " Aviso: valor cíclico (sus ventas han caído un 10 % o más algún año y subido un 15 % o más otro): su historia mide el ciclo y el valor depende de en qué punto esté." : ""}`;
}
function puenteValor(E, cur) {
  const P = E.puente; if (!P) return "";
  const f = (v) => `<td class="num ${v > 0 ? "pos" : v < 0 ? "neg" : ""}">${sgn(v, 2)}</td>`;
  return `<div class="apu-s" style="margin-top:6px">Del método anterior al de hoy (${cur} por acción)</div><table class="ft inf-t"><tbody>
    <tr><td>Método anterior (último ejercicio, mediana de 5 años, sin consenso)</td><td class="num">${nf(P.anterior, 2)}</td></tr>
    <tr><td>+ año base: ${baseTxt(E)}</td>${f(P.base)}</tr>
    <tr><td>+ margen: ${E.estable ? "el actual (estable)" : "media del actual y la mediana"}</td>${f(P.margen)}</tr>
    <tr><td>+ crecimiento del consenso en los primeros años</td>${f(P.consenso)}</tr>
    <tr class="b"><td><b>Escenario base de hoy</b></td><td class="num"><b>${nf(P.hoy, 2)}</b></td></tr></tbody></table>`;
}
/* Fase 20 · método reproducible: WACC con su composición, pagos en acciones, sensibilidad y aviso de adquisición */
function metodoValor(E, cur) {
  const W = E.wacc, b = E.S[1];
  const wtxt = W ? `<table class="ft inf-t"><tbody>
      <tr><td>Coste del capital propio</td><td class="num">${nf(W.ke, 2)} %</td><td class="hint">${esc(E.rf?.src || "bono a 10 años")} ${nf(W.rf, 2)} % + beta ${nf(W.beta, 2)} × 5 %</td></tr>
      <tr><td>Coste de la deuda</td><td class="num">${nf(W.kd, 2)} %</td><td class="hint">${esc(W.kd_src)}; tras impuesto del ${nf(W.t, 0)} %: ${nf(W.kd * (1 - W.t / 100), 2)} %</td></tr>
      <tr><td>Pesos (valor de mercado)</td><td class="num">${nf(W.wE * 100, 0)} / ${nf(W.wD * 100, 0)}</td><td class="hint">capitalización / deuda bruta</td></tr>
      <tr><td><b>Coste medio del capital (WACC)</b></td><td class="num"><b>${nf(W.wacc, 2)} %</b></td><td class="hint">acotado entre 6 % y 14 %${Math.abs(W.wacc - E.k) > 1e-6 ? ` · en esta vista se usa ${nf(E.k, 2)} %` : ""}</td></tr></tbody></table>` : "";
  const sb = E.sbc ? `Pagos en acciones: mediana del ${nf(E.sbc.pct, 1)} % de las ventas (${E.sbc.n} ejercicios de la SEC), restados del flujo como gasto; sin restarlos, el escenario base valdría ${nf(E.sbc.px_sin, 2)} ${cur} en vez de ${nf(b.px, 2)}. No se cuenta además la dilución.` : "Sin dato de pagos en acciones en la fuente (fuera de EE. UU. o sin la etiqueta en la SEC): no se restan.";
  const sens = E.sens ? `<table class="ft inf-t"><thead><tr><th>Tasa / margen</th><th class="num">×0,8 (${nf(E.mBase * 0.8, 1)} %)</th><th class="num">${nf(E.mBase, 1)} %</th><th class="num">×1,2 (${nf(E.mBase * 1.2, 1)} %)</th></tr></thead><tbody>
      ${E.sens.map((fila, i) => `<tr${i === 1 ? ' class="b"' : ""}><td>${nf(E.k + (i - 1), 1)} %</td>${fila.map((v) => `<td class="num">${v > 0 ? nf(v, 2) : "neg."}</td>`).join("")}</tr>`).join("")}</tbody></table>` : "";
  const tope = E.tope ? `<div class="hint">Su historia daría un ritmo del ${sgn(E.tope.sin, 1)} %, que el modelo ${E.tope.sin > 25 ? "acota al 25 %" : "usa tal cual"}; con un tope del 15 % el escenario base valdría ${nf(E.tope.px15, 2)} ${cur}.</div>` : "";
  const adq = E.adq?.length ? `<div class="hint warn">⚠ Ventas +40 % o más en ${E.adq.join(", ")}: posible adquisición. El ritmo base sale de esa historia y puede estar inflado.</div>` : "";
  return `${wtxt}<div class="hint">${sb}</div>${adq}${tope}<div class="apu-s" style="margin-top:6px">Sensibilidad del escenario base (${cur} por acción)</div>${sens}
    <div class="hint">Método: flujo de caja libre de 10 años más la perpetuidad, descontado al ${nf(E.k, 2)} %, menos la deuda neta, entre las acciones actuales. ${reglasValor(E, cur)} El valor a 12 meses del bloque 3 es el de hoy × (1 + ${nf(E.k, 2)} %). Cuentas: ${esc(E.src)}.</div>${puenteValor(E, cur)}`;
}
/* ---------- Fase 6 · tamaño de posición (regla de riesgo; «claude/riesgo-f6-reglas.md») ---------- */
function tamano(r, worst, h3) {
  const vol = r.vol3m != null && r.vol3m > 0 ? r.vol3m / 100 : null, w = worst != null && worst < 0 ? -worst / 100 : null;
  if (vol == null && w == null) return null;
  const pv = vol != null ? 0.02 / vol : Infinity, ps = w != null ? 0.03 / w : Infinity;
  let p = Math.min(pv, ps), lim = pv <= ps ? "volatilidad" : "stress test";
  p = Math.max(0.01, Math.min(0.10, p));
  if (p === 0.10) lim = "tope del 10 %";
  if (p === 0.01) lim = "mínimo del 1 %";
  const alerta = h3?.validado && /alerta/i.test(h3.regimen || "");
  if (alerta) p /= 2;
  return { p, lim, vol, w, alerta };
}
window.SCRTamano = tamano;
function boxTamano(r, o) {
  const ws = o.rows ? o.rows.filter((x) => x.v != null).sort((a, b) => a.v - b.v)[0] : null;
  const T = tamano(r, ws?.v ?? null, o.h3);
  if (!T) return box("Tamaño de posición", `<div class="hint">Sin volatilidad ni stress test para este valor: no se sugiere tamaño.</div>`);
  const cap = +H.store.get("capital_ref", 10000) || 10000;
  return box("Tamaño de posición", `<div class="tp-n"><b class="num">${nf(T.p * 100, 1)} %</b> <span class="hint">· ${nf(cap * T.p, 0)} € de una cartera de</span>
      <label class="tp-cap"><input type="number" min="500" step="500" value="${cap}" data-capref="1" aria-label="Capital de referencia en euros"> €</label></div>
    <div class="hint">Límite: ${esc(T.lim)}${T.vol != null ? ` · volatilidad ${nf(T.vol * 100, 0)} % (2 % / vol. = ${nf(Math.min(0.02 / T.vol, 1) * 100, 1)} %)` : ""}${T.w != null ? ` · peor stress test ${sgn(-T.w * 100, 0)} % (3 % / pérdida = ${nf(Math.min(0.03 / T.w, 1) * 100, 1)} %)` : ""}${T.alerta ? " · su bolsa en alerta: la mitad" : ""}.</div>
    <div class="hint">Regla de control del riesgo, no recomendación: con este peso, en su peor escenario histórico la posición restaría como mucho un 3 % de la cartera.</div>`, "regla fija · fase 6");
}
/* ---------- Fase 4 · pestaña Decisión: conclusión, precio frente a escenarios, 8 criterios, fortalezas y riesgos ---------- */
const SEM = { bien: ["BIEN", "pos"], neutro: ["NEUTRO", "hint"], ojo: ["OJO", "warn"], mal: ["MAL", "neg"], sd: ["S. D.", "hint"] };
function peorQ(items, g) {
  const xs = items.filter((x) => x.g === g && x.s !== "na");
  if (!xs.length) return null;
  const k = xs.some((x) => x.s === "bad") ? "mal" : xs.some((x) => x.s === "warn") ? "ojo" : "bien";
  const x = xs.find((y) => y.s === (k === "mal" ? "bad" : k === "ojo" ? "warn" : "ok")) || xs[0];
  return [k, `${x.t.replace(/ \(.*\)$/, "")}: ${(x.sv || x.v).replace(/<[^>]+>/g, "")}`];
}
function criterios(c, o) {
  const { r } = c, { items } = quality(c), out = [];
  const add = (t, v) => out.push([t, ...(v || ["sd", "sin dato"])]);
  add("Calidad del beneficio", peorQ(items, "b"));
  const bq = peorQ(items, "s");
  const bs = o.B.ver === "Rompe" ? ["mal", "rompe con el beneficio −30 %"] : o.B.ver === "Tensión" ? ["ojo", "en tensión con el beneficio −30 %"] : null;
  add("Balance", bs && (!bq || bq[0] !== "mal") ? bs : bq || (o.B.ver === "Aguanta" ? ["bien", "aguanta el beneficio −30 %"] : null));
  add("Dilución", peorQ(items, "d"));
  const pv = r.per_vs_sector;
  add("Valoración frente a su sector", pv == null ? null : pv < -10 ? ["bien", `PER ${nf(-pv, 0)} % por debajo de su sector`] : pv > 30 ? ["mal", `PER ${nf(pv, 0)} % por encima de su sector`] : pv > 10 ? ["ojo", `PER ${nf(pv, 0)} % por encima de su sector`] : ["neutro", "PER en línea con su sector"]);
  const S3 = o.E && !o.E.na ? o.E.S : null;
  add("Precio frente a escenarios", !S3 || S3[1].up == null ? null : S3[2].up != null && S3[2].up < 0 ? ["mal", "por encima incluso del escenario alcista"] : S3[1].up >= 15 ? ["bien", `${sgn(S3[1].up, 0)} % hasta el escenario base`] : S3[1].up <= -15 ? ["ojo", `${sgn(S3[1].up, 0)} % frente al escenario base`] : ["neutro", `${sgn(S3[1].up, 0)} % frente al escenario base`]);
  const w = o.rows ? o.rows.filter((x) => x.v != null).sort((a, b) => a.v - b.v)[0] : null;
  add("Peor stress test", !w ? null : [w.ver === "Rompe" ? "mal" : w.ver === "Tensión" ? "ojo" : "bien", `${w.e.etiqueta || w.e.nombre}${w.q === 0.5 ? " (estimado: no cotizaba)" : ""}: ${sgn(w.v, 0)} % (su bolsa ${w.ref == null ? "—" : sgn(w.ref, 0) + " %"})`]);
  add("Riesgo de su bolsa (3 meses)", !o.h3 ? null : !o.h3.validado ? ["sd", `${o.h3.nombre}: sin modelo validado`] : [/alerta/i.test(o.h3.regimen) ? "mal" : /normal/i.test(o.h3.regimen) ? "bien" : "ojo", `${o.h3.nombre}: ${o.h3.regimen.toLowerCase()} (${nf(o.h3.p, 0)} % frente a ${nf(o.h3.base, 0)} % de media)`]);
  /* fase 28: un solo técnico en el informe. Con lectura de Murphy (la que usa la estrategia) manda ella; sin ella, el veredicto
     corto del screener (27-dic, TER: «neutral» en la lista y «bajista en diario y semanal» en la estrategia) */
  const mu = c.d?.murphy, rsiT = (x) => (x != null ? ` · RSI ${nf(x, 0)}` : "");
  if (mu?.diaria && mu?.semanal) add("Técnico", [mu.diaria === "alcista" && mu.semanal !== "bajista" ? "bien" : mu.diaria === "bajista" && mu.semanal === "bajista" ? "mal" : "neutro", `Murphy: diaria ${mu.diaria}, semanal ${mu.semanal}${rsiT(mu.rsi ?? r.rsi)}`]);
  else add("Técnico", !r.veredicto ? null : [r.veredicto === "Alcista" ? "bien" : r.veredicto === "Bajista" ? "mal" : "neutro", `${r.veredicto.toLowerCase()}${rsiT(r.rsi)}`]);
  return out;
}
function escenBar(E, r) {
  if (!E || E.na) return `<div class="hint">Sin escenarios para este valor (${esc(E?.na || "módulo no disponible")}).</div>`;
  const v = E.S.map((x) => x.px).filter((x) => x > 0), p = r.precio;
  if (!v.length || !p) return `<div class="hint">El escenario base sale negativo con estos supuestos.</div>`;
  const lo = Math.min(...v, p) * 0.9, hi = Math.max(...v, p) * 1.05, x = (z) => (((z - lo) / (hi - lo)) * 100).toFixed(1);
  const cur = esc(E.moneda === "GBp" ? "p" : E.moneda || "");
  let prev = -99, alt = 0;   /* etiquetas escalonadas cuando dos marcas quedan juntas */
  const mk = E.S.map((s) => { if (!(s.px > 0)) return ""; const xp = +x(s.px); alt = xp - prev < 14 ? alt + 1 : 0; prev = xp;
    return `<div class="eb-m ${s.t === "Base" ? "b" : ""}" style="left:${xp}%"><span style="bottom:${20 + alt * 15}px">${s.t} ${nf(s.px, 0)}</span></div>`; }).join("");
  const a = E.S[0].px > 0 ? x(E.S[0].px) : 0, b = E.S[2].px > 0 ? x(E.S[2].px) : 100;
  return `<div class="eb" role="img" aria-label="Precio ${nf(p, 2)} frente a escenarios bajista, base y alcista"><div class="eb-r"></div><div class="eb-s" style="left:${a}%;width:${(b - a).toFixed(1)}%"></div>${mk}<div class="eb-p" style="left:${x(p)}%"><span>Precio ${nf(p, 2)} ${cur}</span></div></div>
    <div class="hint">${E.gi?.g != null ? `El precio descuenta ventas a ${sgn(E.gi.g, 1)} % anual 5 años; su historia, ${sgn(E.cg, 1)} %.` : esc(window.SCRTesis.lecturaLargo(E))} Escenarios por reglas, no precio objetivo.</div>`;
}
function decision(c, o) {
  /* 15a (9-dic-2026): informe en el orden fijo de la hoja de ruta 4.0, cada dato una sola vez:
     1 Conclusión · 2 Próximo evento · 3 Mercado frente a nosotros · 5 Lista de comprobación · 6 Valoración · 7 Riesgo ·
     8 Señales de mercado · 9 Método. La 4 (Estrategia) llega con la fase 15c. El PDF imprime solo esta pestaña. */
  const { r } = c, cr = criterios(c, o), hoy = today();
  const filas = cr.map(([t, k, d]) => `<div class="dc-c"><b class="dc-s ${SEM[k][1]}">${SEM[k][0]}</b><div><div>${esc(t)}</div><div class="hint">${esc(d)}</div></div></div>`).join("");
  const n = (k) => cr.filter((x) => x[1] === k).length;
  const cur = esc(r.moneda === "GBp" ? "p" : r.moneda || "");
  const fd = r.fecha_precio && r.fecha_precio <= hoy ? r.fecha_precio : null;   /* nunca una fecha de datos posterior al informe */
  const neg = o.VD.label === "Desfavorable";
  window.SCRValorE = o.E && !o.E.na ? { sym: r.sym, E: o.E } : null;
  /* 22 · entradas de la conclusión por horizonte; evento y mercado se añaden al cargar (mountEvento, mountMercado) */
  const insD = window.SCRSmart?.ins?.();
  HZ.I = { r, E: o.E, mur: c.d?.murphy || null, B: o.B, m: null, ev: { fecha: r.resultados || null }, ins: insD?.por_valor?.[r.sym] || null, insOk: !!insD,
    sm: { p: window.SCRFactors?.(r.sym)?.smart ?? null, n: r.n_smart ?? 0, cong: r.n_cong ?? 0 }, VD: o.VD, cur };
  HZ.F = hechosHz(HZ.I);
  if (!insD) {   /* sin volver a pintar toda la ficha (borraría lo que ya cargaron evento y mercado): solo la conclusión */
    const I0 = HZ.I;
    fetch("data/insiders.json").then((x) => (x.ok ? x.json() : null)).catch(() => null).then((d) => {
      if (HZ.I !== I0) return;
      I0.ins = d?.por_valor?.[r.sym] || null; I0.insOk = !!d; I0.insErr = !d; HZ.F = hechosHz(I0); pintaHz();
    });
  }   /* 20: para descomponer la diferencia cuando lleguen los datos del mercado (no usar E aquí: se declara más abajo) */
  /* 19 · lectura rápida: peor escenario y tamaño para las frases de los bloques 1 y 7 */
  const wR = o.rows ? o.rows.filter((x) => x.v != null).sort((a, b) => a.v - b.v)[0] : null;
  const TR = tamano(r, wR?.v ?? null, o.h3);
  window.SCRPdf = { c, o, cr, TR, wR, E: o.E && !o.E.na ? o.E : null, cur: r.moneda === "GBp" ? "p" : r.moneda || "" };   /* 27: lo que usa el PDF */
  const fuerte = `<section class="fbox"><header><h2>3 fortalezas</h2></header><ul class="inf-ul">${o.favor.slice(0, 3).map(o.li).join("") || '<li class="hint">Sin argumentos con datos suficientes.</li>'}</ul></section>`;
  const debil = `<section class="fbox"><header><h2>3 riesgos</h2></header><ul class="inf-ul">${o.contra.slice(0, 3).map(o.li).join("") || '<li class="hint">Sin riesgos destacados con datos.</li>'}</ul></section>`;
  const blk = (num, title, body, right = "") => `<section class="fbox dc-b"><header><h2><span class="dc-n">${num}</span>${title}</h2>${right ? `<span class="fbox-r">${right}</span>` : ""}</header>${body}</section>`;
  /* 3 · mercado frente a nosotros: misma fecha (12 meses); la comparación completa llega con la fase 20 */
  const E = o.E && !o.E.na ? o.E : null, b = E?.S?.[1], b12 = b?.px > 0 && E.k != null ? b.px * (1 + E.k / 100) : null;
  const tgt = r.precio_objetivo > 0 ? r.precio_objetivo : null;
  const mkt = `<div class="apu-s" style="margin-top:10px">Nosotros frente al mercado</div><div class="rsk-scroll"><table class="ft inf-t mk-cmp"><thead><tr><th></th><th>Mercado</th><th>Nosotros</th></tr></thead><tbody>
      <tr><td>Valor a 12 meses</td><td id="fmkt-tgt">${tgt ? `Objetivo medio ${nf(tgt, 2)} ${cur} (<span class="${tgt >= r.precio ? "pos" : "neg"}">${sgn((tgt / r.precio - 1) * 100, 0)} %</span>)${r.n_analistas ? ` · ${r.n_analistas} analistas` : ""}` : "Sin objetivo publicado"}</td>
        <td>${b12 ? `${nf(b12, 2)} ${cur} (<span class="${b12 >= r.precio ? "pos" : "neg"}">${sgn((b12 / r.precio - 1) * 100, 0)} %</span>): escenario base de hoy (${nf(b.px, 2)}) llevado a 12 meses al ${nf(E.k, 1)} %` : "Sin escenario base"}</td></tr>
      <tr><td>Veces el beneficio</td><td>${r.per_fwd > 0 ? `Precio / beneficio previsto: ${nf(r.per_fwd, 1)}×` : "—"}</td><td>${r.per > 0 ? `Precio / beneficio pasado: ${nf(r.per, 1)}×` : "—"}</td></tr></tbody></table></div>
    <div class="hint">El objetivo de los analistas es un precio a 12 meses, normalmente un múltiplo del beneficio previsto «ajustado»; nuestro valor es un flujo de caja libre descontado al coste medio del capital, con los pagos en acciones restados como gasto (sin contar además la dilución). Arriba, la diferencia descompuesta en sus partes.</div>`;
  /* 8 · señales de mercado: técnico con los mismos precios que el gráfico; 21 · lectura de Murphy */
  const mur = c.d?.murphy ? { ...c.d.murphy, ref_nombre: !r.sym.includes(".") ? "el S&P 500" : r.region === "Europa" ? "el Euro Stoxx 50" : "su índice" } : null;
  const tec = `<table class="ft inf-t"><tbody>
      <tr><td>Técnico</td><td><b class="${r.veredicto === "Alcista" ? "pos" : r.veredicto === "Bajista" ? "neg" : ""}">${esc(r.veredicto || "—")}</b>${r.motivo_tec ? ` · <span class="hint">${esc(r.motivo_tec)}</span>` : ""}</td></tr>
      <tr><td>Medias</td><td>${r.sma50 ? `50 sesiones ${nf(r.sma50, 2)} · ` : ""}${r.sma200 ? `200 sesiones ${nf(r.sma200, 2)}` : "—"}${r.sobre_mm200 != null ? ` · precio <b>${r.sobre_mm200 === true ? "sobre" : "bajo"}</b> la de 200` : ""}</td></tr>
      <tr><td>RSI (14)</td><td>${r.rsi != null ? nf(r.rsi, 1) + (r.rsi > 70 ? " · sobrecompra" : r.rsi < 30 ? " · sobreventa" : " · neutral") : "—"}</td></tr>
      <tr><td>Rentabilidad</td><td>${[["1 mes", r.r1m], ["3 meses", r.r3m], ["1 año", r.r1a]].filter((x) => x[1] != null).map(([t, v]) => `${t} <span class="${v >= 0 ? "pos" : "neg"}">${sgn(v, 1)} %</span>`).join(" · ") || "—"}</td></tr></tbody></table>`;
  return `<div class="inf dc">
    <div class="inf-print">Informe del valor · ${esc(r.nombre || r.sym)} (${esc(r.sym)}) · ${hoy} · datos al cierre del ${fd ? fmtDate(fd) : "—"} · Screener de Borja (baigar04.github.io/screener). Reglas fijas, no recomendaciones; no es asesoramiento financiero.</div>
    <div class="inf-verd dc-v"><span class="ui-pill ${PILLV[o.VD.label]}" data-tip="${esc(`Lectura por reglas: ${o.VD.why.join(" · ") || "sin señales fuertes"}`)}">${o.VD.label}</span>
      <div><div class="inf-verd-t">${esc(informeFrase(c, o.X))}</div><div class="hint">${esc(r.nombre || r.sym)} · ${nf(r.precio, 2)} ${cur} · datos al cierre del ${fd ? fmtDate(fd) : "—"} · ${n("bien")} bien · ${n("neutro")} ${n("neutro") === 1 ? "neutro" : "neutros"} · ${n("ojo")} a vigilar · ${n("mal")} mal · ${n("sd")} sin dato</div></div>
      <button class="icon-btn" data-infpdf="${esc(r.sym)}" title="Abre el diálogo de impresión: elige «Guardar como PDF»">Descargar PDF</button></div>
    ${blk("1", "Conclusión", `${lecP(lecResumen({ label: o.VD.label, cls: o.VD.label === "Favorable" ? "pos" : neg ? "neg" : "warn", valor: lecResValor(E, cur), w: wR, B: o.B, T: TR, tec: r.veredicto }))}
      <div id="fhz">${htmlHz(conclusionHz(HZ.F))}</div>
      ${lecDet(`<div class="inf-2">${neg ? debil + fuerte : fuerte + debil}</div>
      <div class="inf-2"><div><div class="apu-s">Qué la cambiaría</div><ul class="inf-ul">${o.inv.map((x) => `<li>${x}</li>`).join("")}</ul></div>
        <div>${boxTamano(r, o)}<div class="hint">${o.P ? (o.P.ok ? `Probabilidad de batir a su índice en 12 meses: ${nf(o.P.p, 0)} % (validada).` : `Probabilidad de batir a su índice en 12 meses: ${nf(o.P.M.base_hoy, 0)} % (tasa base; el modelo da ${nf(o.P.p, 0)} %, sin ventaja demostrada).`) : ""}</div></div></div>`, "Ver fortalezas, riesgos, qué la cambiaría y tamaño")}`, "Qué invalidaría la tesis · tamaño por riesgo")}
    ${blk("2", "Próximo evento", `<div id="fevt"><div class="skel" style="height:90px"></div></div>`, "resultados y reacciones históricas")}
    ${blk("3", "Mercado frente a nosotros", `<div id="fmkt-lec"><div class="skel" style="height:40px"></div></div>${lecDet(`<div id="fmkt" data-nos12="${b12 ? b12.toFixed(4) : ""}" data-cur="${cur}"><div class="skel" style="height:160px"></div></div>${mkt}`, "Ver consenso, objetivo, cambios de bancos y comparación")}`, "qué espera el mercado · fuente y fecha")}
    ${blk("4", "Estrategia por reglas", `<div id="fdec">${(() => { HZ.T = TR; HZ.F._nat = mapaNatenberg(HZ.F, null); if (HZ.EX === undefined) { HZ.EX = null; fetch("data/examen_opciones.json").then((x) => (x.ok ? x.json() : null)).catch(() => null).then((x) => { HZ.EX = x; pintaHz(); }); } return htmlDec(motorDecision(HZ.F, conclusionHz(HZ.F), TR), cur, HZ.F._nat, HZ.EX); })()}</div>`, "decisión de hoy · alternativas · vigilancia")}
    ${blk("5", "Lista de comprobación", `${lecP(lecLista(cr))}${lecDet(`<div class="dc-cs">${filas}</div>`, "Ver los 8 criterios")}`, "8 criterios · reglas fijas")}
    ${blk("6", "Valoración · valor hoy y a 12 meses", `${lecP(lecValor(o.E, r.precio, cur))}${escenBar(o.E, r)}${E ? lecDet(metodoValor(E, cur), "Ver método, coste del capital y sensibilidad") : ""}`, "valor por acción según sus cuentas")}
    ${blk("7", "Riesgo", `${lecP(lecRiesgo(wR, o.B, TR))}${lecDet(o.riesgo, "Ver escenarios, su bolsa, balance y geopolítica")}`, "stress test, su bolsa, balance, geopolítica")}
    ${blk("8", "Señales de mercado", `${lecP(lecTecnico(r, mur, cur))}${lecDet(tabMurphy(mur, cur, r.resultados) + tec, "Ver niveles, retroceso, plan y lista de Murphy")}<div class="apu-s" style="margin-top:8px">Catalizadores</div><div id="fcat"><div class="skel" style="height:120px"></div></div>`, "técnico, directivos, noticias")}
    <div class="dc-noprint">${box("Tu decisión", `<div class="f-ev">${myResearch(c)}</div><button class="link-btn" data-fsec="evidencia">Horizontes, métodos y fuentes en Evidencia →</button>`, "diario")}</div>
    <section class="dc-met"><b>9 · Método.</b> Colores: <span class="pos">verde favorable</span>, <span class="neg">rojo desfavorable</span>, <span class="warn">ámbar dudoso o a vigilar</span>. Etiqueta por reglas fijas (nota, técnico, balance, PER frente a su sector, riesgo de su bolsa, stress test); ninguna ha demostrado por sí sola batir al mercado. Técnico y niveles con los precios sin ajustar del gráfico (como TradingView). Escenarios por reglas, no precio objetivo. Fuentes: SEC, Yahoo (uso personal) y módulos del screener. ${n("sd") ? `${n("sd")} criterio(s) sin dato.` : ""}</section>
  </div>`;
}
/* 15a · Próximo evento: resultados, BPA esperado y reacción del precio al día siguiente en los últimos 8 (velas del gráfico) */
/* Fase 18 · la reacción se mide según el momento de la publicación (5.º campo de ev.ern; reglas en
   claude/opciones-f18-reglas.md): «c» tras el cierre → cierre del día frente al del día siguiente; «a» antes de la
   apertura o «s» en sesión → cierre de la sesión anterior frente al del día; «?» o sin dato → cierre de la sesión anterior
   frente al de la siguiente (dos sesiones, marcado). Si la fecha no es de sesión, se toma la sesión que corresponde. */
function reaccionUna(t, c, f, mo) {
  let k = 0; while (k < t.length && t[k] < f) k++;                 /* k: primera sesión con fecha ≥ f */
  const hay = k < t.length && t[k] === f;
  let i, j;
  if (mo === "c") { i = hay ? k : k - 1; j = i + 1; }             /* tras el cierre: reacciona la sesión siguiente */
  else if (mo === "a" || mo === "s") { j = k; i = k - 1; }        /* antes de abrir o en sesión: reacciona la propia */
  else { i = k - 1; j = hay ? k + 1 : k; mo = "?"; }              /* sin hora: dos sesiones */
  if (i < 0 || j >= t.length || !(c[i] > 0) || !(c[j] > 0)) return null;
  return { v: (c[j] / c[i] - 1) * 100, mo, desde: t[i], hasta: t[j] };
}
function reacciones(d) {
  const t = d.t || [], c = d.c || [], out = [];
  (d.ev?.ern || []).forEach(([f, est, rep, , mo]) => {
    if (!f || f > (t[t.length - 1] || "")) return;
    const r = reaccionUna(t, c, f, mo);
    if (r) out.push({ f, est, rep, ...r });
  });
  return out.slice(-8);
}
window.SCRReacciones = reacciones;
const mediana = (xs) => { const s = [...xs].sort((a, b) => a - b), m = s.length >> 1; return s.length ? (s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2) : null; };
/* 17 · Datos del mercado (data/m/<SYM>.json): consenso, revisiones, objetivo, cambios de bancos y sorpresas.
   Reglas fijas en claude/mercado-f17-reglas.md: todo es «estimado (consenso)» salvo las sorpresas; un dato de más de
   10 días no se muestra; un objetivo «roto» o «dudoso» se tacha y no se usa; los cambios a revisar se marcan. */
const MK_CADUCA = 10;
const mkMoney = (v, cur) => (v == null ? "—" : Math.abs(v) >= 1e9 ? `${nf(v / 1e9, 1)} mil M` : Math.abs(v) >= 1e6 ? `${nf(v / 1e6, 0)} M` : nf(v, 0)) + (cur ? ` ${esc(cur)}` : "");
const mkPct = (v, d = 1) => (v == null ? "—" : `<span class="${v >= 0 ? "pos" : "neg"}">${sgn(v, d)} %</span>`);
async function mountMercado(sym) {
  const el = document.getElementById("fmkt"); if (!el) return;
  let m = null;
  try { const r = await fetch(`data/m/${encodeURIComponent(sym.replace("/", "_"))}.json`, { cache: "no-cache" }); if (r.ok) m = await r.json(); } catch { m = null; }
  if (!document.body.contains(el)) return;
  if (HZ.I && HZ.I.r.sym === sym) { HZ.I.m = m; HZ.F = hechosHz(HZ.I); pintaHz(); }
  const edad = m ? Math.round((Date.now() - new Date(m.f + "T00:00:00Z")) / 864e5) : null;
  const vivo = m && edad <= MK_CADUCA;
  /* 19 · lectura rápida del bloque 3 y su cláusula en la conclusión */
  const nos12 = +el.dataset.nos12 || null, lecEl = document.getElementById("fmkt-lec"), resEl = document.getElementById("flec-mkt");
  let dsc = "";
  const VE = window.SCRValorE;
  if (vivo && VE && VE.sym === sym && m.obj?.usable && nos12) {
    const CV = crecVentas(m, ctx(sym)), E = VE.E, g = (p) => CV[p]?.g ?? null, g0 = g("0y"), g1 = g("+1y");   /* 23: calculado, no el campo de Yahoo */
    const R = descomp({ obj: m.obj.media, nos12, k: E.k, base: E.S[1].px, pxSin: E.sbc?.px_sin ?? null, pxCons: E.consenso ? E.consenso(g0, g1) : null });
    dsc = R ? ` ${lecDescomp(R, el.dataset.cur || "")}` : " Sin crecimiento de ventas del consenso para los próximos 2 años: no se descompone la diferencia.";
  }
  if (lecEl) lecEl.innerHTML = lecP(vivo ? lecMercado(m, nos12, el.dataset.cur || "", row(sym)?.precio || null) + dsc : m ? `Datos del mercado ${LB("caducados", "warn")} (del ${fmtDate(m.f)}): no se usan.` : lecMercado(null));
  if (resEl) resEl.innerHTML = vivo ? lecResMercado(m, nos12, row(sym)?.precio || null) : "";
  if (!m) { el.innerHTML = '<div class="hint">Sin datos del mercado para este valor todavía (se renuevan por turnos: todo el universo cada pocos días).</div>'; return; }
  if (edad > MK_CADUCA) { el.innerHTML = `<div class="hint">Datos del mercado caducados (del ${fmtDate(m.f)}): no se muestran.</div>`; return; }
  const cb = esc(m.mon_bpa || m.mon || ""), cp = esc(m.mon === "GBp" ? "p" : m.mon || "");
  const per = { "0q": "Trimestre actual", "+1q": "Trimestre siguiente", "0y": "Año fiscal actual", "+1y": "Año fiscal siguiente" };
  const filasB = Object.keys(per).filter((p) => m.bpa?.[p]).map((p) => { const [a, lo, hi, n, g] = m.bpa[p], rv = m.rev?.[p] || {};
    return `<tr><td>${per[p]}</td><td class="num">${nf(a, 2)}</td><td class="num">${nf(lo, 2)} – ${nf(hi, 2)}</td><td class="num">${n ?? "—"}</td><td class="num">${mkPct(g != null ? g * 100 : null, 0)}</td><td class="num">${mkPct(rv.r30)}</td><td class="num">${mkPct(rv.r90)}</td><td class="num">${rv.sube30 != null ? `↑${rv.sube30} ↓${rv.baja30}` : "—"}</td></tr>`; }).join("");
  const CVt = crecVentas(m, ctx(sym));
  const filasV = ["0q", "+1q", "0y", "+1y"].filter((p) => m.ventas?.[p]).map((p) => { const [a, , , n] = m.ventas[p], x = CVt[p];
    return `<tr><td>Ventas · ${per[p].toLowerCase()}</td><td class="num">${mkMoney(a, cb)}</td><td class="num">${x && x.g != null ? mkPct(x.g, 1) : "—"}</td><td class="num">${n ?? "—"}</td><td class="hint">${!x ? "sin base comparable" : x.sinComp ? esc(`sin %: ventas casi nulas en la base (${x.src})`) : esc(`frente a ${x.src}`)}</td></tr>`; }).join("");
  const o = m.obj || {}, P = row(sym)?.precio || m.precio_ref, rep = o.reparto, totR = rep ? rep.reduce((a, b) => a + (b || 0), 0) : 0;
  const objTxt = o.media == null ? "Sin precio objetivo publicado" : `<span class="${o.usable ? "" : "mk-tach"}">Objetivo medio <b>${nf(o.media, 2)} ${cp}</b>${P ? ` (${mkPct((o.media / P - 1) * 100, 0)} sobre ${nf(P, 2)})` : ""} · mediana ${nf(o.mediana, 2)} · rango ${nf(o.min, 2)} – ${nf(o.max, 2)}${o.n ? ` · ${o.n} analistas` : ""}</span>`;
  const repTxt = totR ? `Recomendaciones (${totR}): ${["compra fuerte", "compra", "mantener", "venta", "venta fuerte"].map((t, i) => rep[i] ? `${rep[i]} ${t}` : "").filter(Boolean).join(" · ")}${o.rec_media ? ` · media ${nf(o.rec_media, 2)} (1 = compra fuerte, 5 = venta fuerte)` : ""}` : "";
  const avO = (o.avisos || []).map((a) => `<div class="mk-av">⚠ ${esc(a)}</div>`).join("");
  const camb = (m.cambios || []).slice(0, 8).map(([f, b, de, a, acc, ant, nu, av]) => `<tr><td class="num">${fmtDate(f)}</td><td>${esc(b)}</td><td>${de && de !== a ? `${esc(de)} → ` : ""}${esc(a || "—")}</td><td class="num">${ant ? nf(ant, 0) + " → " : ""}${nu ? nf(nu, 0) : "—"}</td><td>${av ? `<span class="mk-av">⚠ ${esc(av)}</span>` : ""}</td></tr>`).join("");
  const retraso = m.ult_cambio && m.cambios_retraso ? `<div class="hint">El último cambio que da la fuente es del ${fmtDate(m.ult_cambio)}: puede ir con retraso y no recoger cambios recientes publicados en prensa.</div>` : "";
  const sor = (m.sorpresas || []).map(([q, a, e, s]) => `<span>${esc(q.slice(0, 7))}: ${nf(a, 2)} frente a ${nf(e, 2)} ${s != null ? `(${sgn(s, 1)} %)` : ""}</span>`).join(" · ");
  const tc = document.getElementById("fmkt-tgt");   /* un solo objetivo en todo el informe: el de los datos del mercado */
  if (tc) tc.innerHTML = o.usable && P ? `Objetivo medio ${nf(o.media, 2)} ${cp} (${mkPct((o.media / P - 1) * 100, 0)})${o.n ? ` · ${o.n} analistas` : ""} · ${fmtDate(m.f)}` : o.media != null ? `Objetivo no usable (${esc((o.avisos || [])[0] || "")})` : "Sin objetivo publicado";
  el.innerHTML = `<div class="hint mk-src">Fuente: ${esc(m.fuente || "Yahoo")} · datos del ${fmtDate(m.f)} · todo es <b>estimado (consenso)</b> salvo las sorpresas, que son observadas${m.mon_bpa && m.mon && m.mon_bpa !== m.mon && !(m.mon === "GBp" && m.mon_bpa === "GBP") ? ` · el BPA está en ${cb} y la cotización en ${cp}` : ""}</div>
    <div class="mk-obj">${objTxt}${avO}<div class="hint">${repTxt}</div></div>
    ${filasB ? `<div class="rsk-scroll"><table class="ft inf-t"><thead><tr><th>BPA esperado</th><th class="num">Media</th><th class="num">Rango</th><th class="num">Analistas</th><th class="num">Crec.</th><th class="num">Revisión 30 d</th><th class="num">90 d</th><th class="num">Revisiones 30 d</th></tr></thead><tbody>${filasB}</tbody></table></div>` : '<div class="hint">Sin consenso de BPA.</div>'}
    ${filasV ? `<table class="ft inf-t"><thead><tr><th>Ventas esperadas</th><th class="num">Media</th><th class="num">Crec.</th><th class="num">Analistas</th><th>Crecimiento frente a</th></tr></thead><tbody>${filasV}</tbody></table>` : ""}
    <div class="apu-s" style="margin-top:8px">Cambios de los bancos · 90 días</div>
    ${camb ? `<div class="rsk-scroll"><table class="ft inf-t"><tbody>${camb}</tbody></table></div>` : `<div class="hint">${m.tiene?.cambios ? "Ningún cambio en los últimos 90 días." : "La fuente no da cambios de bancos para este valor (solo los tiene en EE. UU.)."}</div>`}${retraso}
    ${sor ? `<div class="hint" style="margin-top:6px"><b>Sorpresas de BPA (observadas):</b> ${sor}</div>` : ""}`;
}
async function mountEvento(sym) {
  const el = document.getElementById("fevt"); if (!el) return;
  let d; try { d = await window.SCRChart.loadPrices(sym); } catch { el.innerHTML = '<div class="hint">Sin datos de resultados.</div>'; return; }
  if (!document.body.contains(el)) return;
  const r = row(sym), hoy = today(), ern = d.ev?.ern || [];
  const next = ern.find((x) => x[2] == null && x[0] >= hoy), nx = next?.[0] || (r?.resultados >= hoy ? r.resultados : null);
  const R = reacciones(d), ab = R.map((x) => Math.abs(x.v));
  const conDato = ern.filter((x) => x[0] < hoy && x[1] != null && x[2] != null), bat = conDato.filter((x) => x[2] >= x[1]).length;
  const sinDato = ern.filter((x) => x[0] < hoy && x[2] == null).length;
  const mx = Math.max(5, ...ab);
  const barras = R.length ? `<div class="ev-bars" role="img" aria-label="Reacción del precio a sus últimos resultados">${R.map((x) => `<div><b class="${x.v >= 0 ? "pos" : "neg"}">${sgn(x.v, 1)}</b><i class="${x.v >= 0 ? "p" : "n"}" style="height:${Math.max(3, (Math.abs(x.v) / mx) * 64).toFixed(0)}px"></i><span>${esc(x.f.slice(2, 7))}</span></div>`).join("")}</div>` : "";
  const X = { fecha: nx, momento: next?.[4] || null, nReac: R.length, habitual: R.length ? mediana(ab) : null, opc: undefined, bat, conDato: conDato.length };
  el._lec = X;
  if (HZ.I && HZ.I.r.sym === sym) { HZ.I.ev = X; HZ.F = hechosHz(HZ.I); pintaHz(); }
  el.innerHTML = `<div id="fevt-lec">${lecP(lecEvento(X))}</div><div class="ev-k">
      <div><div class="hint">Próximos resultados</div><b>${nx ? fmtDate(nx) : "sin fecha"}</b>${next?.[1] != null ? `<div class="hint">BPA esperado ${nf(next[1], 2)}</div>` : ""}</div>
      <div><div class="hint">Movimiento habitual (${R.length} últimos)</div><b class="num">${R.length ? nf(mediana(ab), 1) + " %" : "—"}</b>${R.length ? `<div class="hint">mediana · media ${nf(ab.reduce((a, b) => a + b, 0) / ab.length, 1)} %</div>` : ""}</div>
      <div><div class="hint">Batió el BPA esperado</div><b class="num">${conDato.length ? `${bat} de ${conDato.length}` : "—"}</b><div class="hint">trimestres con dato${sinDato ? ` · ${sinDato} sin BPA real en la fuente` : ""}</div></div></div>
    <div id="fopc"></div>${lecDet(`${barras}<div class="hint">Reacción (en %) según la hora de publicación: tras el cierre, del cierre del día al del siguiente; antes de la apertura, del cierre anterior al del día${R.some((x) => x.mo === "?") ? `; sin hora fiable en la fuente (${R.filter((x) => x.mo === "?").length} de ${R.length}), dos sesiones: del cierre anterior al del día siguiente` : ""}.</div>`, "Ver reacciones a los últimos resultados")}`;
  const resE = document.getElementById("flec-evt"); if (resE) resE.innerHTML = lecResEvento(X);
  mountOpciones(sym, R.length ? mediana(ab) : null, R.length);
}
/* 18 · Opciones del evento (data/o/<SYM>.json): movimiento implícito del straddle en el dinero y probabilidades neutrales
   al riesgo (Natenberg, ap. B, p. 449). Reglas en claude/opciones-f18-reglas.md: solo se publica una cadena fiable y
   vigente (≤ 1 día hábil); si no, se dice por qué no hay dato. Es lo que pagan las opciones, no lo que pasará. */
const MOMENTO = { a: "antes de la apertura", c: "tras el cierre", s: "en sesión", "?": "hora no confirmada" };
async function mountOpciones(sym, habitual, nReac = 0) {
  const el = document.getElementById("fopc"); if (!el) return;
  let o = null;
  try { const r = await fetch(`data/o/${encodeURIComponent(sym.replace("/", "_"))}.json`, { cache: "no-cache" }); if (r.ok) o = await r.json(); } catch { o = null; }
  if (!document.body.contains(el)) return;
  const ev = document.getElementById("fevt"), X = ev?._lec;
  if (X) {   /* 19: la lectura del bloque 2 y de la conclusión incorporan lo que pagan las opciones */
    X.opc = o && o.fiable ? o : null;
    const le = document.getElementById("fevt-lec"); if (le) le.innerHTML = lecP(lecEvento(X));
    const re = document.getElementById("flec-evt"); if (re) re.innerHTML = lecResEvento(X);
    if (HZ.I && HZ.I.r.sym === sym) { HZ.I.ev = X; HZ.F = hechosHz(HZ.I); pintaHz(); }
  }
  if (!o || !o.fiable) { el.innerHTML = '<div class="hint op-no">Opciones: sin cadena fiable para los próximos resultados (solo EE. UU., con resultados en 30 días y precios de compra y venta suficientes).</div>'; return; }
  const cur = esc(o.mon || ""), P = (q) => (o.probs || []).find((x) => x.nivel === q);
  const cel = (q) => { const x = P(q); return x ? `<td class="num">${x.prob > 0 && x.prob < 1 ? "< 1" : nf(x.prob, 0)} %${x.aprox ? "*" : ""}</td>` : "<td>—</td>"; };
  const ratio = habitual && nReac >= 4 ? o.mov / habitual : null;   /* con menos de 4 reacciones la mediana no dice nada */
  el.innerHTML = `<div class="op-k">
      <div><div class="hint">Movimiento que pagan las opciones</div><b class="num">± ${nf(o.mov, 1)} %</b><div class="hint">${nf(o.rango[0], 2)}-${nf(o.rango[1], 2)} ${cur}</div></div>
      <div><div class="hint">Frente al habitual</div><b class="num">${ratio == null ? "—" : nf(ratio, 2) + " veces"}</b><div class="hint">${ratio == null ? `pocas reacciones previas (${nReac})` : `mediana de ${nReac} reacciones: ${nf(habitual, 1)} %`}</div></div>
      <div><div class="hint">Resultados</div><b>${fmtDate(o.fecha_res)}</b><div class="hint">${MOMENTO[o.momento] || "hora no confirmada"}${o.estimada ? " · fecha estimada" : ""}</div></div></div>
    ${lecDet(`<div class="rsk-scroll"><table class="ui-tbl op-tbl"><thead><tr><th>Probabilidad al vencimiento (${fmtDate(o.venc)})</th><th>±5 %</th><th>±10 %</th><th>±15 %</th></tr></thead><tbody>
      <tr><td>Por encima de +n %</td>${cel(5)}${cel(10)}${cel(15)}</tr>
      <tr><td>Por debajo de −n %</td>${cel(-5)}${cel(-10)}${cel(-15)}</tr></tbody></table></div>`, "Ver probabilidades por nivel")}
    <div class="hint op-src">Lo que pagan las opciones, no lo que pasará. ${o.interp ? `Straddle interpolado entre los precios de ejercicio ${nf(o.interp.k_lo, 2)} (${nf(o.interp.s_lo, 2)}) y ${nf(o.interp.k_hi, 2)} (${nf(o.interp.s_hi, 2)}) = ${nf(o.straddle, 2)}` : `Straddle ${nf(o.strike, 2)} (call ${nf(o.call.mid, 2)} + put ${nf(o.put.mid, 2)})`} sobre ${nf(o.precio, 2)} ${cur}; volatilidad implícita ${nf(100 * o.iv_straddle, 0)} %; probabilidades neutrales al riesgo con la volatilidad de cada precio de ejercicio (Natenberg, apéndice B)${(o.probs || []).some((x) => x.aprox) ? "; * con la volatilidad del straddle por falta de dato en ese precio" : ""}. Cadena leída el ${fmtDate(o.f.slice(0, 10))} a las ${esc(o.f.slice(11, 16))} UTC · ${esc((o.fuente || "Yahoo").replace(/\.$/, ""))}.</div>`;
}
/* Ra4 · contexto del Radar y de la Red en el Informe (no cambia ninguna cifra) */
function exLinea(ex, nombre) {
  if (!ex || ex.media == null) return `<li class="hint">${nombre}: examen sin datos suficientes.</li>`;
  const n = ex.n != null ? `${ex.n} operaciones` : `${ex.meses} meses, ${ex.enlaces} enlaces`;
  return `<li class="hint">${nombre}: ${n}, resultado medio ${sgn(ex.media, 2)} % (t ${nf(ex.t, 2)}) → <b>${ex.aprueba ? "supera el criterio" : "sin ventaja demostrada"}</b>.</li>`;
}
function modasDep(sym) {
  const RD = window.SCRRadar, RE = window.SCRRed;
  RD?.ensure?.(); RE?.ensure?.();
  const D = RD?.data?.(), N = RE?.data?.();
  if (D === undefined || N === undefined) return '<div class="skel" style="height:60px"></div>';
  const FASE = { Incipiente: "ok", "Aceleración": "te", Euforia: "ko" }, SEM = { Verde: "ok", "Ámbar": "te", Rojo: "ko" };
  const temas = (D?.temas || []).filter((t) => (t.cesta || []).includes(sym));
  const li = [];
  temas.forEach((t) => li.push(`<li>En la cesta de <a href="#/radar" class="link-btn">${esc(t.nombre)}</a>: <span class="ui-pill ${FASE[t.fase] || "nu"}">${esc(t.fase || "s. d.")}</span> <span class="ui-pill ${SEM[t.semaforo] || "nu"}">${esc(t.semaforo || "s. d.")}</span> · cesta ${t.r26 == null ? "—" : sgn(t.r26, 0) + " %"} frente al ACWI en 26 semanas.</li>`));
  const G = N?.gigantes || [], yo = G.find((g) => g.sym === sym);
  if (yo) li.push(`<li>Es una de las 7 grandes: ${yo.n ? `${yo.n} proveedores del universo dependen de ella (${yo.proveedores.slice(0, 5).map((p) => `${esc(p.sym)} ${nf(p.pct, 0)} %`).join(", ")})` : "ningún proveedor del universo declara depender de ella"}. <a href="#/contagio" class="link-btn">Red →</a></li>`);
  G.forEach((g) => (g.proveedores || []).filter((p) => p.sym === sym).forEach((p) => li.push(`<li>Depende de <b>${esc(g.nombre)}</b>: ${nf(p.pct, 0)} % de sus ventas (10-K del ${fmtDate(p.fecha)}). <a href="#/contagio" class="link-btn">Red →</a><details class="ui-det rd-fr"><summary>Frase del 10-K</summary><div class="ui-det-b"><q>${esc(p.frase)}</q> <a href="${esc(p.url)}" target="_blank" rel="noopener">SEC ↗</a></div></details></li>`)));
  if (!li.length) li.push('<li class="hint">No está en ninguna cesta del Radar ni en la red de contagio de las 7 grandes.</li>');
  return `<ul class="inf-ul">${li.join("")}</ul><div class="rd-s">Exámenes (Ra4)</div><ul class="inf-ul">${exLinea(D?.examen, "Comprar en fase incipiente y salir en euforia")}${exLinea(N?.examen, "Los proveedores siguen a su gran cliente")}</ul>
    <div class="method keep">Contexto: no cambia la nota, la valoración ni la etiqueta del Informe.</div>`;
}
const APU = {};
/* R3 · Apuesta razonada: tesis que ningún modelo valida, separada de lo validado y registrable en el Diario.
   Primer caso con datos: rearme europeo (valores de la cesta de defensa de Geopolítica). Para el resto, plantilla propia. */
function apuestaBox(c, E, rows) {
  const { r } = c, G = window.SCRGeo?.data?.(), D = G?.defensa;
  const enCesta = D?.valores?.includes(r.sym);
  const paz = rows?.find((x) => x.e.id === "paz");
  let body, pre;
  if (enCesta) {
    const P = D.precedente || {}, base = E && !E.na ? E.S[1] : null;
    const facts = (G.rearme || []).map((x) => `<li>${esc(x.dato)}${H.ui.fuente(x.fuente, x.url)}</li>`).join("");
    const pos = P.positivos != null ? Math.round(P.positivos) : null;   /* geo.json ya lo da en % */
    body = `<div class="apu-h"><b>Rearme europeo</b><span class="ui-pill te">Apuesta razonada · no validada</span></div>
      <div class="inf-2"><div><div class="apu-s">Por qué</div><ul class="inf-ul">${facts}</ul></div>
      <div><div class="apu-s">Dónde está ahora</div><ul class="inf-ul">
        <li>Cesta de defensa europea (${D.valores.length} valores): ${sgn(D.dd3m, 1)} % desde su máximo de 3 meses · ${sgn(D.r1a, 0)} % en un año · ${sgn(D.r3a, 0)} % en tres.</li>
        ${P.n ? `<li>Caídas así desde ${esc((D.desde || "").slice(0, 4))}: ${P.n}; a 6 meses, ${sgn(P.media6m, 1)} % de media y ${pos} % en positivo. Es un precedente de la cesta, no un examen.</li>` : ""}
        ${base ? `<li>${esc(r.sym)} en el escenario base a largo plazo: ${base.up == null ? "valor negativo" : sgn(base.up, 0) + " % frente al precio"}.</li>` : ""}
        ${paz?.v != null ? `<li>Escenario «Distensión Rusia-Ucrania»: ${sgn(paz.v, 0)} % estimado en un mes${paz.q != null ? ` (R² ${nf(paz.q, 2)}${paz.q < 0.05 ? ": explica muy poco, fiabilidad baja" : ""})` : ""}.</li>` : ""}</ul></div></div>
      <div class="apu-s">Qué la invalidaría</div><ul class="inf-ul"><li>Un acuerdo de paz duradero que frene los presupuestos, o recortes del objetivo del 5 %.</li><li>Pedidos y cartera de ${esc(r.nombre || r.sym)} que no crecen en dos resultados seguidos.</li>${base?.up != null ? `<li>El valor del escenario base queda por debajo del precio (hoy ${sgn(base.up, 0)} %): el rearme ya estaría en el precio.</li>` : ""}</ul>`;
    pre = { tipo: "apuesta", tema: "Rearme europeo", hz: "largo", mot: `Rearme europeo: OTAN 5 % del PIB en 2035 y ReArm 800.000 M€; ${r.nombre || r.sym} como beneficiario directo del gasto en defensa.`, inv: "Acuerdo de paz que frene los presupuestos, o pedidos que no crecen en dos resultados seguidos." };
  } else {
    body = `<div class="apu-h"><b>Tu apuesta razonada</b><span class="ui-pill nu">Opcional · no validada</span></div>
      <p class="hint">Para tesis que los datos no pueden validar (una ola tecnológica, una política, un cambio de ciclo). Escríbela con su motivo y lo que la invalidaría: queda en el Diario separada de lo validado y se mide igual, para saber con el tiempo si tus apuestas funcionan. El primer caso con datos propios es el rearme europeo (valores de la cesta de defensa).</p>`;
    pre = { tipo: "apuesta", hz: "largo", mot: "", inv: "" };
  }
  APU[r.sym] = pre;
  return `<section class="fbox apu"><div class="fbox-b">${body}<div class="bar" style="margin-top:8px"><button class="icon-btn" data-apuesta="${esc(r.sym)}">Registrar como apuesta en el Diario</button></div></div></section>`;
}
/* PDF: el Informe se imprime con todos los desplegables abiertos; el diálogo del navegador permite «Guardar como PDF» */
function informePDF(sym) {
  const v = document.getElementById("view"); if (!v) return;
  /* el PDF de la pestaña Decisión lleva también la Evidencia (horizontes, métodos, riesgo completo) */
  /* 15a: el PDF es solo el informe (la pestaña Decisión); antes añadía la Evidencia y repetía tesis, invalidación y riesgo */
  const extra = null;
  const closed = [...v.querySelectorAll("details:not([open])")];
  closed.forEach((d) => (d.open = true));
  const t0 = document.title;
  document.title = `Informe ${sym} · ${new Date().toISOString().slice(0, 10)}`;
  document.body.classList.add("print-inf");
  const done = () => { extra?.remove(); closed.forEach((d) => (d.open = false)); document.title = t0; document.body.classList.remove("print-inf"); window.removeEventListener("afterprint", done); };
  window.addEventListener("afterprint", done);
  setTimeout(() => { window.print(); setTimeout(() => document.body.classList.contains("print-inf") && !matchMedia("print").matches && done(), 1500); }, 60);
}
document.addEventListener("change", (e) => {
  const t = e.target;
  if (t?.dataset?.capref) { const v = Math.max(500, +t.value || 10000); H.store.set("capital_ref", v); setTimeout(H.render, 0); }
});
H.handlers.push((t) => {
  let b;
  if ((b = t.closest("[data-apuesta]"))) { window.SCRDiario?.openForm(b.dataset.apuesta, APU[b.dataset.apuesta] || { tipo: "apuesta", hz: "largo" }); return true; }
  if ((b = t.closest("[data-infpdf]"))) { if (window.SCRInformePDF && window.SCRPdf?.c?.r?.sym === b.dataset.infpdf) window.SCRInformePDF.imprimir(b.dataset.infpdf); else informePDF(b.dataset.infpdf); return true; }   /* 27: plantilla de 4 páginas */
  return false;
});
async function mountCatal(sym) {
  const el = document.getElementById("fcat"); if (!el) return;
  let d; try { d = await window.SCRChart.loadPrices(sym); } catch { el.innerHTML = '<div class="hint">Sin eventos disponibles.</div>'; return; }
  if (!document.body.contains(el)) return;
  const r = row(sym), ev = d.ev || {}, hoy = new Date().toISOString().slice(0, 10);
  const ern = ev.ern || [], next = ern.find((x) => x[2] == null && x[0] >= hoy), past = ern.filter((x) => x[2] != null).slice(-2).reverse();
  const ins = window.SCRSmart?.ins?.()?.por_valor?.[sym];
  const news = (ev.news || []).filter((n) => n[1] !== "otras").slice(0, 3);
  const h = [];
  const nx = next?.[0] || (r?.resultados >= hoy ? r.resultados : null);
  if (nx) h.push(`<div class="inf-ev"><b>${fmtDate(nx)}</b> · próximos resultados${next?.[1] != null ? ` · BPA estimado ${nf(next[1], 2)}` : ""}</div>`);
  past.forEach((x) => h.push(`<div class="inf-ev">${fmtDate(x[0])} · resultados: BPA ${nf(x[2], 2)} frente a ${nf(x[1], 2)} estimado${x[3] != null ? ` (<span class="${x[3] >= 0 ? "pos" : "neg"}">${sgn(x[3], 1)} %</span>)` : ""}</div>`));
  if (ins && (ins.n_compras || ins.n_ventas)) h.push(`<div class="inf-ev">Directivos: ${ins.n_compras || 0} compra(s) y ${ins.n_ventas || 0} venta(s) recientes · <span class="hint">Form 4</span></div>`);
  news.forEach(([f, c, t, l, pv, ds]) => h.push(`<details class="nw nw-d"><summary><span class="hint num">${fmtDate(f)}</span> <div class="nw-t">${esc(t)}</div></summary><div class="nw-b">${ds ? `<p>${esc(ds)}</p>` : '<span class="hint">La fuente no publica resumen.</span>'}<div class="nw-f">${pv ? `<span class="hint">${esc(pv)}</span>` : ""}${l ? `<a href="${esc(l)}" target="_blank" rel="noopener">Leer en la fuente ↗</a>` : ""}</div></div></details>`));
  el.innerHTML = h.length ? h.join("") + `<div class="bar" style="margin-top:6px"><a class="link-btn" href="#/empresa/${encodeURIComponent(sym)}/movimientos">Todos los resultados, noticias y movimientos →</a></div>` : '<div class="hint">Sin catalizadores con fecha en las fuentes.</div>';
}
function secCuentas(c) {
  window.SCRStress?.ensure?.();   /* bono a 10 años y cambio de divisa de los escenarios */
  return `${secResumenSinLectura(c)}<h3 class="f-sub">Valoración</h3>${secValoracion(c)}<h3 class="f-sub">Factores de la nota</h3>${secFactores(c)}
    <details class="ui-det inf-det"><summary>Cuentas completas: tablas anuales y trimestrales, ratios</summary><div class="ui-det-b">${secFund(c)}</div></details>`;
}
function secResumenSinLectura(c) {
  return `<div class="f3"><div class="f3a">${keyData(c)}${eventsBox(c)}${qualityBox(c)}</div><div class="f3b">${finTable(c)}${yqBlock(c)}${chartsRow(c)}</div><div class="f3c">${scoreCol(c)}${valCol(c)}${qualityCol(c)}</div></div>`;
}
function secMovimientos(c) {
  return `${secResultados(c)}<h3 class="f-sub">Smart money y directivos</h3>${window.SCRSmart ? window.SCRSmart.persTab(c.r.sym) : '<div class="err-box">Módulo de smart money no disponible.</div>'}`;
}

/* ---------- página ---------- */
function render(F) {
  const k = K();
  if (!k) return `<div class="skel-wrap"><div class="skel" style="height:60px"></div><div class="skel" style="height:240px"></div></div>`;
  if (!k.E.uni) { k.ensure(); return k.E.err ? `<div class="err-box">${esc(k.E.err)}</div>` : `<div class="fp"><div class="skel" style="height:70px"></div><div class="skel" style="height:110px;margin-top:12px"></div><div class="skel" style="height:240px;margin-top:12px"></div></div>`; }
  const c = ctx(F.sym);
  if (!c) return `<div class="fp"><div class="soon-box"><h3>${esc(F.sym)}: valor no encontrado</h3>${esc(F.sym)} no está en el universo del screener (${k.E.uni.filas.length} valores). Busca otro ticker con el buscador de arriba.</div></div>`;
  if (!c.d) return `<div class="fp">${head(c)}<div class="skel" style="height:110px;margin-top:12px"></div><div class="skel" style="height:260px;margin-top:12px"></div></div>`;
  const body = { informe: (x) => secInforme(x, "decision"), evidencia: (x) => secInforme(x, "evidencia"), grafico: () => `<div id="fchart" class="fchart"></div>`, cuentas: secCuentas, movimientos: secMovimientos,
    comparables: secComparables, invest: secInvest }[F.tab] || ((x) => secInforme(x, "decision"));
  let html;
  try { html = body(c); } catch (e) { console.error(e); html = `<div class="err-box">No se pudo dibujar este apartado: ${esc(e.message)}</div>`; }
  const FUND = window.SCRFund || [];
  const sub = FUND.some((x) => x[0] === F.tab) ? `<nav class="chips fp-sub" aria-label="Fundamentos">${FUND.map(([k, t]) => `<button class="chip${F.tab === k ? " on" : ""}" data-fsec="${k}" aria-current="${F.tab === k ? "page" : "false"}">${t}</button>`).join("")}</nav>` : "";
  const NOMBRE_CAMPO = { precio: "precio", fecha_precio: "fecha del precio", vol3m: "volatilidad", rsi: "RSI", mcap: "capitalización", mcap_usd: "capitalización", acciones: "acciones", moneda: "moneda" };
  const dud = Array.isArray(c.r.dudoso) && c.r.dudoso.length ? `<div class="f-dudoso" role="note">Dato quitado hoy por estar fuera de rango: ${esc([...new Set(c.r.dudoso.map((k) => NOMBRE_CAMPO[k] || k))].join(", "))}. El resto de la ficha usa los datos válidos.</div>` : "";
  return `<div class="fp" data-sec="${esc(F.tab)}">${head(c)}${dud}${sub}<div class="fp-body">${html}</div></div>`;
}
function after(F) {
  const c = ctx(F.sym); if (!c || !c.d) return;
  if (F.tab === "grafico") K().mountChart(F.sym);
  if (F.tab === "movimientos") K().mountNews(F.sym);
  if (F.tab === "informe" || F.tab === "evidencia" || !F.tab) mountCatal(F.sym);
  if (F.tab === "informe" || !F.tab) { mountEvento(F.sym); mountMercado(F.sym); }
  if (F.tab === "cuentas" && window.SCRMult) {
    const el = document.getElementById("fmult");
    if (el && c.us) window.SCRMult.mount(el, c.r, c.q, K().E.uni.filas);
    else if (el) window.SCRMult.cargarESEF().then((E) => {   // fase 13: Europa con cuentas ESEF
      const e = E && E.sim ? E.sim[c.r.sym] : null;
      const box = document.getElementById("fesef");
      if (box && e) box.innerHTML = window.SCRMult.cuentasESEF(e, esc, nf);
      if (el.isConnected) window.SCRMult.mount(el, c.r, null, K().E.uni.filas, e);
    });
  }
  if (F.tab === "cuentas" && window.SCRTesis) { const el = document.getElementById("ftesis"); if (el) window.SCRTesis.mount(el, c.r, c.d, { uni: K().E.uni.filas, fact: K().E.sc?.factores?.[F.sym] }); }
}
function title(sym) { return row(sym)?.nombre || sym; }
function note(sym) {
  const c = row(sym) && ctx(sym); if (!c || !c.d) return "";
  if (c.us) { const L = c.q[c.q.length - 1]; return `<span>📅 Último ${esc(L[Q.forma] || "10-Q")} presentado a la SEC: <b>${fmtDate(L[Q.pres])}</b></span>`; }
  return `<span>Fundamentales de Yahoo Finance a <b>${fmtDate(c.r.fecha_fund)}</b> · precio al cierre del ${fmtDate(c.r.fecha_precio)}</span>`;
}
window.SCRFicha = { render, after, title, note, reading: (sym) => { const c = ctx(sym); return c && c.d ? reading(c) : null; } };
if (H.S.ficha) H.render();
})();
