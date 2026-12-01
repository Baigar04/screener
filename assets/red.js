/* Screener · Contexto › Red de contagio (Ra3). Datos: data/red.json (scripts/fetch_red.py).
   Proveedores del universo que declaran en su 10-K a una de las 7 grandes como cliente de ≥ 10 % de sus ventas.
   Solo contexto: no entra en ninguna nota ni lista. */
(() => {
"use strict";
const H = window.SCR;
const { esc, nf, sgn, fmtDate } = H;
const R = { d: undefined, loading: false, g: H.store.get("red_g", "NVDA") };

async function ensure() {
  if (R.loading || R.d !== undefined) return;
  R.loading = true;
  try { const r = await fetch(`data/red.json?t=${Date.now()}`, { cache: "no-store" }); R.d = r.ok ? await r.json() : null; } catch { R.d = null; }
  R.loading = false;
  if (H.S.view === "contagio" || H.S.ficha) H.render();
}
const pc = (v, d = 0) => (v == null ? "—" : `${sgn(v, d)} %`);

/* diagrama radial: gigante en el centro, proveedores alrededor; grosor = % de ventas del proveedor que dependen de él */
function diagrama(G) {
  const L = G.proveedores || [], W = 620, Hh = 460, cx = W / 2, cy = Hh / 2, rad = Math.min(190, 70 + L.length * 9);
  if (!L.length) return `<div class="hint" style="padding:40px 0;text-align:center">Ningún proveedor del universo declara a ${esc(G.nombre)} como cliente de ≥ 10 % en su último 10-K.</div>`;
  const n = L.length;
  let lines = "", nodes = "";
  L.forEach((p, i) => {
    const a = -Math.PI / 2 + (2 * Math.PI * i) / n, x = cx + rad * Math.cos(a), y = cy + rad * Math.sin(a);
    const w = 1 + (Math.min(p.pct, 80) / 80) * 9, alta = p.pct >= 25;
    lines += `<line x1="${cx}" y1="${cy}" x2="${x.toFixed(1)}" y2="${y.toFixed(1)}" class="${alta ? "hi" : ""}" stroke-width="${w.toFixed(1)}"/>`;
    const lx = cx + (rad + 34) * Math.cos(a), ly = cy + (rad + 34) * Math.sin(a), anc = Math.cos(a) > 0.25 ? "start" : Math.cos(a) < -0.25 ? "end" : "middle";
    nodes += `<g class="rn" data-sym="${esc(p.sym)}" tabindex="0" role="link" aria-label="${esc(p.sym)}: ${nf(p.pct, 0)} % de sus ventas"><circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${(6 + Math.min(p.pct, 80) / 8).toFixed(1)}" class="${alta ? "hi" : ""}"/>
      <text x="${lx.toFixed(1)}" y="${(ly - 2).toFixed(1)}" text-anchor="${anc}" class="s">${esc(p.sym)}</text><text x="${lx.toFixed(1)}" y="${(ly + 11).toFixed(1)}" text-anchor="${anc}" class="p">${nf(p.pct, 0)} %</text></g>`;
  });
  return `<svg class="rd-net" viewBox="0 0 ${W} ${Hh}" role="img" aria-label="Proveedores que dependen de ${esc(G.nombre)}">${lines}
    <g class="rc" data-sym="${esc(G.sym)}"><circle cx="${cx}" cy="${cy}" r="36"/><text x="${cx}" y="${cy + 4}" text-anchor="middle">${esc(G.sym)}</text></g>${nodes}</svg>
    <div class="rd-ley"><span class="c">grosor de la línea = % de las ventas del proveedor que vienen de ${esc(G.nombre)}</span><span class="h">en ámbar: 25 % o más (dependencia alta)</span></div>`;
}

function render() {
  ensure();
  const D = R.d;
  const head = `<div class="pg-head"><h1>Red de contagio</h1><div class="pg-sub">Qué empresas dependen de cada una de las 7 grandes como cliente, según lo que ellas mismas declaran a la SEC. Si un gigante recorta pedidos, estas son las primeras en notarlo. Es contexto: no entra en ninguna nota ni lista.</div></div>`;
  if (D === undefined) return head + `<div class="skel" style="height:460px"></div>`;
  if (!D?.gigantes?.length) return head + `<div class="err-box">La red se publica con la próxima actualización.</div>`;
  const GG = D.gigantes, G = GG.find((x) => x.sym === R.g) || GG[0];
  const chips = GG.map((x) => `<button class="chip${x.sym === G.sym ? " on" : ""}" data-redg="${esc(x.sym)}">${esc(x.nombre)} <b>${x.n}</b></button>`).join("");
  const tot = GG.reduce((a, x) => a + x.n, 0), alta = GG.flatMap((x) => x.proveedores.filter((p) => p.pct >= 25).map((p) => `${p.sym} (${nf(p.pct, 0)} % de ${x.nombre})`));
  const frases = [
    `${tot} dependencias declaradas de proveedores del universo hacia las 7 grandes; ${alta.length} con 25 % o más de sus ventas.`,
    alta.length ? `Dependencia alta: ${alta.slice(0, 8).join(", ")}${alta.length > 8 ? "…" : ""}.` : "Ningún proveedor depende de una sola de las 7 grandes en un 25 % o más.",
    G.n ? `${G.nombre}: ${G.n} proveedores; en 26 semanas ${G.r26 == null ? "—" : sgn(G.r26, 0) + " %"} en bolsa. Los que más se han separado de su cliente: ${G.proveedores.filter((p) => p.r26_vs != null).sort((a, b) => Math.abs(b.r26_vs) - Math.abs(a.r26_vs)).slice(0, 3).map((p) => `${p.sym} ${pc(p.r26_vs)}`).join(", ") || "—"}.` : `${G.nombre}: sin proveedores declarados en el universo.`,
  ];
  const rows = (G.proveedores || []).map((p) => `<tr><td><button class="link-btn" data-sym="${esc(p.sym)}"><b>${esc(p.sym)}</b></button> <span class="hint">${esc((p.nombre || "").slice(0, 30))}</span>
      <details class="ui-det rd-fr"><summary>Origen: 10-K del ${fmtDate(p.fecha)}</summary><div class="ui-det-b"><q>${esc(p.frase)}</q> <a href="${esc(p.url)}" target="_blank" rel="noopener">Documento en la SEC ↗</a></div></details></td>
      <td class="num ${p.pct >= 25 ? "warn" : ""}">${nf(p.pct, 0)} %</td><td class="num ${p.r26 > 0 ? "pos" : p.r26 < 0 ? "neg" : ""}">${pc(p.r26)}</td><td class="num">${pc(p.r26_vs)}</td></tr>`).join("");
  return `${head}
    ${H.ui.lectura(frases, "Lectura de la red")}
    <div class="chips rd-chips">${chips}</div>
    <div class="rd-grid"><section class="fbox"><header><h2>${esc(G.nombre)} y quién depende de ella</h2><span class="fbox-r">pulsa un proveedor para ver su ficha</span></header>${diagrama(G)}</section>
      <section class="fbox"><header><h2>Proveedores</h2><span class="fbox-r">% de sus ventas · bolsa 26 semanas</span></header>${rows ? `<div class="tbl-wrap rd-wrap"><table class="ft"><thead><tr><th>Proveedor</th><th class="num">% ventas</th><th class="num">26 s</th><th class="num" data-tip="Su evolución menos la de ${esc(G.nombre)}">vs cliente</th></tr></thead><tbody>${rows}</tbody></table></div>` : '<div class="hint">Sin proveedores.</div>'}</section></div>
    ${D.examen ? `<section class="fbox"><header><h2>Examen: ¿los proveedores siguen con retraso a su gran cliente?</h2><span class="fbox-r">${D.examen.aprueba ? '<span class="ui-pill ok">Supera el criterio</span>' : '<span class="ui-pill nu">Sin ventaja demostrada</span>'}</span></header>
      <p>${D.examen.media == null ? `Sin datos suficientes (${esc(D.examen.motivo || `${D.examen.meses ?? 0} meses, ${D.examen.enlaces ?? 0} enlaces`)}).` : `${D.examen.meses} meses (${esc(D.examen.desde || "")} a ${esc(D.examen.hasta || "")}) con ${D.examen.enlaces} enlaces distintos «a fecha» (${D.examen.enlaces_hist ?? "—"} en ${D.examen.leidos_hist ?? "—"} 10-K desde 2015): diferencial medio mensual ${sgn(D.examen.media, 2)} % (t ${nf(D.examen.t, 2)}; aciertos ${D.examen.aciertos} %).`} Criterio fijado antes de mirar: diferencial > 0 con t ≥ 2, al menos 60 meses y 10 enlaces.</p>
      <div class="method keep">${esc(D.examen.regla || "")} Base: Cohen y Frazzini (2008). Aunque aprobara, la red sigue siendo solo contexto.</div></section>` : ""}
    <div class="rsk-exp"><p><b>De dónde sale.</b> Las empresas de EE. UU. deben declarar en su informe anual (10-K) los clientes que suponen el 10 % o más de sus ventas. Se buscan en la SEC las frases del tipo «sales to Nvidia accounted for…» en los 10-K de los últimos 18 meses, solo de empresas del universo, y se toma el porcentaje del último ejercicio. Se muestra la frase de origen y el enlace al documento.</p>
      <p><b>Límites.</b> Solo EE. UU.; muchas empresas no nombran al cliente («Cliente A») y no se pueden enlazar (${D.n_sin_enlace ?? "—"} de ${D.n_leidos ?? "—"} 10-K leídos no dieron enlace); los proveedores europeos y asiáticos no declaran así. El efecto de arrastre (los proveedores reaccionan con retraso a sus clientes) se examina en el Ra4; hasta entonces no es una señal.${D.pendientes ? ` Quedan ${D.pendientes} 10-K por leer: se completan en las próximas actualizaciones.` : ""}</p></div>
    <div class="method keep">Datos del ${fmtDate(D.generado?.slice(0, 10))} · ${esc(D.fuente || "")}${D.errores?.length ? ` · incidencias: ${D.errores.length}` : ""}</div>`;
}
H.handlers.push((t) => {
  const b = t.closest("[data-redg]");
  if (!b) return false;
  R.g = b.dataset.redg; H.store.set("red_g", R.g); H.render(); return true;
});
H.modules.contagio = render;
window.SCRRed = { ensure, data: () => R.d };
})();
