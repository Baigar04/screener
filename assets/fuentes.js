/* Screener · Investigación › Fuentes (bloque 6). Datos: data/fuentes.json (scripts/fetch_fuentes.py; lista curada en scripts/datos/fuentes.json).
   Qué leer, escuchar y ver, con nivel de fiabilidad, lo último publicado y el vídeo de la semana por regla fija. Solo enlaces y títulos. */
(() => {
"use strict";
const H = window.SCR;
const { esc, fmtDate } = H;
const R = { d: undefined, loading: false, tipo: H.store.get("fu_tipo", "todos"), sector: H.store.get("fu_sector", "todos") };

async function ensure() {
  if (R.loading || R.d !== undefined) return;
  R.loading = true;
  try { const r = await fetch(`data/fuentes.json?t=${Date.now()}`, { cache: "no-store" }); R.d = r.ok ? await r.json() : null; } catch { R.d = null; }
  R.loading = false;
  if (H.S.view === "fuentes") H.render();
}
const NIV = { A: "ok", B: "te", C: "nu" };
const TIPO = { oficial: "Oficial", boletin: "Boletín", podcast: "Pódcast", video: "Vídeo" };
const SECT = { general: "General y macro", tecnologia: "Tecnología", energia: "Energía", salud: "Salud", finanzas: "Finanzas" };
const nivel = (f) => `<span class="ui-pill ${NIV[f.nivel]}" data-tip="${esc({ A: "Fuente primaria u organización con proceso editorial", B: "Analista con método explícito y trayectoria verificable", C: "Opinión útil sin método explícito o con conflicto de interés" }[f.nivel])}">${f.nivel}</span>${f.estrella ? ' <span class="fu-star" data-tip="Publica el dato original">★</span>' : ""}`;

function video(k, v) {
  return `<div class="fu-v"><div class="fu-vh">${esc(SECT[k])}</div>${v ? `<a href="${esc(v.url)}" target="_blank" rel="noopener" class="fu-vt">${esc(v.titulo)} ↗</a>
    <div class="hint">${esc(v.fuente)} · nivel ${esc(v.nivel)} · ${fmtDate(v.fecha.slice(0, 10))}</div>${v.resumen ? `<div class="fu-vr">${esc(v.resumen)}</div>` : ""}` : '<div class="hint">Sin vídeo de nivel A o B esta semana.</div>'}</div>`;
}

function render() {
  ensure();
  const D = R.d;
  const head = `<div class="pg-head"><h1>Fuentes</h1><div class="pg-sub">Qué leer, escuchar y ver para seguir los mercados, con su nivel de fiabilidad y lo último que han publicado. Solo títulos y enlaces a la fuente original.</div></div>`;
  if (D === undefined) return head + `<div class="skel" style="height:420px"></div>`;
  if (!D?.fuentes?.length) return head + `<div class="err-box">Las fuentes se publican con la próxima actualización.</div>`;
  const VS = D.video_semana || {};
  const F = D.fuentes.filter((f) => (R.tipo === "todos" || f.tipo === R.tipo) && (R.sector === "todos" || f.sector === R.sector));
  const ord = { A: 0, B: 1, C: 2 };
  F.sort((a, b) => ord[a.nivel] - ord[b.nivel] || (b.items?.[0]?.[0] || "").localeCompare(a.items?.[0]?.[0] || ""));
  const chips = (key, vals, cur) => `<div class="chips">${[["todos", "Todos"], ...vals].map(([k, n]) => `<button class="chip${cur === k ? " on" : ""}" data-fu${key}="${k}">${esc(n)}</button>`).join("")}</div>`;
  const filas = F.map((f) => {
    const it = (f.items || []).map((x) => `<li><span class="hint num">${fmtDate(x[0].slice(0, 10))}</span> <a href="${esc(x[2])}" target="_blank" rel="noopener">${esc(x[1])}</a></li>`).join("");
    const est = f.estado === "ok" ? (f.items?.length ? "" : `<span class="hint">Nada en los últimos 30 días (último: ${f.ultimo ? fmtDate(f.ultimo) : "—"})</span>`)
      : f.estado === "solo enlace" ? '<span class="hint">Sin lectura automática: abre la web.</span>'
      : `<span class="neg">No responde${f.revisar ? " (3 veces seguidas: revisar)" : ""}</span>`;
    return `<section class="fu-c"><div class="fu-h">${nivel(f)}<a href="${esc(f.web)}" target="_blank" rel="noopener" class="fu-n">${esc(f.nombre)} ↗</a><span class="tag">${esc(TIPO[f.tipo] || f.tipo)}</span><span class="tag">${esc(SECT[f.sector] || f.sector)}</span>${f.idioma === "es" ? '<span class="tag">ES</span>' : ""}</div>
      <div class="fu-p">${esc(f.por_que || "")}</div>${it ? `<details class="ui-det"><summary>Lo último (${f.items.length})</summary><ul class="fu-l">${it}</ul></details>` : ""}${est}</section>`;
  }).join("");
  return `${head}
    <section class="fbox"><header><h2>Vídeo de la semana</h2><span class="fbox-r">regla fija: el más reciente de 7 días, nivel A y si no, B</span></header><div class="fu-vs">${Object.keys(SECT).map((k) => video(k, VS[k])).join("")}</div></section>
    <div class="fu-f">${chips("tipo", Object.entries(TIPO), R.tipo)}${chips("sector", Object.entries(SECT), R.sector)}</div>
    <div class="fu-g">${filas || '<div class="hint">Ninguna fuente con ese filtro.</div>'}</div>
    <div class="rsk-exp"><p><b>Niveles.</b> <b>A</b>: fuente primaria u organización con proceso editorial y corrección pública de errores. <b>B</b>: analista o divulgador con método explícito y trayectoria verificable. <b>C</b>: opinión útil sin método explícito o con conflicto de interés evidente (se lee para saber qué se dice, no como dato). <b>★</b>: publica el dato original. Los niveles son un criterio de lectura, no un examen, y no influyen en ninguna cifra del screener.</p>
      <p><b>Cómo se actualiza.</b> Cada día se comprueba cada fuente (su feed oficial, el directorio de Apple Podcasts o el feed de su canal de vídeo) y se muestran las piezas de los últimos 30 días. La lista es fija: una fuente que no responde tres veces seguidas se marca para revisar y no se cambia sin consultarlo.</p></div>
    <div class="method keep">Comprobado el ${fmtDate(D.generado?.slice(0, 10))} · responden ${D.ok} de ${D.total} fuentes con lectura automática.</div>`;
}
H.handlers.push((t) => {
  const a = t.closest("[data-futipo]"), b = t.closest("[data-fusector]");
  if (a) { R.tipo = a.dataset.futipo; H.store.set("fu_tipo", R.tipo); H.render(); return true; }
  if (b) { R.sector = b.dataset.fusector; H.store.set("fu_sector", R.sector); H.render(); return true; }
  return false;
});
H.modules.fuentes = render;
window.SCRFuentes = { ensure, data: () => R.d };
})();
