/* Screener · Fase 9: múltiplos frente a su historia (trimestres SEC, sin mirar al futuro) y frente a su sector (Yahoo).
   Reglas fijadas antes de calcular en «claude/multiplos-f9-reglas.md». Descriptivo: sin ventaja demostrada. */
(() => {
"use strict";
/* columnas de los trimestres SEC (las mismas que ficha.js) */
const Q = { fin: 0, pres: 1, v: 2, bn: 3, ebit: 4, act: 6, pat: 7, bpa: 8, caja: 12, deuda: 13, acc: 14 };
const SPLITS = [2, 3, 4, 5, 8, 10, 15, 20, 25, 30, 40, 50];
const MIN_HIST = 24, MIN_SECTOR = 10, CARO = 80, BARATO = 20;
const MULT = [["per", "PER"], ["ps", "P/V"], ["pb", "P/VC"], ["ev_ebit", "EV/EBIT"]];
const MULT_SECTOR = [["per", "PER"], ["ev_ebitda", "EV/EBITDA"], ["pb", "P/VC"], ["ps", "P/V"]];
const dias = (a, b) => (new Date(b) - new Date(a)) / 864e5;

/* precios ajustados hacia atrás por splits no ajustados (misma regla que la web) */
function ajustar(c) {
  const out = c.slice();
  for (let i = 1; i < out.length; i++) {
    const a = c[i - 1], b = c[i]; if (!(a > 0 && b > 0)) continue;
    const q = b / a; if (q > 0.6 && q < 1.6) continue;
    for (const k of SPLITS) {
      const f = Math.abs(q / k - 1) < 0.04 ? k : Math.abs(q * k - 1) < 0.04 ? 1 / k : null;
      if (f) { for (let j = 0; j < i; j++) if (out[j] != null) out[j] *= f; break; }
    }
  }
  return out;
}

/* fundamentales conocidos en la fecha t: 4 trimestres consecutivos ya presentados */
function conocidos(q, t) {
  const ya = q.filter((x) => x[Q.pres] && x[Q.pres] <= t).sort((a, b) => (a[Q.fin] < b[Q.fin] ? -1 : 1));
  if (ya.length < 4) return null;
  const u = ya.slice(-4), g = dias(u[0][Q.fin], u[3][Q.fin]);
  if (g < 250 || g > 300) return null;
  const sum = (k) => (u.every((x) => x[k] != null) ? u.reduce((a, x) => a + x[k], 0) : null);
  const L = u[3];
  return { bpa: sum(Q.bpa), v: sum(Q.v), ebit: sum(Q.ebit), pat: L[Q.pat], acc: L[Q.acc], deuda: L[Q.deuda], caja: L[Q.caja] };
}
function multiplos(f, p) {
  if (!f || !(p > 0)) return null;
  const cap = f.acc > 0 ? p * f.acc : null, pos = (x) => (x != null && x > 0 ? x : null);
  const ev = cap != null ? cap + (f.deuda || 0) - (f.caja || 0) : null;
  return {
    per: pos(f.bpa) ? p / f.bpa : null,
    ps: cap != null && pos(f.v) ? cap / f.v : null,
    pb: cap != null && pos(f.pat) ? cap / f.pat : null,
    ev_ebit: ev != null && ev > 0 && pos(f.ebit) ? ev / f.ebit : null,
  };
}
/* último día de cotización de cada mes de los últimos 5 años, más el actual */
function puntos(t, c) {
  const fin = t[t.length - 1], desde = String(+fin.slice(0, 4) - 5) + fin.slice(4), idx = [];
  for (let i = 0; i < t.length; i++) {
    if (t[i] < desde) continue;
    if (i === t.length - 1 || t[i + 1].slice(0, 7) !== t[i].slice(0, 7)) idx.push(i);
  }
  return idx.map((i) => [t[i], c[i]]);
}
const percentil = (xs, v) => (xs.length ? (100 * xs.filter((x) => x < v).length + 50 * xs.filter((x) => x === v).length) / xs.length : null);
const mediana = (xs) => { const s = xs.slice().sort((a, b) => a - b), n = s.length; return n ? (n % 2 ? s[(n - 1) / 2] : (s[n / 2 - 1] + s[n / 2]) / 2) : null; };
const lectura = (p, quien) => (p == null ? null : p >= CARO ? `caro frente a ${quien}` : p <= BARATO ? `barato frente a ${quien}` : "en su rango habitual");

/* historia: { per: {act, min, med, max, pct, n, lectura}, … } o null si no hay datos */
function historia(q, precios) {
  if (!q || !q.length || !precios || !precios.t || !precios.t.length) return null;
  const c = ajustar(precios.c), pts = puntos(precios.t, c), serie = {};
  MULT.forEach(([k]) => { serie[k] = []; });
  for (const [t, p] of pts) { const m = multiplos(conocidos(q, t), p); if (m) MULT.forEach(([k]) => { if (m[k] != null) serie[k].push([t, m[k]]); }); }
  const out = {};
  MULT.forEach(([k]) => {
    const s = serie[k], vals = s.map((x) => x[1]);
    if (s.length < MIN_HIST || s[s.length - 1][0] !== pts[pts.length - 1][0]) { out[k] = { n: s.length, insuficiente: true }; return; }
    const act = vals[vals.length - 1], pct = Math.round(percentil(vals, act));
    out[k] = { act, min: Math.min(...vals), med: mediana(vals), max: Math.max(...vals), pct, n: s.length, lectura: lectura(pct, "su historia"), desde: s[0][0] };
  });
  return out;
}
/* historia con cuentas anuales ESEF (Europa): en cada mes, el último ejercicio ya dado de alta (y cerrado hace menos de 18 meses) */
const A = { cierre: 0, alta: 1, v: 2, ebit: 3, bn: 4, pat: 5, act: 6, caja: 7, bpa: 8, bpa_dil: 9, acc: 10 };
function historiaAnual(esef, precios, monedaCot) {
  if (!esef || !esef.a || !esef.a.length || !precios || !precios.t || !precios.t.length) return null;
  let k = 1;
  if (esef.moneda && monedaCot && esef.moneda !== monedaCot) {
    if (monedaCot === "GBp" && esef.moneda === "GBP") k = 0.01;   // Londres cotiza en peniques
    else return { moneda: true };
  }
  const c = ajustar(precios.c), pts = puntos(precios.t, c), serie = { per: [], ps: [], pb: [] };
  const anios = esef.a.slice().sort((x, y) => (x[A.alta] < y[A.alta] ? -1 : 1));
  for (const [t, p0] of pts) {
    /* el ejercicio más reciente (por cierre) de los ya dados de alta en esa fecha; antes se tomaba el último dado de alta y
       una presentación tardía de un ejercicio viejo lo tapaba (Santander volvió a presentar 2020 el 20-oct-2026) */
    const ya = anios.filter((x) => x[A.alta] && x[A.alta] <= t);
    const u = ya.reduce((m, x) => (!m || x[A.cierre] > m[A.cierre] ? x : m), null);
    if (!u || dias(u[A.cierre], t) > 548) continue;
    const p = p0 * k, bpa = u[A.bpa_dil] ?? u[A.bpa], acc = u[A.acc];
    if (bpa > 0) serie.per.push([t, p / bpa]);
    if (acc > 0 && u[A.v] > 0) serie.ps.push([t, (p * acc) / u[A.v]]);
    if (acc > 0 && u[A.pat] > 0) serie.pb.push([t, (p * acc) / u[A.pat]]);
  }
  const out = {};
  for (const [key] of MULT) {
    if (key === "ev_ebit") { out[key] = { n: 0, sinDeuda: true }; continue; }
    const s = serie[key], vals = s.map((x) => x[1]);
    if (s.length < MIN_HIST || s[s.length - 1][0] !== pts[pts.length - 1][0]) { out[key] = { n: s.length, insuficiente: true }; continue; }
    const act = vals[vals.length - 1], pct = Math.round(percentil(vals, act));
    out[key] = { act, min: Math.min(...vals), med: mediana(vals), max: Math.max(...vals), pct, n: s.length, lectura: lectura(pct, "su historia"), desde: s[0][0] };
  }
  out._anual = true;
  return out;
}

/* sector: percentil del valor entre los de su sector con el múltiplo positivo (todas las regiones) */
function sector(r, uni) {
  const out = {};
  MULT_SECTOR.forEach(([k]) => {
    const v = r[k];
    const xs = uni.filter((x) => x.sector && x.sector === r.sector && x[k] != null && x[k] > 0).map((x) => x[k]);
    if (!(v > 0)) { out[k] = { sinDato: true, n: xs.length }; return; }
    if (xs.length < MIN_SECTOR) { out[k] = { pocos: true, n: xs.length, act: v }; return; }
    const pct = Math.round(percentil(xs, v));
    out[k] = { act: v, med: mediana(xs), pct, n: xs.length, lectura: lectura(pct, "su sector") };
  });
  return out;
}

/* ---------- vista ---------- */
function html(h, s, r, esc, nf, H = window.SCR) {
  const tono = (l) => (!l ? "" : l.startsWith("caro") ? "neg" : l.startsWith("barato") ? "pos" : "mu");
  const barra = (x) => {
    const rg = x.max - x.min || 1, pos = (v) => Math.max(0, Math.min(100, ((v - x.min) / rg) * 100));
    return `<div class="mu-bar" role="img" aria-label="Mínimo ${nf(x.min, 1)}, mediana ${nf(x.med, 1)}, máximo ${nf(x.max, 1)}, actual ${nf(x.act, 1)}"><i class="mu-med" style="left:${pos(x.med).toFixed(1)}%"></i><b class="mu-act ${tono(x.lectura)}" style="left:${pos(x.act).toFixed(1)}%"></b></div>`;
  };
  let hh;
  if (h && h.moneda) hh = `<div class="hint">Sin historia propia: las cuentas oficiales están en otra moneda que la cotización.</div>`;
  else if (!h) hh = `<div class="hint">Sin historia propia: hacen falta cuentas oficiales con fecha de presentación (SEC en EE. UU.; ESEF en Europa, si la empresa está cruzada).</div>`;
  else hh = `<div class="tbl-wrap"><table class="ft mu-t mu-h"><thead><tr><th></th><th>Actual</th><th>Mínimo</th><th style="min-width:140px">Rango 5 años</th><th>Máximo</th><th>Mediana</th><th>Percentil</th><th>Lectura</th></tr></thead><tbody>
    ${MULT.map(([k, t]) => { const x = h[k];
      if (x && x.sinDeuda) return `<tr data-mu="${k}"><td>${t}</td><td colspan="7" class="hint">Sin dato: la deuda no viene etiquetada de forma estándar en las cuentas europeas</td></tr>`;
      if (!x || x.insuficiente) return `<tr data-mu="${k}"><td>${t}</td><td colspan="7" class="hint">Historia insuficiente (${x ? x.n : 0} meses con dato; hacen falta ${MIN_HIST}, también el actual)</td></tr>`;
      return `<tr data-mu="${k}"><td>${t}</td><td class="num"><b>${nf(x.act, 1)}</b></td><td class="num">${nf(x.min, 1)}</td><td>${barra(x)}</td><td class="num">${nf(x.max, 1)}</td><td class="num">${nf(x.med, 1)}</td><td class="num">${nf(x.pct, 0)}</td><td class="${tono(x.lectura)}">${esc(x.lectura)}</td></tr>`; }).join("")}</tbody></table></div>
    <div class="method">${h._anual ? "Cálculo propio con las cuentas anuales oficiales (ESEF, filings.xbrl.org) ya publicadas en cada fecha: en Europa no hay trimestres oficiales, así que el múltiplo cambia una vez al año. Acciones = beneficio atribuido / BPA básico." : "Cálculo propio con los trimestres presentados a la SEC en cada fecha"} (sin mirar al futuro) y el precio de cierre de cada mes  desde ${esc(H.fmtDate(Object.values(h).find((x) => x && x.desde)?.desde) || "—")}. Por eso puede diferir del PER de Yahoo de la tabla de arriba. Sin múltiplo los meses con beneficio, EBIT o patrimonio negativos.</div>`;
  const sh = `<div class="tbl-wrap"><table class="ft mu-t mu-s"><thead><tr><th></th><th>Actual</th><th>Mediana del sector</th><th>Percentil en el sector</th><th>Valores</th><th>Lectura</th></tr></thead><tbody>
    ${MULT_SECTOR.map(([k, t]) => { const x = s[k];
      if (x.sinDato) return `<tr data-ms="${k}"><td>${t}</td><td colspan="5" class="hint">Sin múltiplo positivo para este valor</td></tr>`;
      if (x.pocos) return `<tr data-ms="${k}"><td>${t}</td><td class="num">${nf(x.act, 1)}</td><td colspan="4" class="hint">Sector con pocos datos (${x.n} valores; hacen falta ${MIN_SECTOR})</td></tr>`;
      return `<tr data-ms="${k}"><td>${t}</td><td class="num"><b>${nf(x.act, 1)}</b></td><td class="num">${nf(x.med, 1)}</td><td class="num">${nf(x.pct, 0)}</td><td class="num">${x.n}</td><td class="${tono(x.lectura)}">${esc(x.lectura)}</td></tr>`; }).join("")}</tbody></table></div>
    <div class="method">Múltiplos de Yahoo Finance. Percentil entre los valores de ${esc(r.sector || "su sector")} de todas las regiones con el múltiplo positivo: 90 = más caro que el 90 % de su sector.</div>`;
  const desde = h && !h.moneda ? Object.values(h).find((x) => x && x.desde)?.desde || "" : "";
  return `<section class="fbox mu-box" data-desde="${desde}"><header><h2>Múltiplos frente a su historia y su sector</h2><span class="fbox-r">descriptivo · sin ventaja demostrada</span></header>
    <h3 class="f-sub">Frente a su historia (5 años${h && h._anual ? ", cuentas anuales" : ""})</h3>${hh}<h3 class="f-sub">Frente a su sector</h3>${sh}
    <div class="method">Lectura: percentil 80 o más, caro; 20 o menos, barato. Que esté barato no significa que vaya a subir: no se ha examinado si comprar lo barato bate al mercado. Reglas en la hoja de la fase 9.</div></section>`;
}

/* tabla de cuentas anuales oficiales (ESEF) */
function cuentasESEF(e, esc, nf) {
  if (!e || !e.a || !e.a.length) return "";
  const m = (v) => (v == null ? "—" : nf(v / 1e6, 0));
  const filas = e.a.slice().reverse().map((x) => `<tr><td>${esc(x[A.cierre])}</td><td class="num">${m(x[A.v])}</td><td class="num">${m(x[A.ebit])}</td><td class="num">${m(x[A.bn])}</td><td class="num">${m(x[A.pat])}</td><td class="num">${m(x[A.caja])}</td><td class="num">${(x[A.bpa_dil] ?? x[A.bpa]) == null ? "—" : nf(x[A.bpa_dil] ?? x[A.bpa], 2)}</td><td>${esc(x[A.alta] || "—")}</td><td>${x[11] ? `<a href="https://filings.xbrl.org${esc(x[11])}" target="_blank" rel="noopener">informe</a>` : ""}</td></tr>`).join("");
  return `<section class="fbox esef-box"><header><h2>Cuentas anuales oficiales (ESEF)</h2><span class="fbox-r">${esc(e.nombre || "")} · millones de ${esc(e.moneda || "—")}</span></header>
    <div class="tbl-wrap"><table class="ft"><thead><tr><th>Cierre</th><th>Ventas</th><th>EBIT</th><th>Beneficio atribuido</th><th>Patrimonio</th><th>Caja</th><th>BPA diluido</th><th>Publicado</th><th></th></tr></thead><tbody>${filas}</tbody></table></div>
    <div class="method">Informe financiero anual en formato europeo ESEF, leído de filings.xbrl.org. «Publicado» es la fecha de alta en esa base (igual o posterior a la publicación real). Solo hechos sin desglose; si un dato no supera los controles de cordura, se omite.</div></section>`;
}
let ESEF = null;
function cargarESEF() {
  if (!ESEF) ESEF = fetch("data/esef.json?v=" + (window.SCR?.ver || "")).then((r) => (r.ok ? r.json() : null)).catch(() => null);
  return ESEF;
}

async function mount(el, r, q, uni, esef) {
  const H = window.SCR;
  let precios = null;
  const hay = (q && q.length) || (esef && esef.a && esef.a.length);
  try { precios = hay && window.SCRChart ? await window.SCRChart.loadPrices(r.sym) : null; } catch (e) { precios = null; }
  if (!el.isConnected) return;
  let h = null;
  try { h = q && q.length ? historia(q, precios) : historiaAnual(esef, precios, r.moneda); } catch (e) { console.warn(e); h = null; }
  el.innerHTML = html(h, sector(r, uni), r, H.esc, H.nf);
}

const API = { historia, historiaAnual, cuentasESEF, cargarESEF, sector, conocidos, multiplos, ajustar, puntos, percentil, mount, html };
if (typeof window !== "undefined") window.SCRMult = API;
if (typeof module !== "undefined") module.exports = API;
})();
