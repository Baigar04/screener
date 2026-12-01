/* Screener · Contexto › Radar de modas (Ra1). Datos: data/radar.json (scripts/fetch_radar.py).
   Atención por tema (Wikipedia, GDELT), cesta frente al ACWI, crecimiento de ventas, fase del ciclo con reglas fijas,
   semáforo fundamento/especulación y las 7 grandes como origen. Solo contexto: no entra en ninguna nota ni lista. */
(() => {
"use strict";
const H = window.SCR;
const { esc, nf, sgn, fmtDate } = H;
const R = { d: undefined, loading: false, open: H.store.get("radar_open", null) };

async function ensure() {
  if (R.loading || R.d !== undefined) return;
  R.loading = true;
  try { const r = await fetch(`data/radar.json?t=${Date.now()}`, { cache: "no-store" }); R.d = r.ok ? await r.json() : null; } catch { R.d = null; }
  R.loading = false;
  if (H.S.view === "radar" || H.S.ficha) H.render();
}
const FASE = { Incipiente: "ok", "Aceleración": "te", Euforia: "ko", Agotamiento: "nu", Reposo: "nu" };
const SEM = { Verde: "ok", "Ámbar": "te", Rojo: "ko" };
const ORDEN = ["Incipiente", "Aceleración", "Euforia", "Agotamiento", "Reposo"];
const pc = (v, d = 0) => (v == null ? "—" : `${sgn(v, d)} %`);
const pill = (t, m) => (t ? `<span class="ui-pill ${m[t] || "nu"}">${esc(t)}</span>` : `<span class="ui-pill nu">s. d.</span>`);

function spark(vals, w = 120, h = 28, cls = "rd-sp") {
  const v = vals.map((x, i) => [i, x]).filter((p) => p[1] != null);
  if (v.length < 3) return "";
  const xs = v.map((p) => p[1]), lo = Math.min(...xs), hi = Math.max(...xs), n = vals.length - 1;
  const d = v.map((p, k) => `${k ? "L" : "M"}${((p[0] / n) * w).toFixed(1)},${(h - 2 - ((p[1] - lo) / (hi - lo || 1)) * (h - 4)).toFixed(1)}`).join("");
  return `<svg class="${cls}" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none" aria-hidden="true"><path d="${d}"/></svg>`;
}
function chart(t) {
  const S = t.serie || {}, F = S.fechas || [], W = 640, Hh = 170, L = 34, Rr = 52, T = 10, B = 20, n = F.length - 1;
  if (n < 10) return "";
  const x = (i) => L + (i / n) * (W - L - Rr), yN = (v) => T + (1 - v / 100) * (Hh - T - B);
  const cs = (S.cesta || []).filter((v) => v != null), clo = Math.min(0, ...cs), chi = Math.max(0, ...cs), yC = (v) => T + (1 - (v - clo) / (chi - clo || 1)) * (Hh - T - B);
  const path = (arr, y) => arr.map((v, i) => (v == null ? null : `${x(i).toFixed(1)},${y(v).toFixed(1)}`)).filter(Boolean).join(" ");
  let o = [90, 50, 10].map((v) => `<line x1="${L}" x2="${W - Rr}" y1="${yN(v)}" y2="${yN(v)}" class="g"/><text x="${L - 5}" y="${yN(v) + 3}" text-anchor="end">${v}</text>`).join("");
  o += `<polyline points="${path(S.nivel || [], yN)}" class="n"/><polyline points="${path(S.cesta || [], yC)}" class="c"/>`;
  o += `<text x="${W - Rr + 4}" y="${yC(cs[cs.length - 1] ?? 0) + 3}" class="cl">${pc(cs[cs.length - 1])}</text>`;
  F.forEach((f, i) => { if (i > 2 && i < n - 2 && f.slice(0, 4) !== F[i - 1].slice(0, 4)) o += `<text x="${x(i).toFixed(1)}" y="${Hh - 5}" text-anchor="middle">${f.slice(0, 4)}</text>`; });
  return `<svg class="rd-ch" viewBox="0 0 ${W} ${Hh}" role="img" aria-label="Nivel de atención (percentil) y cesta frente al ACWI, 3 años">${o}</svg>
    <div class="rd-ley"><span class="n">nivel de atención (percentil 0-100)</span><span class="c">cesta frente al ACWI desde hace 3 años</span></div>`;
}
function g7(t, G) {
  const M = G?.menciones?.[t.id] || {}, rows = Object.entries(M).filter(([, v]) => v && v[0] != null);
  if (!rows.length) return '<div class="hint">Sin datos de los informes de las 7 grandes.</div>';
  const up = rows.filter(([, v]) => v[1] != null && v[0] > v[1] * 1.2 && v[0] - v[1] > 0.2).length;
  return `<table class="ft rd-g7"><thead><tr><th>Empresa</th><th class="num">Ahora</th><th class="num">Hace un año</th></tr></thead><tbody>
    ${rows.map(([s, v]) => `<tr><td>${esc(s)}</td><td class="num">${v[0] == null ? "—" : nf(v[0], 1)}</td><td class="num hint">${v[1] == null ? "—" : nf(v[1], 1)}</td></tr>`).join("")}</tbody></table>
    <div class="method keep">Menciones por 10.000 palabras de su último 10-Q o 10-K frente al mismo informe de hace un año. Lo mencionan claramente más: ${up} de ${rows.length}.</div>`;
}
const subenG7 = (t, G) => { const M = Object.values(G?.menciones?.[t.id] || {}).filter((v) => v && v[0] != null && v[1] != null); return M.length ? `${M.filter((v) => v[0] > v[1] * 1.2 && v[0] - v[1] > 0.2).length}/${M.length}` : "—"; };

function detalle(t, G) {
  const U = window.SCRUni?.() || [], by = Object.fromEntries(U.map((r) => [r.sym, r]));
  const mem = (t.cesta || []).map((s) => `<button class="link-btn" data-sym="${esc(s)}"><b>${esc(s)}</b> <i>${esc((by[s]?.nombre || "").slice(0, 26))}</i></button>`).join("");
  const fuera = (t.candidatos || []).filter((s) => !(t.cesta || []).includes(s));
  const hist = (t.cambios_fase || []).slice(-8).reverse().map(([f, x]) => `<li><span class="hint">${fmtDate(f)}</span> ${pill(x, FASE)}</li>`).join("");
  return `<div class="rd-det"><div class="rd-det-a">${chart(t)}
      <div class="rd-mem"><div class="rd-s">Cesta (${t.n_cesta} valores con precio, igual peso)</div>${mem}${fuera.length ? `<div class="hint">Fuera del universo o sin precios: ${esc(fuera.join(", "))}</div>` : ""}</div></div>
    <div class="rd-det-b"><div class="rd-s">Últimos cambios de fase</div><ul class="rd-h">${hist || '<li class="hint">Sin historia suficiente.</li>'}</ul>
      <div class="rd-s">Las 7 grandes</div>${g7(t, G)}
      <div class="rd-s">Fuentes</div><div class="hint">Wikipedia: ${esc((t.articulos || []).map((a) => a.replace(/_/g, " ")).join(", "))} · GDELT: ${esc(t.consulta || "")} · Ventas: mediana de ${t.n_ventas} valores (Yahoo). Fuentes con dato: ${esc((t.fuentes || []).join(", ") || "ninguna")}. Dato del ${fmtDate(t.fecha)}.</div></div></div>`;
}

function examenBox(ex) {
  if (!ex) return "";
  const ops = (ex.operaciones || []).slice(-12).reverse().map((o) => `<tr><td>${esc((R.d.temas.find((t) => t.id === o[0]) || {}).nombre || o[0])}</td><td>${fmtDate(o[1])}</td><td>${fmtDate(o[2])}</td><td class="num ${o[3] >= 0 ? "pos" : "neg"}">${pc(o[3], 1)}</td></tr>`).join("");
  return `<section class="fbox"><header><h2>Examen: ¿comprar en fase incipiente y salir en euforia bate al mercado?</h2><span class="fbox-r">${ex.aprueba ? '<span class="ui-pill ok">Supera el criterio</span>' : '<span class="ui-pill nu">Sin ventaja demostrada</span>'}</span></header>
    <p>${ex.n ?? 0} operaciones en ${ex.meses ?? 0} meses con fases calculables: resultado medio ${ex.media == null ? "—" : pc(ex.media, 2)} frente al ACWI por operación (t ${ex.t == null ? "—" : nf(ex.t, 2)}; aciertos ${ex.aciertos ?? "—"} %). Criterio fijado antes de mirar: media > 0 con t ≥ 2, al menos 10 operaciones y 60 meses.</p>
    ${ops ? `<table class="ft rd-cx"><thead><tr><th>Tema</th><th>Entrada</th><th>Salida</th><th class="num">Frente al ACWI</th></tr></thead><tbody>${ops}</tbody></table>` : ""}
    <div class="method keep">${esc(ex.regla || "")} Sesgos: temas y cestas elegidos hoy, valores que existen hoy, fuentes en inglés. Aunque aprobara, el Radar sigue siendo solo contexto.</div></section>`;
}
function render() {
  ensure();
  window.SCREnsureUni?.();
  const D = R.d;
  const head = `<div class="pg-head"><h1>Radar de modas</h1><div class="pg-sub">Qué temas acaparan atención, en qué fase del ciclo están y si el precio va por delante de las ventas. Es contexto: no entra en ninguna nota, valoración ni lista.</div></div>`;
  if (D === undefined) return head + `<div class="skel" style="height:420px"></div>`;
  if (!D?.temas?.length) return head + `<div class="err-box">El Radar se publica con la próxima actualización.</div>`;
  const T = D.temas.slice().sort((a, b) => (ORDEN.indexOf(a.fase) - ORDEN.indexOf(b.fase)) || ((b.tendencia ?? -999) - (a.tendencia ?? -999)));
  const cnt = ORDEN.map((f) => [f, T.filter((t) => t.fase === f).length]).filter((x) => x[1]);
  const inc = T.filter((t) => t.fase === "Incipiente").map((t) => t.nombre), eu = T.filter((t) => t.fase === "Euforia").map((t) => t.nombre);
  const rojo = T.filter((t) => t.semaforo === "Rojo").map((t) => t.nombre);
  const frases = [
    inc.length ? `La atención crece sin que el precio se haya movido todavía en: ${inc.join(", ")}.` : "Ningún tema está en fase incipiente (atención subiendo con el precio todavía quieto).",
    eu.length ? `En euforia (atención en máximos de 3 años y cesta muy por encima del mercado): ${eu.join(", ")}.` : "Ningún tema está en euforia.",
    rojo.length ? `El precio va muy por delante de las ventas en: ${rojo.join(", ")}.` : "En ningún tema el precio va muy por delante de las ventas.",
  ];
  const G = D.grandes;
  const rows = T.map((t) => {
    const o = R.open === t.id;
    return `<tr class="rd-row${o ? " on" : ""}" data-rdt="${esc(t.id)}" tabindex="0"><td><b>${esc(t.nombre)}</b></td><td>${pill(t.fase, FASE)}</td><td>${pill(t.semaforo, SEM)}</td>
      <td class="num">${t.nivel == null ? "—" : nf(t.nivel, 0)}</td><td class="num ${t.tendencia > 0 ? "pos" : t.tendencia < 0 ? "neg" : ""}">${pc(t.tendencia)}</td>
      <td class="rd-spc">${spark(t.serie?.nivel || [])}</td><td class="num ${t.r26 > 0 ? "pos" : t.r26 < 0 ? "neg" : ""}">${pc(t.r26)}</td><td class="num">${pc(t.r52)}</td>
      <td class="num">${pc(t.g_ventas)}</td><td class="num">${subenG7(t, G)}</td></tr>${o ? `<tr class="rd-dr"><td colspan="10">${detalle(t, G)}</td></tr>` : ""}`;
  }).join("");
  const emp = (G?.empresas || []).map((e) => `<tr><td><button class="link-btn" data-sym="${esc(e.sym)}"><b>${esc(e.sym)}</b></button></td><td class="num">${e.capex12 == null ? "—" : nf(e.capex12, 1) + " mil M$"}</td><td class="num ${e.g_capex > 0 ? "pos" : "neg"}">${pc(e.g_capex)}</td><td class="hint">${esc(e.form)} del ${fmtDate(e.fecha)}</td></tr>`).join("");
  const tr = D.fuentes?.trends || {};
  return `${head}
    ${H.ui.lectura(frases, "Lectura del radar")}
    <div class="rd-cnt">${cnt.map(([f, n]) => `${pill(f, FASE)} <b>${n}</b>`).join(" · ")}</div>
    <section class="fbox"><header><h2>Temas</h2><span class="fbox-r">pulsa un tema para ver su detalle</span></header><div class="tbl-wrap rd-wrap"><table class="ft rd-t">
      <thead><tr><th>Tema</th><th>Fase</th><th>Semáforo</th><th class="num" data-tip="Percentil de la atención de las últimas 4 semanas dentro de los 3 años anteriores">Nivel</th><th class="num" data-tip="Cambio de la atención frente a hace 13 semanas">Tendencia</th><th>Atención 3 años</th><th class="num">Cesta 26 s</th><th class="num">Cesta 52 s</th><th class="num">Ventas</th><th class="num" data-tip="Cuántas de las 7 grandes lo mencionan claramente más que hace un año en sus informes a la SEC">7 grandes</th></tr></thead>
      <tbody>${rows}</tbody></table></div></section>
    <section class="fbox"><header><h2>Las 7 grandes: inversión</h2><span class="fbox-r">capex de 12 meses · SEC</span></header>${emp ? `<table class="ft rd-cx"><thead><tr><th>Empresa</th><th class="num">Capex 12 meses</th><th class="num">Frente al año anterior</th><th>Último informe</th></tr></thead><tbody>${emp}</tbody></table>` : '<div class="hint">Sin datos de la SEC en esta actualización.</div>'}</section>
    ${examenBox(D.examen)}
    <div class="rsk-exp"><p><b>Cómo se lee.</b> Cada tema tiene una cesta de valores con igual peso y dos medidas de atención: visitas a sus artículos de Wikipedia (en inglés) y volumen de noticias en GDELT. «Nivel» es el percentil de la atención de las últimas 4 semanas dentro de los 3 años anteriores; «tendencia», su cambio frente a hace 13 semanas. La cesta se mide frente al MSCI ACWI.</p>
      <p><b>Fases</b> (la primera que se cumple): euforia = nivel ≥ 90 y cesta ≥ +25 % en 26 semanas · agotamiento = nivel ≥ 70 y tendencia ≤ −25 %, o cesta ≤ −15 % tras una euforia · aceleración = tendencia ≥ +25 % y cesta ≥ +10 % · incipiente = tendencia ≥ +25 %, cesta < +10 % y nivel < 90 · reposo = el resto. <b>Semáforo</b>: compara la cesta en 52 semanas con la mediana del crecimiento de ventas: verde si no la supera en más de 10 puntos, ámbar hasta 40, rojo por encima (o ventas cayendo con la cesta subiendo más de un 20 %).</p>
      <p><b>Límites.</b> Reglas fijadas antes de mirar los datos y sin examen todavía (llega en el Ra4): ninguna fase es una señal de compra. Fuentes en inglés. Las cestas son los valores que existen hoy (sesgo de supervivencia). Google Trends: ${esc(tr.ok ? "se usa" : `no se usa (${tr.motivo || "sin acceso"})`)}.</p></div>
    ${D.errores?.length ? `<div class="method keep">Incidencias de esta actualización: ${D.errores.length} (${esc(D.errores.slice(0, 3).map((e) => `${e.fuente} ${e.serie}`).join(", "))}${D.errores.length > 3 ? "…" : ""}).</div>` : ""}
    <div class="method keep">Datos del ${fmtDate(D.generado?.slice(0, 10))} · ${esc(D.precios || "")}</div>`;
}
H.handlers.push((t) => {
  const b = t.closest("[data-rdt]");
  if (!b || t.closest("[data-sym]")) return false;
  R.open = R.open === b.dataset.rdt ? null : b.dataset.rdt;
  H.store.set("radar_open", R.open);
  H.render();
  return true;
});
H.modules.radar = render;
window.SCRRadar = { ensure, data: () => R.d };
})();
