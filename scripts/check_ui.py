#!/usr/bin/env python3
"""Prueba de interfaz con el sitio ya preparado y los datos reales (en el workflow, solo al subir cambios).

Uso: python scripts/check_ui.py _site
Comprueba en Chrome sin pantalla:
  · Fase 1.6: #/empresa/NVDA abre la ficha a pantalla completa; «atrás» la cierra y vuelve a la sección anterior.
  · Fase 1.7: las 7 secciones a ≤ 2 clics desde cualquier otra, 4 áreas en la barra, modos Compacto/Explicado
    y, a 390 px de ancho, sin desbordes horizontales en ninguna sección.
  · Errores de JavaScript en cada sección.
Imprime OK/FALLA por comprobación y termina con error si alguna falla.
"""
import functools
import json
import http.server
import os
import shutil
import sys
import threading

from playwright.sync_api import sync_playwright

SITE = sys.argv[1] if len(sys.argv) > 1 else "_site"
CHROME = os.environ.get("CHROME") or shutil.which("google-chrome") or shutil.which("chromium")
RESULTS = []


def check(name, ok, detail=""):
    ok = bool(ok)
    RESULTS.append(ok)
    print(f"{'OK   ' if ok else 'FALLA'} {name}{' · ' + detail if detail else ''}", flush=True)


def serve(folder):
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    h = functools.partial(Quiet, directory=folder)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), h)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{srv.server_port}/index.html"


def fichas(pg, base):
    pg.goto(base + "#/empresa/NVDA")
    pg.wait_for_function("window.SCRFichaSym && window.SCRFichaSym() === 'NVDA'", timeout=60000)
    page = pg.evaluate("!document.getElementById('drawer').classList.contains('on') && !!document.querySelector('#view .fp-head h1')")
    check("#/empresa/NVDA abre la ficha como página", page, pg.inner_text("#view .fp-head h1")[:60])
    # navegación interna: sección → ficha → atrás
    pg.goto(base + "#/screener")
    pg.wait_for_selector("[data-sym]", timeout=60000)
    sym = pg.get_attribute("[data-sym]", "data-sym")
    pg.click(f"[data-sym='{sym}']")
    pg.wait_for_function(f"window.SCRFichaSym() === {sym!r}", timeout=30000)
    check("clic en una fila → enlace propio", pg.url.endswith("#/empresa/" + sym), pg.url.split("#")[1])
    pg.go_back()
    pg.wait_for_timeout(800)
    check("«atrás» vuelve al screener", pg.url.endswith("#/screener") and pg.evaluate("!window.SCR.S.ficha"), pg.url.split("#")[1])
    pg.go_forward()
    pg.wait_for_function(f"window.SCRFichaSym() === {sym!r}", timeout=30000)
    check("«adelante» la vuelve a abrir", True)


AREAS = {"hoy": "hoy", "pulso": "mercado", "sectores": "mercado", "adelantarse": "mercado", "riesgo": "contexto", "escenarios": "contexto",
         "screener": "screener", "comparar": "screener", "smart": "screener", "seguimiento": "cartera", "carteras": "cartera",
         "laboratorio": "investigacion", "diario": "investigacion", "fuentes": "investigacion", "radar": "investigacion", "contagio": "investigacion", "geopolitica": "investigacion"}


def navegacion(pg, base):
    pg.goto(base + "#/pulso")
    pg.wait_for_timeout(1500)
    n = pg.locator("#nav button").count()
    check("barra con 6 áreas", n == 6, f"{n} botones")
    worst = 0
    for start in ("pulso", "smart", "laboratorio"):
        for v, area in AREAS.items():
            pg.goto(base + "#/" + start)
            pg.wait_for_timeout(300)
            clicks = 0
            pg.click(f"#nav button[data-area={area}]")
            clicks += 1
            pg.wait_for_timeout(300)
            if not pg.url.endswith("#/" + v):
                pg.click(f"[data-sub={v}]")
                clicks += 1
                pg.wait_for_timeout(300)
            if not pg.url.endswith("#/" + v):
                clicks = 99
            worst = max(worst, clicks)
    check("cualquier sección a ≤ 2 clics desde cualquier otra", worst <= 2, f"máximo {worst}")
    pg.click("#gear")
    pg.click("#level button[data-mode=c]")
    c = pg.evaluate("document.documentElement.dataset.mode")
    pg.click("#level button[data-mode=x]")
    x = pg.evaluate("document.documentElement.dataset.mode")
    check("ajustes: tema", pg.locator("#theme").is_visible())
    pg.keyboard.press("Escape")
    check("2 modos (Compacto / Explicado)", pg.locator("#level button").count() == 2 and c == "c" and x == "x")


def movil(pg, base):
    pg.set_viewport_size({"width": 390, "height": 844})
    bad = []
    for v in AREAS:
        pg.goto(base + "#/" + v)
        pg.wait_for_timeout(2500)
        sw = pg.evaluate("document.documentElement.scrollWidth")
        if sw > 391:
            bad.append(f"{v} ({sw} px)")
    check("sin desbordes a 390 px", not bad, ", ".join(bad) or f"{len(AREAS)} secciones")
    for v in ("hoy", "screener", "empresa/AAPL"):
        pg.goto(base + "#/" + v)
        pg.wait_for_timeout(2500)
        hit = pg.evaluate("(() => { const e = document.elementFromPoint(195, 300); return !!(e && e.closest('#view')); })()")
        nh = pg.evaluate("document.getElementById('nav').getBoundingClientRect().height")
        check(f"móvil: contenido visible en #/{v} (barra inferior de {nh:.0f} px)", hit and nh < 100)
    vis = pg.evaluate("[...document.querySelectorAll('#nav button')].filter(b => b.getBoundingClientRect().width > 0).length")
    check("móvil: 6 accesos en la barra inferior", vis == 6, f"{vis}")
    pg.set_viewport_size({"width": 1366, "height": 900})


def fase2(pg, base):
    """Fase 2 (1.ª tanda): amplitud y liquidez, nota explicable, «qué ha cambiado» y comparador con percentiles."""
    pg.goto(base + "#/pulso")
    pg.wait_for_selector("#amplitud", timeout=30000)
    pg.wait_for_timeout(1500)
    txt = pg.text_content("#view")
    check("Pulso: amplitud con datos", "Sobre su media de 50 sesiones" in txt, "sin datos" if "Sin datos de amplitud" in txt else "")
    check("Pulso: liquidez neta de la Fed", "Liquidez neta de la Fed" in txt and "Sin datos de liquidez" not in txt)
    pg.goto(base + "#/empresa/MSFT")
    pg.wait_for_function("window.SCRFichaSym && window.SCRFichaSym() === 'MSFT'", timeout=60000)
    pg.wait_for_timeout(2500)
    pg.goto(base + "#/empresa/MSFT/cuentas")
    pg.wait_for_timeout(2500)
    check("ficha: «por qué esta nota»", pg.locator("#view .sc-why .why-row").count() >= 4)
    check("ficha: percentiles en su sector", "Percentiles en su sector" in pg.text_content("#view"))
    pg.goto(base + "#/screener")
    pg.wait_for_selector("[data-act=changes]", timeout=30000)
    pg.click("[data-act=changes]")
    pg.wait_for_timeout(800)
    t = pg.text_content("#view")
    check("screener: «qué ha cambiado»", "Más suben de nota" in t or "segunda actualización" in t, "frente a la sesión anterior" if "Más suben" in t else "aún sin sesión anterior")
    pg.goto(base + "#/comparar/AAPL,MSFT,NVDA")
    pg.wait_for_selector("table.cmp", timeout=30000)
    pills = pg.locator("table.cmp .pp").count()
    check("comparador por enlace con percentiles", pg.locator("table.cmp thead th a").count() == 3 and pills > 20, f"{pills} percentiles")


def tanda2(pg, base):
    """Fase 2 (2.ª tanda): «Hoy», directivos, fechas del smart money y factores académicos."""
    pg.goto(base + "#/hoy")
    pg.wait_for_timeout(4000)
    pg.evaluate("document.querySelectorAll('.hoy-more').forEach(d => d.open = true)")
    t = pg.text_content("#view")
    check("«Hoy»: secciones", all(x in t for x in ("Qué ha cambiado", "Tus avisos", "Empresas a investigar", "Tus valores", "Lectura del día", "Próximos resultados", "Smart money", "Tu Diario", "Pulso del mercado", "Copia de seguridad")))
    check("«Hoy»: estado de los datos", "validación" in t or "no pasaron" in t, t.split("\n")[0][:80])
    with pg.expect_download(timeout=10000) as dl:
        pg.click("[data-bk=down]")
    check("copia de seguridad descargable", dl.value.suggested_filename.startswith("screener-copia-"), dl.value.suggested_filename)
    pg.goto(base + "#/smart")
    pg.wait_for_selector("[data-smtab=directivos]", timeout=30000)
    pg.click("[data-smtab=gestores]")
    pg.wait_for_timeout(800)
    check("smart money: fechas de cartera y publicación", "Cartera a" in pg.text_content("#view") and "Desfase" in pg.text_content("#view"))
    pg.click("[data-smtab=directivos]")
    pg.wait_for_timeout(2500)
    n = pg.locator("#view table tbody tr").count()
    check("smart money: directivos (formulario 4)", n >= 1, f"{n} filas")
    pg.goto(base + "#/empresa/AAPL/cuentas")
    pg.wait_for_function("window.SCRFichaSym && window.SCRFichaSym() === 'AAPL'", timeout=60000)
    pg.wait_for_timeout(2500)
    check("ficha: factores académicos (SEC)", "Factores académicos" in pg.text_content("#view"), "con datos" if "F-score" in pg.text_content("#view") else "sin datos SEC aún")


def fase5(pg, base):
    """Fase 5: cabecera con 4 áreas, migas de pan, barra lateral de secciones y enlaces antiguos."""
    pg.set_viewport_size({"width": 1366, "height": 900})
    pg.goto(base + "#/smart")
    pg.wait_for_timeout(1500)
    crumbs = pg.inner_text("#crumbs")
    check("migas de pan", "Screener" in crumbs and "Smart money" in crumbs, crumbs.replace("\n", " "))
    side = [b.inner_text().strip() for b in pg.locator("#side button").all()]
    check("barra lateral con las secciones del área", side == ["Screener", "Comparar", "Smart money"], " · ".join(side))
    for old in ("#/carteras", "#/laboratorio", "#/pulso"):
        pg.goto(base + old)
        pg.wait_for_timeout(800)
    check("enlaces antiguos siguen funcionando", pg.evaluate("window.SCR.S.view") == "pulso")
    pg.goto(base)
    pg.wait_for_timeout(1500)
    check("tema oscuro por defecto", pg.evaluate("getComputedStyle(document.body).backgroundColor") == "rgb(13, 15, 18)")


FSECS = ["informe", "fundamentos", "evidencia"]
FTABS = ["informe", "grafico", "cuentas", "movimientos", "comparables", "evidencia"]


def fase6(pg, base):
    """Fase 6 (R2: 6 apartados, el Informe como portada): ficha 2.0 (fase 3: Riesgo y escenarios), tarjetas con fuente y fecha, migas «Screener / Empresas / X»."""
    pg.set_viewport_size({"width": 1440, "height": 900})
    for sym in ("AAPL", "SAN.MC"):
        pg.goto(base + "#/empresa/" + sym + "/cuentas")
        pg.wait_for_selector("#view .f3 .fs", timeout=60000)
        pg.wait_for_timeout(1500)
        side = [b.get_attribute("data-fsec") for b in pg.locator("#side button").all()]
        crumbs = pg.text_content("#crumbs")
        check(f"{sym}: barra lateral con las 3 pestañas (Decisión · Fundamentos · Evidencia)", side == FSECS, " · ".join(x or "?" for x in side))
        check(f"{sym}: migas Screener / Empresas / empresa y área Screener", "Empresas" in crumbs and pg.get_attribute("#nav .on", "data-area") == "screener", crumbs.strip()[:80])
        srcs = [x.text_content() for x in pg.locator("#view .fs > h3 > span").all()]
        check(f"{sym}: bloques con fuente y fecha", sum(any(m in t for m in ("SEC", "Yahoo")) for t in srcs) >= 2 and pg.locator("#view .fsrc").count() >= 1, " · ".join(srcs[:3]))
        t = pg.text_content("#view")
        need = ("Datos clave", "Calidad del dato", "Nota de ordenación", "Próximos eventos", "Crecimiento reciente", "Márgenes")
        check(f"{sym}: Cuentas en tres columnas y lectura en tres partes", all(x in t for x in need) and ("Cuenta de resultados" in t or "Cuentas anuales" in t), ", ".join(x for x in need if x not in t))
        check(f"{sym}: cabecera con precio y titular", pg.locator("#view .fh .fh-p").count() == 1, (pg.text_content("#view .fh-tesis") or "sin titular")[:80] if pg.locator("#view .fh-tesis").count() else "sin titular")
        if sym == "AAPL":
            sec = "Último 10-Q presentado" in pg.text_content("#status") or "Último 10-K presentado" in pg.text_content("#status")
            check("AAPL: trimestres SEC en la ficha", sec, pg.text_content("#status").strip()[:80] if sec else "sin trimestres SEC aún (llegan con la caché v3)")
        bad = []
        for k in FTABS:
            pg.goto(base + f"#/empresa/{sym}/{k}")
            pg.wait_for_timeout(1500)
            if pg.evaluate("window.SCR.S.ficha && window.SCR.S.ficha.tab") != k or "No se pudo dibujar" in pg.text_content("#view"):
                bad.append(k)
        pg.click("#side [data-fsec=fundamentos]")
        pg.wait_for_timeout(1200)
        if pg.evaluate("window.SCR.S.ficha && window.SCR.S.ficha.tab") != "cuentas" or pg.locator("#view .fp-sub .chip").count() != 4:
            bad.append("fundamentos (sub-apartados)")
        check(f"{sym}: las pestañas y sub-apartados abren sin error", not bad, ", ".join(bad))
    pg.goto(base + "#/empresa/AAPL/tesis")
    pg.wait_for_timeout(1500)
    check("enlace antiguo #/empresa/X/tesis → Cuentas y valoración", pg.evaluate("window.SCR.S.ficha && window.SCR.S.ficha.tab") == "cuentas")
    pg.set_viewport_size({"width": 390, "height": 844})
    bad = []
    for k in ("informe", "cuentas", "comparables", "movimientos"):
        pg.goto(base + f"#/empresa/AAPL/{k}")
        pg.wait_for_timeout(2500)
        sw = pg.evaluate("document.documentElement.scrollWidth")
        if sw > 391:
            bad.append(f"{k} ({sw} px)")
    check("ficha sin desbordes a 390 px", not bad, ", ".join(bad))
    pg.set_viewport_size({"width": 1366, "height": 900})


def fase7(pg, base):
    """Fase 7: diario de decisiones (registrar desde la ficha, medir, anular) y registro inmutable. Usa un navegador limpio."""
    pg.set_viewport_size({"width": 1366, "height": 900})
    pg.goto(base + "#/diario")
    pg.evaluate("localStorage.removeItem('diario')")
    pg.goto(base + "#/empresa/MSFT")
    pg.wait_for_selector("#view .fp-act [data-dnew]", timeout=60000)
    pg.click("#view .fp-act [data-dnew]")
    pg.wait_for_selector("#drawer [data-ddec=comprar]", timeout=10000)
    pg.click("#drawer [data-dsave]")
    check("diario: no guarda sin decisión ni motivo", "Elige la decisión" in pg.text_content("#dmsg"))
    pg.click("#drawer [data-ddec=comprar]")
    pg.click("#drawer [data-dhz=medio]")
    pg.fill("#dmot", "Prueba automática de la interfaz")
    pg.click("#drawer [data-dsave]")
    pg.wait_for_timeout(800)
    saved = pg.evaluate("JSON.parse(localStorage.getItem('diario') || '[]')")
    ok = len(saved) == 1 and saved[0]["sym"] == "MSFT" and saved[0]["p0"] and saved[0]["fp"]
    check("diario: decisión guardada con precio y cierre del día", ok, f"{saved[0]['dec']} a {saved[0]['p0']} ({saved[0]['fp']})" if saved else "nada")
    check("ficha: «Tu investigación» muestra la decisión", "Última decisión" in pg.text_content("#view") and "Comprar" in pg.text_content("#view"))
    pg.goto(base + "#/diario")
    pg.wait_for_selector("table.dtab", timeout=30000)
    pg.wait_for_timeout(2000)
    t = pg.text_content("#view")
    check("diario: sección en Investigación con tabla y KPIs", "Decisiones registradas" in t and "Acierto a 3 meses" in t and pg.get_attribute("#nav .on", "data-area") == "investigacion")
    check("diario: notas de carteras integradas", "Notas de tus carteras" in t)
    check("registro inmutable visible", "Registro inmutable" in pg.text_content("#status") and ("íntegra" in t or "próxima actualización" in t), pg.text_content("#status").strip()[:80])
    pg.click("[data-danul]")
    pg.click("[data-danul]")
    pg.wait_for_timeout(500)
    an = pg.evaluate("JSON.parse(localStorage.getItem('diario'))[0].anulada")
    check("diario: anular deja la decisión a la vista", bool(an) and pg.locator("tr.anul").count() == 1)
    pg.evaluate("localStorage.removeItem('diario')")


def diseno1(pg, base):
    """Diseño A · entrega 1: tipografía propia, panel de trabajo, pestañas de sección y densidad."""
    pg.set_viewport_size({"width": 1440, "height": 900})
    pg.goto(base + "#/hoy")
    pg.wait_for_timeout(2500)
    pg.evaluate("document.fonts.ready")
    check("tipografía IBM Plex cargada", pg.evaluate("document.fonts.check(\"13px 'IBM Plex Sans'\") && [...document.fonts].some(f => f.family.includes('IBM Plex Sans') && f.status === 'loaded')"))
    wsp = pg.text_content("#wsp") or ""
    check("panel de trabajo con la Watchlist", "Watchlist" in wsp and pg.evaluate("getComputedStyle(document.getElementById('wsp')).display") != "none")
    areas = [b.inner_text().strip() for b in pg.locator("#nav button").all()]
    check("seis áreas en la cabecera", areas == ["Hoy", "Mercado", "Contexto", "Screener", "Cartera", "Investigación"], " · ".join(areas))
    pg.goto(base + "#/pulso")
    pg.wait_for_timeout(1500)
    tabs = [b.inner_text().strip() for b in pg.locator(".tabsbar #side button").all()]
    check("pestañas de sección bajo la cabecera", len(tabs) >= 2 and tabs[0].startswith("Pulso"), " · ".join(tabs))
    pg.click("#gear")
    pg.click("#dens")
    d = pg.evaluate("document.documentElement.dataset.dens")
    pg.click("#dens")
    check("densidad compacta/amplia", d == "amplia" and pg.evaluate("document.documentElement.dataset.dens") == "compacta")
    pg.click("#gear")


def fase9(pg, base):
    """Fase 9: calidad del beneficio y balance en Resumen y Fundamentales (EE. UU. con SEC; Europa aproximado)."""
    pg.set_viewport_size({"width": 1440, "height": 900})
    pg.goto(base + "#/empresa/AAPL/cuentas")
    pg.wait_for_selector("#view .f3 .fs", timeout=60000)
    pg.wait_for_timeout(1000)
    t = pg.text_content("#view .f3c") or ""
    check("AAPL: calidad del beneficio en Cuentas", "Calidad del beneficio y balance" in t and "Conversión en caja" in t, t[-120:].replace("\n", " "))
    pg.goto(base + "#/empresa/AAPL/cuentas")
    pg.wait_for_timeout(2500)
    t = pg.text_content("#view") or ""
    n = pg.locator("#view .q3 tr").count()
    check("AAPL: bloque completo en Fundamentales", all(x in t for x in ("Calidad del beneficio", "Balance y liquidez", "Dilución", "Evolución anual")) and n >= 6, f"{n} métricas")
    check("AAPL: datos nuevos de la SEC (caja, intereses o acciones diluidas)", any(x in t for x in ("Cobertura de intereses", "Acciones diluidas, interanual", "Deuda neta")))
    pg.goto(base + "#/empresa/NVDA/fund")
    pg.wait_for_timeout(2500)
    t = pg.text_content("#view") or ""
    d = pg.evaluate("fetch('data/t/NVDA.json').then(r => r.json()).then(d => [(d.sec && d.sec.splits) || [], ((d.sec && d.sec.q) || []).map(x => [x[0], x[1], x[8], x[14], x[15]])])")
    print("    NVDA splits y trimestres (fin, presentado, BPA, acciones, factor):", d, flush=True)
    check("NVDA: split de 2024 detectado (BPA en la base actual)", "Splits (5 años)" in t and any(abs(sp[1] - 10) < 0.01 for sp in d[0]), str(d[0]))
    pg.goto(base + "#/empresa/SAN.MC/fund")
    pg.wait_for_timeout(2500)
    check("SAN.MC: bloque aproximado sin errores", "Calidad del beneficio y balance" in (pg.text_content("#view") or ""))


def grafico(pg, base):
    """Gráfico de la ficha (maqueta 14-nov): sin cuadrícula, leyenda sin titulares, carril de eventos con tarjeta al pasar."""
    pg.set_viewport_size({"width": 1440, "height": 900})
    pg.goto(base + "#/empresa/AAPL/grafico")
    pg.wait_for_selector(".cx-chart canvas", timeout=60000)
    pg.wait_for_timeout(2500)
    leg = pg.text_content(".cx-legend") or ""
    check("gráfico: leyenda sin titulares de noticias", "Resultados:" not in leg and "Noticia" not in leg and "AAPL" in leg, leg[:120])
    vis = pg.evaluate("[...document.querySelectorAll('.cx-lane .cx-g')].filter(g => g.style.display !== 'none').length")
    check("gráfico: carril de eventos con glifos", vis > 0, f"{vis} visibles")
    if vis:
        g = pg.locator(".cx-lane .cx-g:visible").last
        g.hover()
        pg.wait_for_timeout(400)
        check("gráfico: tarjeta del día al pasar el ratón", pg.locator(".cx-card:not([hidden])").count() == 1, (pg.text_content(".cx-card") or "")[:100])
    check("gráfico: selector de eventos", pg.locator(".cx-evdd [data-cx-ev]").count() == 5)
    for size in ("", "l"):   # el cursor del gráfico debe coincidir con el ratón, también con «texto grande» (zoom)
        pg.evaluate(f"document.documentElement.dataset.size = '{size}'")
        pg.wait_for_timeout(600)
        b = pg.locator(".cx-chart").bounding_box()
        pg.mouse.move(b["x"] + 400, b["y"] + 150)
        pg.wait_for_timeout(300)
        pt = pg.evaluate("window.SCRChartLastPt")
        # el punto del gráfico está en píxeles propios del gráfico: con zoom efectivo 1 debe ser 400 ± 3
        check(f"gráfico: cursor alineado con el ratón (texto {'grande' if size else 'normal'})", bool(pt) and abs(pt["x"] - 400) <= 3, str(pt))
    pg.evaluate("document.documentElement.dataset.size = ''")
    try:
        import base64
        b = pg.locator(".cx").first.screenshot(type="jpeg", quality=55)
        print("CAPTURA_GRAFICO " + base64.b64encode(b).decode(), flush=True)
    except Exception as e:  # noqa: BLE001
        print("captura:", e)


def ranking(pg, base):
    """Smart money · más compradas y vendidas (13F del trimestre, directivos y Congreso a 30 días) y universo ampliado."""
    pg.set_viewport_size({"width": 1440, "height": 900})
    pg.goto(base + "#/smart")
    pg.wait_for_selector("[data-smtab=ranking]", timeout=30000)
    pg.click("[data-smtab=ranking]")
    pg.wait_for_timeout(3000)
    t = pg.text_content("#view") or ""
    n = pg.locator("#view table.rk tbody tr").count()
    check("ranking: tres bloques con compradas y vendidas", all(x in t for x in ("Superinversores", "Directivos", "Congreso de EE. UU.", "Más compradas", "Más vendidas")) and n >= 10, f"{n} filas")
    pg.goto(base + "#/hoy")
    pg.wait_for_timeout(3000)
    check("«Hoy»: resumen del ranking", "Más compradas · superinversores" in (pg.text_content("#view") or ""))
    regs = pg.evaluate("(window.SCRUni ? window.SCRUni() : []).reduce((a, r) => (a[r.region] = (a[r.region] || 0) + 1, a), {})")
    idx = pg.evaluate("(window.SCRUni ? window.SCRUni() : []).reduce((a, r) => { (r.indices || []).forEach((i) => a[i] = (a[i] || 0) + 1); return a; }, {})")
    print("    regiones:", regs, "· índices:", idx, flush=True)
    check("universo ampliado: S&P 600, FTSE 250, Mercado Continuo y Latinoamérica", all(idx.get(k, 0) > 0 for k in ("S&P 600", "FTSE 250", "Mercado Continuo", "ADR Latinoamérica")) and regs.get("Latinoamérica", 0) > 0,
          str(idx))
    check("universo fase 4: Nikkei 225, KOSPI 200, Taiwán, pequeñas de EE. UU. y temáticos", all(idx.get(k, 0) > 0 for k in ("Nikkei 225", "KOSPI 200", "Taiwán 100 (mayores, Yahoo)", "Pequeñas EE. UU. (≈ Russell 2000)")) and any(k.startswith("Temático:") for k in idx), str({k: v for k, v in idx.items() if k.startswith(("Nikkei", "KOSPI", "Taiwán", "Pequeñas", "Temático"))}))


def riesgo(pg, base):
    """Fase 1 de la hoja definitiva: Mercado › Riesgo (termómetro, señales con fuente, ciclo IA, historial) y franja en «Hoy»."""
    pg.set_viewport_size({"width": 1440, "height": 900})
    pg.goto(base + "#/riesgo")
    try:
        pg.wait_for_selector(".rsk-gauge", timeout=30000)
    except Exception:  # noqa: BLE001
        check("riesgo: termómetro", False, "sin .rsk-gauge (¿falta data/risk.json?)")
        return
    t = pg.text_content("#view") or ""
    n = pg.locator("#view table.rsk-t tbody tr:not(.rsk-grp)").count()
    check("riesgo: termómetro, precisión y veredicto", all(x in t for x in ("Termómetro", "Precisión", "Examen")) and ("Validado" in t or "Sin ventaja demostrada" in t))
    check("riesgo: señales con fuente y peso", n >= 15 and "Fed" in t and "FRED" in t, f"{n} filas")
    check("riesgo: ciclo IA con fase", any(f in t for f in ("Expansión", "Euforia", "Digestión", "Contracción")) and "SEC" in t)
    check("riesgo: historial «¿Ha funcionado antes?»", "¿Ha funcionado antes?" in t and "de " in t)
    w = pg.evaluate("document.querySelector('.rsk-bot').scrollWidth <= document.querySelector('.rsk-bot').clientWidth + 2")
    check("riesgo: sin desbordes a 1440 px", w)
    nchips = pg.locator("[data-rskseg]").count()
    check("riesgo: selector con las bolsas principales", nchips >= 8, f"{nchips} bolsas")
    lect = pg.locator(".rsk-top .ui-lect p").count()
    conj = pg.text_content(".rsk-read") or ""
    check("riesgo: lectura del termómetro y lectura conjunta", lect == 3 and "Qué vigilar" in conj and "Qué cambiaría" in conj)
    alt = pg.evaluate("[...document.querySelectorAll('[data-rskseg]')].map(b => b.dataset.rskseg).find(k => !document.querySelector(`[data-rskseg='${k}']`).classList.contains('on'))")
    if alt:
        pg.click(f"[data-rskseg='{alt}']")
        pg.wait_for_timeout(600)
        h = pg.text_content(".rsk-top h3") or ""
        nm = pg.text_content(f"[data-rskseg='{alt}']") or ""
        check("riesgo: elegir otra bolsa cambia el detalle y la lectura", nm.strip() in h and nm.strip() in (pg.text_content(".rsk-read .ui-conj h3") or ""), h)
        pg.click(f"[data-rskseg='{alt}']")
        pg.wait_for_timeout(400)
    pg.goto(base + "#/hoy")
    pg.wait_for_timeout(2500)
    check("«Hoy»: franja de riesgo solo con las bolsas validadas (fase 4)", pg.locator(".hoy-riesgo").count() == 1 and pg.locator(".hoy-riesgo .hr-c").count() >= 1 and "Validado" in (pg.text_content(".hoy-riesgo") or ""))
    pg.set_viewport_size({"width": 390, "height": 844})
    pg.goto(base + "#/riesgo")
    pg.wait_for_timeout(2000)
    check("riesgo: móvil sin desborde horizontal", pg.evaluate("document.documentElement.scrollWidth") <= 392)


def geopolitica(pg, base):
    """Fase 2: Contexto › Geopolítica (pistas, GPR, países, sensibilidad, eventos, rearme, lectura conjunta)."""
    pg.set_viewport_size({"width": 1440, "height": 900})
    pg.goto(base + "#/geopolitica")
    try:
        pg.wait_for_selector(".geo-kpis", timeout=30000)
    except Exception:  # noqa: BLE001
        check("geopolítica: página", False, "sin .geo-kpis (¿falta data/geo.json?)")
        return
    t = pg.text_content("#view") or ""
    check("geopolítica: pistas, GPR y países", "Pistas activas" in t and "Por país" in t and pg.locator(".geo-k").count() >= 3)
    check("geopolítica: sensibilidad, eventos y rearme con fuente", all(x in t for x in ("Sensibilidad", "Escaladas", "Rearme europeo", "Agencia Europea de Defensa")))
    check("geopolítica: lectura conjunta", "Lectura conjunta" in t and "Qué vigilar" in t)
    check("geopolítica: en el área Contexto", "Geopolítica" in (pg.text_content(".tabsbar") or ""))
    pg.set_viewport_size({"width": 390, "height": 844})
    pg.wait_for_timeout(800)
    check("geopolítica: móvil sin desborde horizontal", pg.evaluate("document.documentElement.scrollWidth") <= 392)


def escenarios(pg, base):
    """Fase 3: Cartera › Escenarios (propuesta, escenarios, mapa de calor, divisas) y Ficha › Riesgo y escenarios."""
    pg.set_viewport_size({"width": 1440, "height": 900})
    uni = pg.evaluate("fetch('data/universe.json').then(r => r.json()).then(u => u.filas.slice(0, 6).map(r => r.sym))")
    pg.goto(base + "#/hoy")
    pg.evaluate("(s) => localStorage.setItem('seguimiento', JSON.stringify(s))", uni)
    pg.goto(base + "#/escenarios")
    pg.reload()
    try:
        pg.wait_for_selector(".st-hm", timeout=40000)
    except Exception:  # noqa: BLE001
        check("escenarios: página", False, "sin mapa de calor (¿falta data/stress.json?)")
        return
    pg.wait_for_timeout(2500)
    t = pg.text_content("#view") or ""
    check("escenarios: indicadores, propuesta y alternativas", all(x in t for x in ("Peor escenario", "CVaR", "Propuesta", "Por qué", "Invalida si", "Alternativas evaluadas")))
    check("escenarios: cartera frente al índice, peor caso y mapa", "Quién explica el peor caso" in t and pg.locator(".st-hm tbody tr").count() >= 4)
    check("escenarios: riesgo de divisas con coste de cubrir", "Riesgo de divisas" in t and "Cubrir / año" in t)
    check("escenarios: lectura conjunta", "Lectura conjunta" in t)
    check("escenarios: en el área Cartera", "Escenarios" in (pg.text_content(".tabsbar") or ""))
    pg.goto(base + f"#/empresa/{uni[0]}/riesgo")
    pg.wait_for_timeout(3500)
    t = pg.text_content("#view") or ""
    check("ficha: stress test con base y fiabilidad y estrés del balance", all(x in t for x in ("Stress test", "Base del cálculo", "Fiabilidad", "Estrés del balance")))
    check("ficha: probabilidad de acierto con examen, factores y fiabilidad", all(x in t for x in ("Probabilidad de acierto", "Tasa base", "Aportación de cada factor", "previsiones parecidas")) and ("Validada en el examen" in t or "Sin ventaja demostrada" in t))
    pg.set_viewport_size({"width": 390, "height": 844})
    pg.goto(base + "#/escenarios")
    pg.wait_for_timeout(3000)
    check("escenarios: móvil sin desborde horizontal", pg.evaluate("document.documentElement.scrollWidth") <= 392)


def r1(pg, base):
    """R1: textos plegables, una sola columna de contexto en «Hoy», cabecera de estado del riesgo y noticias desplegables."""
    pg.set_viewport_size({"width": 1440, "height": 900})
    pg.goto(base + "#/geopolitica")
    pg.wait_for_timeout(1500)
    pg.evaluate("""() => document.querySelector('#level button[data-mode="c"]')?.click()""")
    pg.wait_for_timeout(3000)
    n = pg.locator("#view details.ui-det").count()
    opened = pg.locator("#view details.ui-det[open]").count()
    check("R1: explicaciones plegadas en Compacto", n >= 3 and opened == 0, f"{n} desplegables, {opened} abiertos")
    check("R1: cabecera «Estado del riesgo» en Geopolítica", pg.locator("#view .ui-estado").count() == 1)
    syms = pg.evaluate("fetch('data/universe.json').then(r => r.json()).then(u => u.filas.slice(0, 4).map(r => r.sym))")
    pg.evaluate("(s) => { if (!JSON.parse(localStorage.getItem('seguimiento') || '[]').length) localStorage.setItem('seguimiento', JSON.stringify(s)); }", syms)
    pg.goto(base + "#/hoy")
    pg.reload()
    pg.wait_for_timeout(3500)
    th = " ".join(pg.locator(".hy-t th").all_text_contents())
    check("R1: «Hoy» con una sola columna de contexto", "Contexto" in th and "Estrés" not in th.replace("estrés", ""), th[:120])
    sym = pg.evaluate("fetch('data/universe.json').then(r => r.json()).then(u => u.filas[0].sym)")
    pg.goto(base + f"#/empresa/{sym}/movimientos")
    pg.wait_for_timeout(3500)
    nd = pg.locator("details.nw-d").count()
    check("R1: noticias desplegables en la ficha", nd >= 1 or "Sin noticias" in (pg.text_content("#view") or ""), f"{nd} noticias")


def fuentes(pg, base):
    """Bloque 6: Investigación › Fuentes con niveles, vídeo de la semana, filtros y enlaces a la fuente."""
    pg.set_viewport_size({"width": 1440, "height": 900})
    pg.goto(base + "#/fuentes")
    pg.wait_for_selector("#view .fu-g", timeout=60000)
    t = pg.text_content("#view") or ""
    n = pg.locator(".fu-c").count()
    check("Fuentes: lista con niveles", n >= 20 and "Vídeo de la semana" in t and "Niveles." in t, str(n))
    check("Fuentes: en el área Investigación", pg.locator('#nav [data-area="investigacion"].on').count() == 1)
    pg.click('[data-futipo="podcast"]')
    pg.wait_for_timeout(500)
    m = pg.locator(".fu-c").count()
    check("Fuentes: filtro por tipo", 0 < m < n, f"{m} de {n}")
    pg.click('[data-futipo="todos"]')
    check("Fuentes: enlaces externos a la fuente", pg.locator(".fu-c a[target=_blank]").count() >= 20)
    pg.set_viewport_size({"width": 390, "height": 844})
    pg.goto(base + "#/fuentes")
    pg.wait_for_timeout(2000)
    check("Fuentes: sin desborde a 390 px", pg.evaluate("document.documentElement.scrollWidth") <= 392)
    pg.set_viewport_size({"width": 1366, "height": 900})


def ra4(pg, base):
    """Ra4: exámenes publicados en Radar y Red, y bloque «Modas y dependencias» en el Informe."""
    pg.set_viewport_size({"width": 1440, "height": 900})
    pg.goto(base + "#/radar")
    pg.wait_for_selector("#view .rd-t", timeout=60000)
    t = pg.text_content("#view") or ""
    check("Ra4: examen en el Radar", "comprar en fase incipiente" in t.lower() and ("Sin ventaja demostrada" in t or "Supera el criterio" in t))
    pg.goto(base + "#/contagio")
    pg.wait_for_selector("#view .rd-chips", timeout=60000)
    t = pg.text_content("#view") or ""
    check("Ra4: examen en la Red", "siguen con retraso" in t and ("Sin ventaja demostrada" in t or "Supera el criterio" in t))
    sym = pg.evaluate("fetch('data/red.json').then(r => r.json()).then(d => { for (const g of d.gigantes) if (g.proveedores.length) return g.proveedores[0].sym; return 'AAPL'; })")
    pg.goto(base + "#/empresa/" + sym + "/evidencia")
    pg.wait_for_selector("#view .inf", timeout=60000)
    pg.wait_for_timeout(3500)
    t = pg.text_content("#view") or ""
    check(f"Ra4: Informe de {sym} con modas y dependencias", "Modas y dependencias" in t and "Exámenes (Ra4)" in t and "no cambia la nota" in t)


def contagio(pg, base):
    """Ra3: Contexto › Red de contagio: diagrama por gigante, tabla con frase de origen y enlace a la SEC; solo contexto."""
    pg.set_viewport_size({"width": 1440, "height": 900})
    pg.goto(base + "#/contagio")
    pg.wait_for_selector("#view .rd-chips", timeout=60000)
    pg.wait_for_timeout(800)
    t = pg.text_content("#view") or ""
    check("Red: los 7 gigantes", pg.locator(".rd-chips [data-redg]").count() == 7)
    check("Red: dice que es solo contexto", "no entra en ninguna nota" in t)
    con = pg.evaluate("fetch('data/red.json').then(r => r.json()).then(d => (d.gigantes.find(g => g.n) || {}).sym || null)")
    if con:
        pg.click(f'[data-redg="{con}"]')
        pg.wait_for_timeout(600)
        check("Red: diagrama con proveedores enlazados", pg.locator(".rd-net .rn[data-sym]").count() >= 1)
        check("Red: frase de origen y documento de la SEC", pg.locator(".rd-fr a[href*='sec.gov']").count() >= 1)
    pg.set_viewport_size({"width": 390, "height": 844})
    pg.goto(base + "#/contagio")
    pg.wait_for_timeout(2500)
    check("Red: sin desborde a 390 px", pg.evaluate("document.documentElement.scrollWidth") <= 392)
    pg.set_viewport_size({"width": 1366, "height": 900})


def radar(pg, base):
    """Ra1: Contexto › Radar de modas: temas con fase, semáforo, atención y cesta; detalle desplegable; solo contexto."""
    pg.set_viewport_size({"width": 1440, "height": 900})
    pg.goto(base + "#/radar")
    pg.wait_for_selector("#view .rd-t", timeout=60000)
    pg.wait_for_timeout(1000)
    t = pg.text_content("#view") or ""
    n = pg.locator(".rd-t .rd-row").count()
    check("Radar: tabla de temas", n >= 10, str(n))
    check("Radar: dice que es solo contexto", "no entra en ninguna nota" in t and "ninguna fase es una señal de compra" in t)
    check("Radar: en Investigación › Experimental (fase 5)", pg.locator('#nav [data-area="investigacion"].on').count() == 1 and pg.locator("#side .side-sep").count() == 1)
    pg.locator(".rd-t .rd-row").first.click()
    pg.wait_for_timeout(800)
    check("Radar: detalle del tema con cesta y gráfico", pg.locator(".rd-det").count() == 1 and pg.locator(".rd-det [data-sym]").count() >= 1)
    pg.set_viewport_size({"width": 390, "height": 844})
    pg.goto(base + "#/radar")
    pg.wait_for_timeout(2500)
    check("Radar: sin desborde a 390 px", pg.evaluate("document.documentElement.scrollWidth") <= 392)
    pg.set_viewport_size({"width": 1366, "height": 900})


def r4(pg, base):
    """R4: top 10 por plazo en la portada, con su regla, su evidencia y su seguimiento."""
    pg.set_viewport_size({"width": 1440, "height": 900})
    pg.goto(base + "#/hoy")
    pg.wait_for_selector("#view .hoy-more", timeout=60000)
    pg.evaluate("document.querySelectorAll('.hoy-more').forEach(d => d.open = true)")
    pg.wait_for_selector("#view .t10", timeout=60000)
    pg.wait_for_timeout(1500)
    t = pg.text_content("#view .t10") or ""
    check("R4: las tres listas en la portada", all(x in t for x in ("Corto · 3 meses", "Medio · 12 meses", "Largo · 3-5 años")), t[:120])
    n = pg.locator(".t10 .t10-l li [data-sym]").count()
    check("R4: hasta 30 valores enlazados a su ficha", 15 <= n <= 30, str(n))
    check("R4: ninguna lista se presenta con ventaja sin examen limpio", "sin ventaja demostrada" in t and "Apuesta razonada" in t and "con ventaja" not in t)
    check("R4: regla y evidencia desplegables", pg.locator(".t10 details.ui-det").count() >= 3)
    check("R4: seguimiento visible", "Seguimiento" in t or "frente a sus índices" in t)
    sym = pg.locator(".t10 .t10-l li [data-sym]").first.get_attribute("data-sym")
    pg.locator(".t10 .t10-l li [data-sym]").first.click()
    pg.wait_for_timeout(2500)
    check("R4: clic en un valor abre su ficha", pg.evaluate("window.SCR.S.ficha && window.SCR.S.ficha.sym") == sym, str(sym))
    pg.set_viewport_size({"width": 390, "height": 844})
    pg.goto(base + "#/hoy")
    pg.wait_for_timeout(3500)
    check("R4: portada sin desborde a 390 px", pg.evaluate("document.documentElement.scrollWidth") <= 392)
    pg.set_viewport_size({"width": 1366, "height": 900})


def r3(pg, base):
    """R3: horizonte largo con escenarios, apuesta razonada (rearme en la cesta de defensa) y PDF del Informe."""
    pg.set_viewport_size({"width": 1440, "height": 900})
    defensa = pg.evaluate("""Promise.all([fetch('data/geo.json').then(r => r.json()), fetch('data/universe.json').then(r => r.json())])
        .then(([g, u]) => { const s = new Set(u.filas.map(x => x.sym)); return ((g.defensa || {}).valores || []).find(x => s.has(x)) || null; })""")
    check("R3: hay un valor de la cesta de defensa en el universo", bool(defensa), str(defensa))
    banco = pg.evaluate("window.SCR && fetch('data/universe.json').then(r => r.json()).then(u => (u.filas.find(x => /bank/i.test(x.industria || '')) || {}).sym || null)")
    for sym in [x for x in ("AAPL", banco, defensa) if x]:
        pg.goto(base + "#/empresa/" + sym + "/evidencia")
        pg.wait_for_selector("#view .inf", timeout=60000)
        pg.wait_for_timeout(4000)
        t = pg.text_content("#view") or ""
        i = t.find("Largo · 3-5 años")
        largo = t[i:i + 400] if i >= 0 else ""
        ok = ("Escenarios, no probabilidad" in largo and "Base" in largo) or "No aplica" in largo or "Sin flujo positivo" in largo
        check(f"R3 {sym}: horizonte largo con escenarios o motivo", ok and "R3" not in largo[:40], largo[:120])
        check(f"R3 {sym}: apuesta razonada y botón de PDF", pg.locator("[data-apuesta]").count() == 1 and pg.locator("[data-infpdf]").count() == 1)
        if sym == banco:
            check(f"R3 {sym}: el método no se aplica a bancos", "No aplica a bancos" in largo)
        if sym == defensa:
            check(f"R3 {sym}: caso del rearme europeo con fuentes", "Rearme europeo" in t and "OTAN" in t)
            pg.click("[data-apuesta]")
            pg.wait_for_timeout(1200)
            d = pg.text_content("#drawer") or ""
            check("R3: la apuesta se abre en el Diario con su tesis", "Registrar apuesta razonada" in d and "Rearme europeo" in d)
            pg.keyboard.press("Escape")
    pg.goto(base + "#/empresa/AAPL/cuentas")
    pg.wait_for_timeout(4000)
    check("R3: Cuentas usa los mismos escenarios", "Margen de caja" in (pg.text_content("#view") or ""))
    pg.goto(base + "#/empresa/AAPL")
    pg.wait_for_timeout(3000)
    pg.evaluate("document.body.classList.add('print-inf')")
    pg.emulate_media(media="print")
    w = pg.evaluate("document.querySelector('.inf').getBoundingClientRect().width")
    vis = pg.evaluate("getComputedStyle(document.querySelector('.inf-print')).display")
    pg.emulate_media(media="screen")
    pg.evaluate("document.body.classList.remove('print-inf')")
    check("R3: el Informe se imprime a todo el ancho y con cabecera", w > 600 and vis == "block", f"{w:.0f} px · {vis}")


def r2(pg, base):
    """R2: el Informe del valor es la portada de la ficha y reúne veredicto, horizontes, tesis, riesgo aplicado, catalizadores e invalidación."""
    pg.set_viewport_size({"width": 1440, "height": 900})
    uni = pg.evaluate("fetch('data/universe.json').then(r => r.json()).then(u => u.filas.slice(0, 2).map(x => x.sym))")
    for sym in ["AAPL", "SAN.MC"] + uni[:1]:
        pg.goto(base + "#/empresa/" + sym)
        pg.wait_for_selector("#view .dc", timeout=60000)
        pg.wait_for_timeout(3500)
        t = pg.text_content("#view") or ""
        need = ("Lista de comprobación", "Precio frente a escenarios", "3 fortalezas", "3 riesgos", "Qué invalidaría la tesis", "Catalizadores", "Tu decisión")
        check(f"Fase 4 {sym}: pestaña Decisión completa (portada)", all(x in t for x in need) and pg.locator("#view .dc-c").count() == 8 and pg.evaluate("window.SCR.S.ficha.tab") == "informe", ", ".join(x for x in need if x not in t))
        check(f"Fase 4 {sym}: Decisión sin probabilidad a 12 meses", "Medio · 12 meses" not in t)
        pg.goto(base + "#/empresa/" + sym + "/evidencia")
        pg.wait_for_selector("#view .inf", timeout=60000)
        pg.wait_for_timeout(3500)
        t = pg.text_content("#view") or ""
        need = ("Corto · 3 meses", "Medio · 12 meses", "Largo · 3-5 años", "Tesis a favor", "Tesis en contra", "Riesgo aplicado a la acción", "Catalizadores", "Qué invalidaría la tesis", "Cómo se forma la etiqueta", "Tu investigación")
        check(f"R2 {sym}: Evidencia completa", all(x in t for x in need) and pg.evaluate("window.SCR.S.ficha.tab") == "evidencia", ", ".join(x for x in need if x not in t))
        v = pg.text_content("#view .inf-verd .ui-pill") or ""
        check(f"R2 {sym}: etiqueta por reglas", v.strip() in ("Favorable", "Vigilar", "Desfavorable"), v)
        check(f"R2 {sym}: catalizadores cargados", pg.locator("#fcat .skel").count() == 0)
    for old, new in (("resumen", "informe"), ("riesgo", "evidencia"), ("invest", "evidencia"), ("fund", "cuentas"), ("smartm", "movimientos"), ("resultados", "movimientos")):
        pg.goto(base + f"#/empresa/AAPL/{old}")
        pg.wait_for_timeout(1500)
        if pg.evaluate("window.SCR.S.ficha && window.SCR.S.ficha.tab") != new:
            check(f"R2: enlace antiguo /{old} → /{new}", False)
    pg.set_viewport_size({"width": 390, "height": 844})
    pg.goto(base + "#/empresa/AAPL")
    pg.wait_for_timeout(3500)
    check("R2: Informe sin desborde a 390 px", pg.evaluate("document.documentElement.scrollWidth") <= 392)
    pg.set_viewport_size({"width": 1366, "height": 900})


def interfaz_f5(pg, base):
    """Fase 5 (hoja de ruta 3.0): plantillas visibles, regiones de un clic, motivo por fila, comparador desde la ficha, crisis desde la cartera, Watchlist plegable y examen en el Laboratorio."""
    pg.set_viewport_size({"width": 1440, "height": 900})
    pg.goto(base + "#/screener")
    pg.wait_for_selector("table.scr tbody tr[data-sym]", timeout=60000)
    n = pg.locator(".scr-tpl [data-tmpl]").count()
    check("Fase 5: plantillas visibles sin abrir el panel de filtros", n >= 8 and pg.locator(".scr-tpl").is_visible(), str(n))
    pg.click('[data-scr="Europa"]')
    pg.wait_for_timeout(600)
    reg = pg.evaluate("JSON.parse(localStorage.getItem('scr_regiones_v3') || '[]')")
    check("Fase 5: un clic deja solo Europa", reg == ["Europa"], str(reg))
    pg.click('.scr-tpl [data-tmpl="Calidad a precio razonable"]')
    pg.wait_for_timeout(800)
    nr, nm = pg.locator("table.scr tbody tr[data-sym]").count(), pg.locator("table.scr tbody .mot").count()
    check("Fase 5: cada resultado con su motivo", nr == 0 or nm == nr, f"{nm} de {nr}")
    pg.click('[data-scr="todas"]')
    pg.click('.scr-tpl [data-tmpl="Calidad a precio razonable"]')
    pg.wait_for_timeout(500)
    pg.evaluate("localStorage.setItem('comparar', '[]')")
    pg.goto(base + "#/empresa/AAPL")
    pg.reload()   # el comparador vive en memoria: recargar para empezar vacío
    pg.wait_for_selector("#view [data-cmp-toggle]", timeout=60000)
    pg.click("#view [data-cmp-toggle]")
    pg.goto(base + "#/empresa/MSFT")
    pg.wait_for_selector("#view [data-cmp-toggle]", timeout=60000)
    pg.click("#view [data-cmp-toggle]")
    pg.wait_for_timeout(1500)
    check("Fase 5: «Comparar» en la ficha abre el comparador con 2 valores", pg.evaluate("location.hash").startswith("#/comparar"), pg.evaluate("location.hash"))
    syms = pg.evaluate("fetch('data/universe.json').then(r => r.json()).then(u => u.filas.slice(0, 3).map(r => r.sym))")
    pg.evaluate("(s) => localStorage.setItem('seguimiento', JSON.stringify(s))", syms)
    pg.goto(base + "#/seguimiento")
    pg.reload()
    pg.wait_for_selector("[data-crisis]", timeout=60000)
    pg.click("[data-crisis]")
    pg.wait_for_timeout(2000)
    check("Fase 5: de la Watchlist a «qué pasaría en una crisis»", pg.evaluate("location.hash") == "#/escenarios" and "Peor escenario" in (pg.text_content("#view") or ""))
    pg.click("#wsp [data-wsptg]")
    pg.wait_for_timeout(500)
    w = pg.evaluate("document.getElementById('wsp').getBoundingClientRect().width")
    pg.click("#wsp [data-wsptg]")
    pg.wait_for_timeout(500)
    w2 = pg.evaluate("document.getElementById('wsp').getBoundingClientRect().width")
    check("Fase 5: Watchlist plegable", w < 60 and w2 > 150, f"{w:.0f} → {w2:.0f} px")
    pg.goto(base + "#/laboratorio")
    pg.wait_for_selector("#view .lab-f3 .lab-t", timeout=60000)
    t = pg.text_content("#view .lab-f3:not(.lab-f6)") or ""
    check("Fase 5: examen de las 8 señales en el Laboratorio", pg.locator(".lab-f3:not(.lab-f6) .lab-t tbody tr").count() == 8 and "Sin ventaja demostrada" in t)
    pg.evaluate("localStorage.setItem('comparar', '[]')")


def cartera_n(pg, base):
    """Con 5 valores pedidos y 2 candidatos sin histórico, la cartera debe salir con 5 (entran los siguientes)."""
    pg.goto(base + "#/hoy"); pg.wait_for_timeout(800)
    pg.evaluate("localStorage.setItem('cartera_cfg', JSON.stringify({src:'top',n:5,wmax:20,metodo:'riesgo',region:'Todas',seccap:3,capital:10000}))")
    pg.reload(); pg.wait_for_timeout(1500)
    pg.evaluate("""(() => { const top = SCRUni().filter(r => r.score != null).sort((a, b) => b.score - a.score).slice(0, 2).map(r => r.sym);
      const orig = SCRChart.loadPrices; SCRChart.loadPrices = (s) => top.includes(s) ? Promise.reject(new Error('nohist')) : orig(s); })()""")
    pg.goto(base + "#/carteras"); pg.wait_for_timeout(1500)
    pg.click("[data-cbuild]"); pg.wait_for_timeout(6000)
    n = pg.evaluate("(document.querySelector('#view table')?.querySelectorAll('tbody tr')||[]).length")
    aviso = pg.evaluate("[...document.querySelectorAll('#view .method')].some(x => /sustituido/.test(x.textContent))")
    suma = pg.evaluate("[...document.querySelector('#view table').querySelectorAll('tbody tr')].reduce((a, t) => a + parseFloat([...t.cells].find(c => / %$/.test(c.textContent.trim())).textContent.replace(',', '.')), 0)")
    check("Cartera de 5 con 2 candidatos sin histórico: salen 5 y suman 100 %", n == 5 and aviso and abs(suma - 100) < 0.5, f"{n} valores · suma {suma:.1f} % · aviso {aviso}")
    pg.evaluate("localStorage.removeItem('cartera_cfg')")


def multiplos_f9(pg, base):
    """Fase 9: bloque de múltiplos frente a historia y sector en Cuentas y valoración."""
    pg.goto(base + "#/empresa/AAPL/cuentas")
    pg.wait_for_selector(".mu-box", timeout=30000)
    pg.wait_for_timeout(800)
    t = pg.inner_text(".mu-box")
    hist = pg.evaluate("[...document.querySelectorAll('.mu-box tr[data-mu]')].map(r => r.innerText.replace(/\\s+/g, ' '))")
    sect = pg.evaluate("[...document.querySelectorAll('.mu-box tr[data-ms]')].map(r => r.innerText.replace(/\\s+/g, ' '))")
    con_lectura = sum(1 for x in hist if "historia" in x or "rango habitual" in x)
    check("F9: múltiplos frente a historia (AAPL)", len(hist) == 4 and con_lectura >= 2 and pg.locator(".mu-box .mu-bar").count() >= 2, " | ".join(hist)[:220])
    desde = pg.get_attribute(".mu-box", "data-desde") or ""
    import datetime as _dt
    anios = (_dt.date.today() - _dt.date.fromisoformat(desde)).days / 365.25 if desde else 0
    check("F9: la historia de AAPL abarca al menos 4,5 años", anios >= 4.5, f"desde {desde or '—'} ({anios:.1f} años)")
    check("F9: múltiplos frente a su sector (AAPL)", len(sect) == 4 and any("sector" in x or "rango habitual" in x for x in sect) and "sin ventaja demostrada" in t, " | ".join(sect)[:220])
    suizo = pg.evaluate("""fetch('data/esef.json').then(r => r.ok ? r.json() : {}).catch(() => ({})).then(d => {
        const con = new Set(Object.keys((d && d.sim) || {}));
        const u = SCRUni();
        return ((u.find(r => r.sym === 'NESN.SW') || u.find(r => /\\.(SW|DE)$/.test(r.sym) && !con.has(r.sym)) || u.find(r => r.sym.includes('.') && !con.has(r.sym))) || {}).sym || ''; })""")
    pg.goto(base + f"#/empresa/{suizo}/cuentas")
    pg.wait_for_selector(".mu-box", timeout=30000)
    pg.wait_for_timeout(1500)
    t2 = pg.inner_text(".mu-box")
    check("F9: sin cuentas oficiales solo sector, con aviso", "cuentas oficiales" in t2 and pg.locator(".mu-box tr[data-ms]").count() == 4, f"{suizo}: " + t2[:120].replace("\n", " "))


def robustez_f10(pg, base):
    """Fase 10: un valor en cuarentena se anuncia en Hoy y en su ficha."""
    import json as _json

    def falsa(route):
        r = route.fetch()
        try:
            d = r.json()
        except Exception:  # noqa: BLE001
            d = {"ficheros": {}}
        d.setdefault("ficheros", {}).setdefault("universe.json", {"estado": "ok"})["cuarentena"] = {"AGXI": "volatilidad fuera de rango (1140.8)"}
        route.fulfill(response=r, body=_json.dumps(d), headers={**r.headers, "content-type": "application/json"})

    pg.route("**/data/validacion.json*", falsa)
    pg.goto(base + "#/hoy")
    pg.reload()
    pg.wait_for_timeout(2500)
    t = pg.evaluate("document.querySelector('.hoy-cua')?.innerText || ''")
    check("F10: Hoy avisa de los valores en cuarentena", "AGXI" in t and "fuera de rango" in t, t[:120])
    pg.unroute("**/data/validacion.json*")
    pg.evaluate("(() => { const r = SCRUni().find(x => x.sym === 'AAPL'); r.dudoso = ['vol3m']; })()")
    pg.evaluate("location.hash = '#/empresa/AAPL/decision'")
    pg.wait_for_timeout(1500)
    t2 = pg.evaluate("document.querySelector('.f-dudoso')?.innerText || ''")
    check("F10: la ficha avisa del dato quitado", "volatilidad" in t2, t2[:120])
    pg.evaluate("(() => { const r = SCRUni().find(x => x.sym === 'AAPL'); delete r.dudoso; })()")


def usabilidad_info(pg, base):
    """Fase 11: las 5 tareas de usabilidad con los datos reales; solo informa (no bloquea la publicación)."""
    import usabilidad
    pg.set_viewport_size({"width": 1280, "height": 900})
    for x in usabilidad.medir(pg, base):
        print(f"USABILIDAD {x['tarea']} · {x['clics']} clics · {x['teclas']} teclas · {x['tiempo_s']} s · primera pantalla {x['respuesta_en_primera_pantalla']} · {x['atasco'] or 'sin atasco'} · {x['respuesta'][:90]}")
    pg.set_viewport_size({"width": 1366, "height": 900})


def area_vieja(pg, base):
    """Una sección recordada de antes de la fase 5 (Riesgo en Mercado) no debe sacar al usuario de Mercado."""
    pg.goto(base + "#/hoy")
    pg.evaluate("localStorage.setItem('area_mercado', JSON.stringify('riesgo'))")
    pg.reload()
    pg.wait_for_timeout(1200)
    pg.click('[data-area="mercado"]')
    pg.wait_for_timeout(1200)
    h = pg.evaluate("location.hash")
    check("Mercado lleva a Mercado aunque se recuerde una sección antigua", h == "#/pulso", h)
    pg.evaluate("localStorage.removeItem('area_mercado')")


def informe_15a(pg, base):
    """Fase 15a (hoja de ruta 4.0): informe en orden fijo, cada dato una vez, fecha de datos ≤ informe, frase de la media de 200
    coherente con el precio, técnico igual a las velas del gráfico y PDF sin la Evidencia repetida."""
    pg.set_viewport_size({"width": 1440, "height": 900})
    syms = pg.evaluate("fetch('data/universe.json').then(r => r.json()).then(u => u.filas.filter(x => x.sma200 && x.precio).slice(0, 3).map(x => x.sym))")
    for sym in ["AAPL"] + [x for x in syms if x != "AAPL"][:2]:
        pg.goto(base + "#/empresa/" + sym)
        pg.wait_for_selector("#view .dc", timeout=60000)
        pg.wait_for_timeout(3500)
        t = pg.text_content("#view .dc") or ""
        orden = ["Conclusión", "Próximo evento", "Mercado frente a nosotros", "Estrategia por reglas", "Lista de comprobación", "Valoración", "Riesgo", "Señales de mercado"]
        # 19: las frases de lectura usan estas palabras («Valoración por flujo…», «En riesgo…»); el orden se mide en los títulos
        tit = pg.eval_on_selector_all("#view .dc .dc-b > header h2", "els => els.map(e => e.textContent)")
        pos = [next((i for i, h in enumerate(tit) if x in h), -1) for x in orden]
        check(f"15a {sym}: bloques en el orden fijo", all(p >= 0 for p in pos) and pos == sorted(pos), str(pos))
        check(f"15a {sym}: «Qué la cambiaría» y «Tamaño de posición» una sola vez", t.count("Qué la cambiaría") == 1 and t.count("Tamaño de posición") == 1)
        hoy = pg.evaluate("new Date().toISOString().slice(0, 10)")
        r = pg.evaluate(f"fetch('data/universe.json').then(r => r.json()).then(u => u.filas.find(x => x.sym === {sym!r}))")
        check(f"15a {sym}: fecha de datos no posterior al informe", bool(r.get("fecha_precio")) and r["fecha_precio"] <= hoy and "datos al cierre del" in t, str(r.get("fecha_precio")))
        if r.get("sma200") and r.get("precio"):
            dice = "sobre" if "precio sobre la de 200" in t else "bajo" if "precio bajo la de 200" in t else None
            real = "sobre" if r["precio"] > r["sma200"] else "bajo"
            check(f"15a {sym}: la frase de la media de 200 coincide con el precio", dice == real, f"dice {dice} · precio {r['precio']} · media {r['sma200']}")
        p = pg.evaluate(f"fetch('data/p/{sym.replace('/', '_')}.json').then(r => r.ok ? r.json() : null).catch(() => null)")
        if p and r.get("sma200") and len(p.get("c") or []) >= 200 and p["t"][-1] == r.get("fecha_precio"):
            m = sum(p["c"][-200:]) / 200
            check(f"15a {sym}: media de 200 igual a la de las velas del gráfico", abs(m - r["sma200"]) <= 0.001 * r["sma200"], f"velas {m:.2f} · ficha {r['sma200']}")
        check(f"15a {sym}: próximo evento cargado", pg.locator("#fevt .skel").count() == 0 and "Batió el BPA esperado" in (pg.text_content("#fevt") or ""))
    pg.goto(base + "#/empresa/AAPL")
    pg.wait_for_selector("#view .dc", timeout=60000)
    pg.wait_for_timeout(2500)
    pg.evaluate("document.body.classList.add('print-inf')")
    pg.emulate_media(media="print")
    vis = pg.evaluate("[getComputedStyle(document.querySelector('.inf-print')).display, getComputedStyle(document.querySelector('.dc .fbox>header')).display, document.querySelectorAll('.pdf-extra').length]")
    pg.emulate_media(media="screen")
    pg.evaluate("document.body.classList.remove('print-inf')")
    check("15a: el PDF lleva cabecera y títulos de bloque, sin la Evidencia repetida", vis[0] == "block" and vis[1] != "none" and vis[2] == 0, str(vis))


def stress_f16(pg, base):
    """Fase 16: el escenario de semiconductores se llama por lo que mide y las crisis estimadas se marcan en el informe."""
    pg.set_viewport_size({"width": 1440, "height": 900})
    pg.goto(base + "#/hoy")
    pg.wait_for_timeout(1500)
    info = pg.evaluate("""Promise.all([fetch('data/stress.json').then(r => r.json()), fetch('data/universe.json').then(r => r.json())]).then(([d, u]) => {
        const V = d.valores || {}, ids = (d.escenarios || []).map(e => e.id), j = ids.indexOf('c2008'), U = new Set(u.filas.map(x => x.sym));
        const est = Object.keys(V).filter(s => (V[s].q || [])[j] === 0.5 && U.has(s));
        return { n: Object.keys(V).length, est: est.length, sym: est.find(s => ['AVGO', 'META', 'TSLA', 'V'].includes(s)) || est[0] || null,
                 capex: (d.escenarios || []).filter(e => /capex/i.test((e.etiqueta || '') + ' ' + e.nombre)).length };
    })""")
    check("16: ningún escenario se llama «Capex»", info["capex"] == 0, str(info))
    if info["sym"]:
        pg.goto(base + "#/empresa/" + info["sym"])
        pg.wait_for_selector("#view .dc", timeout=60000)
        pg.wait_for_timeout(3000)
        t = pg.text_content("#view .dc") or ""
        check(f"16 {info['sym']}: crisis estimada marcada en el informe ({info['est']} de {info['n']} valores con 2008 estimada)", "estimado" in t, info["sym"])


def mercado_f17(pg, base):
    """Fase 17: datos del mercado con fuente y fecha, un solo precio objetivo en el informe y cobertura del universo."""
    pg.set_viewport_size({"width": 1440, "height": 900})
    pg.goto(base + "#/hoy")
    pg.wait_for_timeout(1500)
    info = pg.evaluate("""(async () => {
        const res = await fetch('data/mercado.json').then(r => r.ok ? r.json() : null).catch(() => null);
        const u = await fetch('data/universe.json').then(r => r.json());
        const pref = ['AVGO', 'JPM', 'SAN.MC', 'AAPL', 'MC.PA', 'ASML.AS'], syms = [...pref, ...u.filas.map(x => x.sym)];
        const out = [];
        for (const s of syms) {
            if (out.length >= 3) break;
            const m = await fetch('data/m/' + encodeURIComponent(s.replace('/', '_')) + '.json').then(r => r.ok ? r.json() : null).catch(() => null);
            if (m && u.filas.some(x => x.sym === s) && !out.some(x => x.sym === s)) out.push({ sym: s, f: m.f, media: m.obj && m.obj.media, usable: m.obj && m.obj.usable });
        }
        return { cob: res && res.cobertura, gen: res && res.generado, muestras: out };
    })()""")
    if not info["cob"]:
        check("17: mercado.json publicado", False, "sin mercado.json")
        return
    c = info["cob"]
    print(f"     MERCADO cobertura: {c}", flush=True)
    # la cobertura crece por turnos (la caída frente a lo publicado ya la vigila la validación): aquí solo se informa;
    # lo que bloquea es la coherencia: con_dato ≤ universo y al menos un valor con dato
    check("17: cobertura coherente", 0 < c["con_dato"] <= c["universo"], f"{c['con_dato']} de {c['universo']}")
    for x in info["muestras"]:
        pg.goto(base + "#/empresa/" + x["sym"])
        pg.wait_for_selector("#view .dc", timeout=60000)
        pg.wait_for_timeout(3500)
        t = pg.text_content("#fmkt") or ""
        check(f"17 {x['sym']}: bloque con fuente y fecha", "Fuente:" in t and "datos del" in t and "estimado (consenso)" in t, t[:120])
        tg = pg.text_content("#fmkt-tgt") or ""
        if x["usable"]:
            # sin separador de miles: el formato español no agrupa los números de 4 cifras (2064,12) y sí los de 5 (12.064,12)
            media = f"{x['media']:.2f}".replace(".", ",")
            check(f"17 {x['sym']}: un solo objetivo en el informe (el de los datos del mercado)", media in tg.replace(".", ""), f"{media} · {tg[:80]}")


def opciones_f18(pg, base):
    """Fase 18: la reacción dice cómo se midió; el bloque de opciones sale con su etiqueta fija o con el motivo de no salir."""
    pg.set_viewport_size({"width": 1440, "height": 900})
    pg.goto(base + "#/hoy")
    pg.wait_for_timeout(1200)
    info = pg.evaluate("""(async () => {
        const u = await fetch('data/universe.json').then(r => r.json());
        const res = await fetch('data/opciones.json').then(r => r.ok ? r.json() : null).catch(() => null);
        let con = null;
        for (const s of ['AVGO', 'ORCL', 'JPM', 'AAPL', ...u.filas.filter(x => x.resultados).map(x => x.sym).slice(0, 400)]) {
            const o = await fetch('data/o/' + encodeURIComponent(s.replace('/', '_')) + '.json').then(r => r.ok ? r.json() : null).catch(() => null);
            if (o && u.filas.some(x => x.sym === s)) { con = { sym: s, mov: o.mov }; break; }
        }
        return { cob: res && res.cobertura, con };
    })()""")
    if info["cob"]:
        print(f"     OPCIONES cobertura: {info['cob']}", flush=True)
    for sym in dict.fromkeys(([info["con"]["sym"]] if info["con"] else []) + ["AAPL"]):
        pg.goto(base + "#/empresa/" + sym)
        pg.wait_for_selector("#view .dc", timeout=60000)
        pg.wait_for_timeout(3500)
        t = pg.text_content("#fevt") or ""
        check(f"18 {sym}: la reacción dice cómo se midió (hora de publicación)", "según la hora de publicación" in t, t[-160:])
        o = pg.text_content("#fopc") or ""
        if info["con"] and sym == info["con"]["sym"]:
            mov = f"{info['con']['mov']:.1f}".replace(".", ",")
            check(f"18 {sym}: opciones con etiqueta fija y el movimiento del fichero", "no lo que pasará" in o and mov in o, o[:140])
        else:
            check(f"18 {sym}: opciones con dato o con el motivo de no tenerlo", "no lo que pasará" in o or "sin cadena fiable" in o, o[:140])


def lectura_f19(pg, base):
    """Fase 19: cada bloque abre con su lectura (negrita), las tablas van plegadas y cada frase coincide con su dato.
    Las frases que solo dependen de la fila del universo (técnico) se comprueban en todo el universo."""
    pg.set_viewport_size({"width": 1440, "height": 900})
    pg.goto(base + "#/empresa/AAPL")
    pg.wait_for_selector("#view .dc", timeout=60000)
    U = pg.evaluate("""(async () => {
        const u = await fetch('data/universe.json').then(r => r.json());
        let mal = [], n = 0;
        for (const r of u.filas) {
            if (!r.veredicto) continue;
            n++;
            const t = window.SCRLectura.lecTecnico(r).replace(/<[^>]+>/g, '');
            const ok = t.includes('Técnico ' + r.veredicto.toLowerCase()) && (r.sobre_mm200 == null || t.includes(r.sobre_mm200 === true ? 'precio sobre' : 'precio bajo'))
                && (r.rsi == null || (r.rsi > 70 ? t.includes('sobrecompra') : r.rsi < 30 ? t.includes('sobreventa') : t.includes('sin extremos')));
            if (!ok) mal.push(r.sym);
        }
        return { n, mal: mal.slice(0, 5), nmal: mal.length };
    })()""")
    check("19: la frase técnica coincide con su dato en todo el universo", U["n"] > 0 and U["nmal"] == 0, f"{U['n']} valores · contradicciones {U['nmal']} {U['mal']}")
    for sym in ("AVGO", "AAPL", "JPM", "ASML.AS"):
        pg.goto(base + "#/empresa/" + sym)
        try:
            pg.wait_for_selector("#view .dc", timeout=60000)
        except Exception:  # noqa: BLE001
            check(f"19 {sym}: informe cargado", False, "no carga"); continue
        pg.wait_for_timeout(4500)
        d = pg.evaluate("""() => {
            const bl = [...document.querySelectorAll('#view .dc .dc-b')];
            const res = bl.map(b => ({ t: b.querySelector('h2')?.innerText || '', lec: !!b.querySelector('.lec b'), abiertas: [...b.querySelectorAll('details.lec-det[open]')].length,
                sueltas: [...b.querySelectorAll('table')].filter(t => !t.closest('details.lec-det')).length }));
            const txt = (id) => (document.getElementById(id)?.innerText || '');
            return { res, b6: bl.find(b => /Valoración/.test(b.querySelector('h2')?.innerText || ''))?.querySelector('h2')?.innerText || '',
                     lec3: txt('fmkt-lec'), nos12: +document.getElementById('fmkt')?.dataset.nos12 || null, lec5: (bl.find((b) => /Lista de comprobación/.test(b.querySelector('h2')?.textContent || '')) || bl[3])?.querySelector('.lec')?.innerText || '',
                     bien: [...document.querySelectorAll('#view .dc .dc-s')].filter(x => x.textContent.trim() === 'BIEN').length, ncrit: document.querySelectorAll('#view .dc .dc-s').length };
        }""")
        sin = [x["t"] for x in d["res"] if not x["lec"]]
        check(f"19 {sym}: cada bloque abre con su lectura en negrita", not sin, f"sin lectura: {sin}")
        check(f"19 {sym}: tablas plegadas en «Ver detalle»", all(x["sueltas"] == 0 and x["abiertas"] == 0 for x in d["res"]), str([(x['t'][:12], x['sueltas']) for x in d['res'] if x['sueltas']]))
        check(f"19 {sym}: el bloque 6 dice «valor hoy y a 12 meses»", "valor hoy y a 12 meses" in d["b6"], d["b6"])
        check(f"19 {sym}: la lista dice cuántos criterios están bien", f"{d['bien']} de {d['ncrit']} criterios" in d["lec5"], d["lec5"][:80])
        m = pg.evaluate(f"fetch('data/m/{sym}.json').then(r => r.ok ? r.json() : null).catch(() => null)")
        o = (m or {}).get("obj") or {}
        if o.get("usable") and d["nos12"]:
            esperado = "más recorrido" if o["media"] > d["nos12"] else "menos recorrido"
            check(f"19 {sym}: la frase del mercado coincide con objetivo frente a nuestro valor", esperado in d["lec3"], d["lec3"][:120])


def valoracion_f20(pg, base):
    """Fase 20: método con el WACC desglosado y sensibilidad; en el bloque 3, la diferencia con los analistas descompuesta
    en partes que suman el total."""
    for sym in ("AVGO", "AAPL"):
        pg.goto(base + "#/empresa/" + sym)
        try:
            pg.wait_for_selector("#view .dc", timeout=60000)
        except Exception:  # noqa: BLE001
            check(f"20 {sym}: informe cargado", False, "no carga"); continue
        pg.wait_for_timeout(4500)
        d = pg.evaluate("""() => {
            const b6 = [...document.querySelectorAll('#view .dc .dc-b')].find(b => /Valoración/.test(b.querySelector('h2')?.textContent || ''));
            return { met: b6 ? b6.textContent : '', lec3: document.getElementById('fmkt-lec')?.textContent || '' };
        }""")
        info = pg.evaluate("() => { const V = window.SCRValorE; if (!V) return null; const E = V.E; return { sym: V.sym, k: E.k, w: E.wacc, sbc: E.sbc, adq: E.adq, gBase: E.gBase, mBase: E.mBase, gt: E.gt, nd: E.nd, base: E.S[1].px, desde: E.desde, hasta: E.hasta, src: E.src }; }")
        print(f"     VALORACIÓN {sym}: {info}", flush=True)
        check(f"20 {sym}: método con WACC desglosado y sensibilidad", ("Coste medio del capital (WACC)" in d["met"] and "Sensibilidad del escenario base" in d["met"]) or "Sin valoración por flujo de caja" in d["met"], d["met"][:120])
        if "La diferencia de" in d["lec3"]:
            import re as _re
            tot = d["lec3"].split("La diferencia de", 1)[1]
            nums = [float(x.replace(".", "").replace(",", ".").replace("−", "-")) for x in _re.findall(r"([+−]?[\d.]+,\d{2}) ", tot)]
            ok = len(nums) >= 4 and abs(nums[0] - sum(nums[1:4])) <= 0.03 * max(1, abs(nums[0]))
            check(f"20 {sym}: la descomposición suma la diferencia total", ok, str(nums[:4]))
        else:
            check(f"20 {sym}: frase de la diferencia o motivo de no descomponer", "no se descompone" in d["lec3"] or "no es fiable" in d["lec3"] or "Sin datos" in d["lec3"] or "Ningún analista" in d["lec3"], d["lec3"][:160])


def murphy_f21(pg, base):
    """Fase 21: el bloque 8 lee la tendencia según Murphy y la tabla de niveles da las mismas cifras que los datos (data/t)."""
    for sym in ("AVGO", "JPM", "SAN.MC"):
        pg.goto(base + "#/empresa/" + sym)
        try:
            pg.wait_for_selector("#view .dc", timeout=60000)
        except Exception:  # noqa: BLE001
            check(f"21 {sym}: informe cargado", False, "no carga"); continue
        pg.wait_for_timeout(2500)
        d = pg.evaluate("""async (sym) => {
            const b8 = [...document.querySelectorAll('#view .dc .dc-b')].find(b => /Señales de mercado/.test(b.querySelector('h2')?.textContent || ''));
            const det = b8 ? b8.querySelector('details') : null; if (det) det.open = true;
            const t = await fetch('data/t/' + sym.replace('/', '_') + '.json').then(r => r.ok ? r.json() : null).catch(() => null);
            const f2 = (v) => v == null ? null : Number(v).toLocaleString('es-ES', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
            const m = t ? t.murphy || null : null;
            return { txt: b8 ? b8.querySelector('.lec')?.textContent || '' : '', tab: det ? det.textContent : '', m, fs: m && m.soporte ? f2(m.soporte.p) : null, fr: m && m.resistencia ? f2(m.resistencia.p) : null };
        }""", sym)
        m = d["m"]
        if not m:
            check(f"21 {sym}: sin lectura de Murphy en los datos y sin frase", "Según Murphy" not in d["txt"], d["txt"][:120]); continue
        S, R = m.get("soporte"), m.get("resistencia")
        print(f"     MURPHY {sym}: diaria {m.get('diaria')} · semanal {m.get('semanal')} · soporte {S and S['p']} ({S and S['fecha']}) · resistencia {R and R['p']} ({R and R['fecha']}) · retroceso {(m.get('retro') or {}).get('pct')} % · RSI {(m.get('rsi') or {}).get('v')} · plan {(m.get('plan') or {}).get('rr')}", flush=True)
        check(f"21 {sym}: frase de Murphy con tendencia y «sin ventaja demostrada»", "Según Murphy" in d["txt"] and "Sin ventaja demostrada" in d["txt"], d["txt"][:160])
        ok = all(x in d["tab"] and x in d["txt"] for x in (d["fs"], d["fr"]) if x)   # con el mismo formato que la web (sin redondeos de Python)
        check(f"21 {sym}: niveles de la frase y de la tabla = datos", ok, f"{d['fs']} / {d['fr']}")
        check(f"21 {sym}: lista de Murphy y plan recompensa/riesgo", "cap. 19, p. 476" in d["tab"] and ("a 1" in d["tab"] or not m.get("plan")), d["tab"][:120])


def conclusion_f22(pg, base):
    """Fase 22: el bloque 1 da tres horizontes y sus señales; en TODO el universo ninguna frase contradice su dato
    (la comprobación vuelve a calcular cada lectura por su cuenta)."""
    pg.goto(base + "#/empresa/AVGO")
    try:
        pg.wait_for_selector("#view .dc #fhz", timeout=60000)
    except Exception:  # noqa: BLE001
        check("22 AVGO: conclusión por horizonte en el bloque 1", False, "no carga"); return
    pg.wait_for_timeout(5000)
    t = pg.evaluate("document.getElementById('fhz')?.innerText || ''")
    filas = pg.locator("#fhz [data-hz]").count()
    print(f"     HORIZONTES AVGO: {t[:600]!r}", flush=True)
    check("22 AVGO: tres horizontes con su lectura", filas == 3 and "12 meses" in t and "Largo plazo" in t, t[:160])
    r = pg.evaluate("""async () => {
        const C = window.SCRConclusion, U = SCRUni(), enc = (s) => encodeURIComponent(s.replace('/', '_'));
        await window.SCRSmart?.ensureIns?.();
        const j = (u) => fetch(u).then((x) => (x.ok ? x.json() : null)).catch(() => null);
        const out = { n: 0, bad: [], lect: {}, err: [] };
        for (let i = 0; i < U.length; i += 40) {
            await Promise.all(U.slice(i, i + 40).map(async (r) => {
                try {
                    const [d, m, o] = await Promise.all([j('data/t/' + enc(r.sym) + '.json'), j('data/m/' + enc(r.sym) + '.json'), j('data/o/' + enc(r.sym) + '.json')]);
                    const I = C.entradasHz(r, { ...(d || {}), m }, m, o);   /* 24: la valoración usa el consenso, como en la ficha */
                    if (o && o.fiable) {
                        const p = await window.SCRChart.loadPrices(r.sym).catch(() => null);
                        const R = p ? C.reacciones(p) : [];
                        I.ev.nReac = R.length; I.ev.habitual = R.length ? C.mediana(R.map((x) => Math.abs(x.v))) : null;
                    }
                    const F = C.hechosHz(I), Z = C.conclusionHz(F), b = C.contradiccionesHz(F, Z);
                    out.n++;
                    Z.hz.forEach((h) => { const k = h.id + ' · ' + h.l; out.lect[k] = (out.lect[k] || 0) + 1; });
                    if (b.length) out.bad.push(r.sym + ': ' + b.join('; '));
                } catch (e) { out.err.push(r.sym + ': ' + String(e).slice(0, 80)); }
            }));
        }
        return out;
    }""")
    print(f"     CONCLUSIÓN 22 · {r['n']} valores · lecturas {json.dumps(dict(sorted(r['lect'].items())), ensure_ascii=False)} · errores {len(r['err'])} {r['err'][:3]}", flush=True)
    check(f"22: en todo el universo ninguna frase contradice su dato ({r['n']} valores)", not r["bad"] and r["n"] >= 0.95 * pg.evaluate("SCRUni().length"),
          "; ".join(r["bad"][:3]) or f"{r['n']} valores")
    check("22: la conclusión se calcula en todos los valores sin error", len(r["err"]) <= 0.005 * max(r["n"], 1), "; ".join(r["err"][:3]))


def datos_f23(pg, base):
    """Fase 23: crecimiento de ventas previstas calculado (en todo el universo, nunca el campo roto de Yahoo); recuento completo
    de criterios; titular coherente; números con coma decimal en el informe; un solo precio de referencia."""
    import re as _re
    for sym in ("TER", "AVGO", "JPM", "SAN.MC", "ASML.AS"):
        pg.goto(base + "#/empresa/" + sym)
        try:
            pg.wait_for_selector("#view .dc #fhz", timeout=60000)
        except Exception:  # noqa: BLE001
            check(f"23 {sym}: informe cargado", False, "no carga"); continue
        pg.wait_for_timeout(4000)
        d = pg.evaluate("""() => { document.querySelectorAll('#view .dc details').forEach((x) => x.open = true);
            const k = document.querySelector('#view .dc')?.cloneNode(true); k?.querySelector('#fcat')?.remove();   /* titulares: texto de la fuente */
            document.body.appendChild(k); const t = k?.innerText || ''; k?.remove();
            return { t, cab: document.querySelector('#view .dc .dc-v .hint')?.innerText || '' }; }""")
        malos = [m.group(0) for m in _re.finditer(r"(?<![\w.,/])\d+\.\d{1,2}(?![\d\w])", d["t"])]
        check(f"23 {sym}: números con coma decimal en todo el informe", not malos, ", ".join(malos[:5]))
        check(f"23 {sym}: recuento completo de criterios en la cabecera", all(k in d["cab"] for k in (" bien", "neutro", "a vigilar", " mal", "sin dato")), d["cab"][-90:])
        check(f"23 {sym}: no dice «el beneficio crece menos» si crece más", "beneficio crece menos que las ventas" not in d["t"] or sym != "TER", "")
    r = pg.evaluate("""async () => {
        const U = SCRUni(), enc = (s) => encodeURIComponent(s.replace('/', '_')), j = (u) => fetch(u).then((x) => x.ok ? x.json() : null).catch(() => null);
        const out = { n: 0, con: 0, raros: [], fuentes: {} };
        for (let i = 0; i < U.length; i += 40) await Promise.all(U.slice(i, i + 40).map(async (r) => {
            const m = await j('data/m/' + enc(r.sym) + '.json'); if (!m || !m.ventas) return;
            const d = await j('data/t/' + enc(r.sym) + '.json') || {};
            const sec = d.sec || {}, c = { q: (sec.q || []).filter((x) => x[2] != null), fy: sec.fy || [], d };
            const g = window.SCRCrecVentas(m, c); out.n++;
            for (const p of ['0q', '0y', '+1y']) { const x = g[p]; if (!x) continue; if (x.sinComp) { out.sinComp = (out.sinComp || 0) + 1; continue; }
                out.con++; const k = x.src.split(',')[0]; out.fuentes[k] = (out.fuentes[k] || 0) + 1;
                /* el % sale de sus cifras y de una base comparable (entre 1/20 y 20 veces) */
                const a = (m.ventas[p] || [])[0], q = a / x.base;
                if (!(Number.isFinite(x.g) && Math.abs((q - 1) * 100 - x.g) < 1e-6 && q <= 20 && q >= 0.05)) out.raros.push(`${r.sym} ${p} ${x.g} % (${x.src})`); }
        }));
        return out; }""")
    print(f"     VENTAS PREVISTAS 23 · {r['n']} valores con consenso · {r['con']} crecimientos calculados · bases {r['fuentes']} · sin % por base casi nula: {r.get('sinComp', 0)} · incoherentes: {len(r['raros'])} {r['raros'][:5]}", flush=True)
    check("23: crecimientos de ventas previstas calculados desde sus cifras y una base comparable en todo el universo", r["con"] > 0 and not r["raros"], "; ".join(r["raros"][:3]))


def valoracion_f24(pg, base):
    """Fase 24: valoración desde el año en curso; en todo el universo el puente suma y no hay cifras rotas; bloque 6 con reglas y puente."""
    for sym in ("TER", "AVGO"):
        pg.goto(base + "#/empresa/" + sym)
        try:
            pg.wait_for_selector("#view .dc", timeout=60000)
        except Exception:  # noqa: BLE001
            check(f"24 {sym}: informe cargado", False, "no carga"); continue
        pg.wait_for_timeout(4000)
        d = pg.evaluate("""() => { const b6 = [...document.querySelectorAll('#view .dc .dc-b')].find(b => /Valoración/.test(b.querySelector('h2')?.textContent || ''));
            b6?.querySelectorAll('details').forEach(x => x.open = true); return b6 ? b6.innerText : ''; }""")
        info = pg.evaluate("() => { const V = window.SCRValorE; if (!V) return null; const E = V.E; return { base: E.base, mAct: E.mAct, mMed: E.mMed, mBase: E.mBase, estable: E.estable, ciclico: E.ciclico, g1: E.cons && E.cons.g1, px: E.S[1].px, puente: E.puente }; }")
        print(f"     VALORACIÓN 2.0 {sym}: {info}", flush=True)
        check(f"24 {sym}: bloque 6 con año base, regla del margen y puente", ("Año base:" in d and "del método anterior al de hoy" in d.lower()) or "Sin valoración por flujo de caja" in d, d[:140])
    r = pg.evaluate("""async () => {
        const U = SCRUni(), enc = (s) => encodeURIComponent(s.replace('/', '_')), j = (u) => fetch(u).then((x) => x.ok ? x.json() : null).catch(() => null);
        const out = { n: 0, base: {}, estable: 0, ciclico: 0, malos: [], err: [] };
        for (let i = 0; i < U.length; i += 40) await Promise.all(U.slice(i, i + 40).map(async (r) => {
            try {
                const [d, m] = await Promise.all([j('data/t/' + enc(r.sym) + '.json'), j('data/m/' + enc(r.sym) + '.json')]);
                if (!d) return;
                const E = window.SCRTesis.escenarios(r, { ...d, m });
                if (!E || E.na) return;
                out.n++; const b = E.base.src.split(' (')[0]; out.base[b] = (out.base[b] || 0) + 1; out.estable += E.estable ? 1 : 0; out.ciclico += E.ciclico ? 1 : 0;
                const P = E.puente, suma = P.anterior + P.base + P.margen + P.consenso;
                if (!E.S.every((x) => Number.isFinite(x.px)) || Math.abs(suma - P.hoy) > 1e-6 * Math.max(1, Math.abs(P.hoy)) || !(E.mBase > 0)) out.malos.push(r.sym);
            } catch (e) { out.err.push(r.sym + ': ' + String(e).slice(0, 60)); }
        }));
        return out; }""")
    print(f"     VALORACIÓN 2.0 · universo: {r['n']} con valor · año base {r['base']} · margen estable {r['estable']} · cíclicos {r['ciclico']} · rotos {len(r['malos'])} {r['malos'][:5]} · errores {len(r['err'])} {r['err'][:3]}", flush=True)
    check(f"24: valoración sin cifras rotas y con el puente cuadrado en todo el universo ({r['n']} valores)", r["n"] > 0 and not r["malos"] and len(r["err"]) <= 0.005 * max(r["n"], 1), "; ".join((r["malos"] + r["err"])[:3]))


def decision_f25(pg, base):
    """Fase 25: bloque 4 con la decisión de hoy; en todo el universo la decisión es la que dan sus reglas (segunda cuenta)."""
    for sym in ("TER", "AVGO"):
        pg.goto(base + "#/empresa/" + sym)
        try:
            pg.wait_for_selector("#view .dc #fdec", timeout=60000)
        except Exception:  # noqa: BLE001
            check(f"25 {sym}: bloque 4 de estrategia", False, "no carga"); continue
        pg.wait_for_timeout(4000)
        t = pg.evaluate("document.getElementById('fdec')?.innerText || ''")
        print(f"     DECISIÓN {sym}: {t[:400]!r}", flush=True)
        check(f"25 {sym}: decisión, motivo, «si la tienes» y sin ventaja demostrada", any(x in t for x in ("No operar", "Comprar por reglas", "Condicionada")) and "Si la tienes" in t or "Sin último mínimo" in t, t[:140])
    r = pg.evaluate("""async () => {
        const C = window.SCRConclusion, U = SCRUni(), enc = (s) => encodeURIComponent(s.replace('/', '_'));
        await window.SCRSmart?.ensureIns?.();
        const j = (u) => fetch(u).then((x) => (x.ok ? x.json() : null)).catch(() => null);
        const out = { n: 0, bad: [], k: {}, err: [] };
        for (let i = 0; i < U.length; i += 40) {
            await Promise.all(U.slice(i, i + 40).map(async (r) => {
                try {
                    const [d, m, o] = await Promise.all([j('data/t/' + enc(r.sym) + '.json'), j('data/m/' + enc(r.sym) + '.json'), j('data/o/' + enc(r.sym) + '.json')]);
                    const I = C.entradasHz(r, { ...(d || {}), m }, m, o);
                    if (o && o.fiable) {   /* 26: previsión = movimiento habitual, como en la ficha */
                        const p = await window.SCRChart.loadPrices(r.sym).catch(() => null);
                        const R = p ? C.reacciones(p) : [];
                        I.ev.nReac = R.length; I.ev.habitual = R.length ? C.mediana(R.map((x) => Math.abs(x.v))) : null;
                    }
                    const F = C.hechosHz(I), Z = C.conclusionHz(F);
                    F._nat = C.mapaNatenberg(F, o && o.fiable ? o : null);
                    const D = C.motorDecision(F, Z, null), b = C.contradiccionesDec(F, Z, D).concat(C.contradiccionesNat(F, F._nat));
                    out.n++; out.k[D.k] = (out.k[D.k] || 0) + 1; if (F._nat.est) out.k['opciones: ' + F._nat.est] = (out.k['opciones: ' + F._nat.est] || 0) + 1;
                    if (b.length) out.bad.push(r.sym + ': ' + b.join('; '));
                } catch (e) { out.err.push(r.sym + ': ' + String(e).slice(0, 80)); }
            }));
        }
        return out;
    }""")
    print(f"     DECISIÓN 25 · {r['n']} valores · {json.dumps(r['k'], ensure_ascii=False)} · errores {len(r['err'])} {r['err'][:3]}", flush=True)
    check(f"25: en todo el universo la decisión es la de sus reglas ({r['n']} valores)", not r["bad"] and r["n"] >= 0.95 * pg.evaluate("SCRUni().length"), "; ".join(r["bad"][:3]) or f"{r['n']}")
    check("25: la decisión se calcula en todos los valores sin error", len(r["err"]) <= 0.005 * max(r["n"], 1), "; ".join(r["err"][:3]))


def pdf_f27(pg, base):
    """Fase 27: «Descargar PDF» genera 4 páginas A4 como la maqueta v2; nada cortado; cifras clave iguales a los datos."""
    import re as _re
    b = pg.context.browser
    hechos = 0
    for sym in ("TER", "AVGO", "SAN.MC", "ASML.AS", "JPM"):
        pg.goto(base + "#/empresa/" + sym)
        try:
            pg.wait_for_selector("#view .dc #fdec", timeout=60000)
        except Exception:  # noqa: BLE001
            continue
        pg.wait_for_timeout(4000)
        h = pg.evaluate(f"window.SCRInformePDF.html({sym!r}).catch((e) => 'ERR ' + e.message)")
        if h.startswith("ERR"):
            check(f"27 {sym}: genera el PDF", False, h[:120]); continue
        dat = pg.evaluate("() => { const F = window.SCRConclusion.HZ.F, Z = window.SCRConclusion, C = Z.conclusionHz(F), D = Z.motorDecision(F, C, null); const f2 = (v) => v == null ? null : Number(v).toLocaleString('es-ES', { minimumFractionDigits: 2, maximumFractionDigits: 2 }); return { P: f2(F.P), res: f2(F.res), sop: f2(F.sop), d: D.t.toUpperCase() }; }")
        p2 = b.new_page()
        p2.set_content(h)
        p2.wait_for_timeout(400)
        lay = p2.evaluate("""() => [...document.querySelectorAll('.pg')].map((p) => { const r = p.getBoundingClientRect(), bd = p.querySelector('.bd'), ft = p.querySelector('.ft').getBoundingClientRect();
            const fondo = Math.max(...[...bd.querySelectorAll('*')].map((e) => e.getBoundingClientRect().bottom));
            return { cabe: fondo <= ft.top + 1 && ft.bottom <= r.bottom + 1, sobra: Math.round(ft.top - fondo) }; })""")
        txt = p2.evaluate("document.body.innerText")
        pdf = p2.pdf(format="A4", print_background=True, margin={"top": "0", "bottom": "0", "left": "0", "right": "0"})
        p2.close()
        npag = len(_re.findall(rb"/Type\s*/Page[^s]", pdf))
        print(f"     PDF {sym}: {npag} páginas · margen libre por página {[x['sobra'] for x in lay]} px · {dat}", flush=True)
        check(f"27 {sym}: 4 páginas A4", npag == 4, str(npag))
        check(f"27 {sym}: nada cortado en ninguna página", len(lay) == 4 and all(x["cabe"] for x in lay), str(lay))
        ok = all(v in txt for v in (dat["P"], dat["d"]) if v) and all(v in txt for v in (dat["res"], dat["sop"]) if v)
        check(f"27 {sym}: precio, niveles y decisión del PDF = datos", ok, str(dat))
        hechos += 1
    check("27: PDF comprobado en al menos 3 valores de sectores distintos", hechos >= 3, str(hechos))


def revision_f28(pg, base):
    """Fase 28 · revisión como analista: lo que se corrigió leyendo informes con datos reales no vuelve. En el PDF de valores de
    regiones y sectores distintos: sin promesa de opciones fuera de EE. UU.; sin tarjetas vacías por falta de trimestres SEC; un
    solo técnico (lista = Murphy); ningún número con guion en lugar de signo menos; etiquetas del puente sin solaparse; y en bancos
    no se lee la caja operativa."""
    import re as _re
    b = pg.context.browser
    hechos = 0
    for sym in ("SAN.MC", "ASML.AS", "JPM", "TER", "KO"):
        pg.goto(base + "#/empresa/" + sym)
        try:
            pg.wait_for_selector("#view .dc #fdec", timeout=60000)
        except Exception:  # noqa: BLE001
            continue
        pg.wait_for_timeout(3500)
        h = pg.evaluate(f"window.SCRInformePDF.html({sym!r}).catch((e) => 'ERR ' + e.message)")
        if h.startswith("ERR"):
            check(f"28 {sym}: genera el PDF", False, h[:120]); continue
        F = pg.evaluate("(() => { const F = window.SCRConclusion.HZ.F; return { opcUS: F.opcUS, diaria: F.diaria, semanal: F.semanal }; })()")
        p2 = b.new_page()
        p2.set_content(h)
        p2.wait_for_timeout(300)
        txt = p2.evaluate("document.body.innerText")
        # 28-dic (AAPL): «CONDICIONADA» no cabía con la letra del equipo de Borja. Con letras anchas y cada decisión posible,
        # ningún texto que se ajusta (.fit) ni cifra de las tarjetas se sale de su recuadro
        sale = p2.evaluate("""(labs) => { const st = document.createElement('style'); st.textContent = 'body{font-family:Verdana,"DejaVu Sans",Arial,sans-serif !important}'; document.head.appendChild(st);
            const out = [], v = document.querySelector('.verd .v'), fs0 = v ? v.getAttribute('style') || '' : '';
            const ancho = (e) => { const r = document.createRange(); r.selectNodeContents(e); return r.getBoundingClientRect().width; };
            for (const l of labs) { if (v) { v.textContent = l; v.setAttribute('style', fs0); } window.fitPdf && window.fitPdf();
              document.querySelectorAll('.verd .v, .kpi .v, .big').forEach((e) => { const cs = getComputedStyle(e), caja = e.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight);
                if (ancho(e) > caja + 1) out.push(l + ': ' + e.textContent.slice(0, 30)); }); }
            return [...new Set(out)]; }""", ["NO OPERAR", "CONDICIONADA", "COMPRAR POR REGLAS"])
        check(f"28 {sym}: con letras anchas y cualquier decisión, ningún texto se sale de su recuadro", not sale, str(sale[:3]))
        solapes = p2.evaluate("""() => { const out = []; document.querySelectorAll('svg').forEach((sv) => { const t = [...sv.querySelectorAll('text.pl, text.pv, text.arwb')].map((e) => e.getBoundingClientRect()).filter((r) => r.width);
            for (let i = 0; i < t.length; i++) for (let j = i + 1; j < t.length; j++) { const a = t[i], c = t[j]; if (a.left < c.right - 1 && c.left < a.right - 1 && a.top < c.bottom - 1 && c.top < a.bottom - 1) out.push(i + '-' + j); } }); return out; }""")
        p2.close()
        if F["opcUS"] is False:
            check(f"28 {sym}: fuera de EE. UU. no se promete leer opciones", "se leen las opciones" not in txt and "primera lectura de opciones" not in txt)
        check(f"28 {sym}: sin tarjetas vacías por falta de trimestres SEC", "sin trimestres SEC" not in txt)
        if F["diaria"] and F["semanal"]:
            check(f"28 {sym}: un solo técnico (la lista usa la lectura de Murphy)", f"Murphy: diaria {F['diaria']}, semanal {F['semanal']}" in txt)
        malos = _re.findall(r"(?<![\w/.-])-\d+,\d", txt)
        check(f"28 {sym}: ningún número con guion en lugar de signo menos", not malos, str(malos[:3]))
        check(f"28 {sym}: etiquetas del puente sin solaparse", not solapes, str(solapes[:3]))
        if sym == "JPM":
            check("28 JPM: en bancos no se lee la caja operativa", "caja operativa cubre" not in txt and "caja operativa es negativa" not in txt)
        hechos += 1
    check("28: revisión comprobada en al menos 4 valores", hechos >= 4, str(hechos))


def indices_completos(pg, base):
    """30-dic: el universo perdió el Nasdaq-100 sin avisar (Wikipedia movió la tabla). Cada índice con sus miembros."""
    pg.goto(base + "#/hoy")
    pg.wait_for_timeout(800)
    n = pg.evaluate("fetch('data/universe.json').then(r => r.json()).then(d => { const c = {}; for (const r of d.filas) for (const i of r.indices || []) c[i] = (c[i] || 0) + 1; return c; })")
    print(f"     ÍNDICES {n}", flush=True)
    for k, m in (("S&P 500", 480), ("Nasdaq-100", 95), ("S&P 400", 380), ("S&P 600", 570), ("STOXX 600", 500)):
        check(f"índices: {k} con sus miembros (≥ {m})", (n.get(k) or 0) >= m, str(n.get(k)))


def europa_f13(pg, base):
    """Fase 13: un valor europeo con cuentas ESEF muestra la tabla y su historia de múltiplos anual."""
    pg.goto(base + "#/hoy")
    pg.wait_for_timeout(800)
    sim = pg.evaluate("fetch('data/esef.json').then(r => r.ok ? r.json() : null).then(d => d && d.sim ? Object.keys(d.sim) : []).catch(() => [])")
    uni = set(pg.evaluate("SCRUni().map(r => r.sym)"))
    sim = [s for s in (sim or []) if s in uni]
    if not sim:
        print("INFO  F13: aún no hay esef.json con valores (primer llenado de la rama esef en curso)")
        return
    s = "SAN.MC" if "SAN.MC" in sim else ("ITX.MC" if "ITX.MC" in sim else sim[0])
    pg.goto(base + f"#/empresa/{s}/cuentas")
    pg.wait_for_selector(".mu-box", timeout=30000)
    pg.wait_for_timeout(2000)
    t = pg.evaluate("document.querySelector('.esef-box')?.innerText || ''")
    filas = pg.evaluate("[...document.querySelectorAll('.mu-box tr[data-mu]')].map(r => r.innerText.replace(/\\s+/g, ' '))")
    check(f"F13: cuentas ESEF en la ficha de {s}", "ESEF" in t and pg.locator(".esef-box tbody tr").count() >= 1, t[:120].replace("\n", " "))
    check(f"F13: historia de múltiplos anual de {s}", len(filas) == 4 and any("historia" in x or "rango habitual" in x or "insuficiente" in x for x in filas), " | ".join(filas)[:200])
    anios = pg.evaluate(f"fetch('data/esef.json').then(r => r.json()).then(d => (d.sim['{s}'] || {{a: []}}).a.length)")
    if anios >= 4:   # con 4 o más ejercicios ya publicados, el PER debe tener historia (24 meses o más)
        per = next((x for x in filas if x.startswith("PER")), "")
        check(f"F13: {s} con {anios} ejercicios tiene historia de PER", "insuficiente" not in per and ("historia" in per or "rango habitual" in per), per[:160])


def anchos(pg, base):
    """Entre 641 y 1180 px (portátiles, ventana partida) el contenido debe tener anchura y el gráfico dibujarse."""
    for w in (1024, 800):
        pg.set_viewport_size({"width": w, "height": 900})
        pg.goto(base + "#/empresa/AAPL/grafico")
        pg.wait_for_timeout(4000)
        vw = pg.evaluate("document.getElementById('view').getBoundingClientRect().width")
        cw = pg.evaluate("(document.getElementById('fchart')||{getBoundingClientRect:()=>({width:0})}).getBoundingClientRect().width")
        check(f"Anchura {w} px: contenido y gráfico visibles", vw > w * 0.8 and cw > w * 0.7, f"vista {vw:.0f} px · gráfico {cw:.0f} px")
    pg.set_viewport_size({"width": 1366, "height": 900})


def riesgo_f6(pg, base):
    """Fase 6 (hoja de ruta 3.0): tamaño de posición por riesgo en la ficha y el termómetro como estrategia en el Laboratorio."""
    pg.set_viewport_size({"width": 1440, "height": 900})
    pg.goto(base + "#/empresa/AAPL")
    pg.evaluate("localStorage.removeItem('capital_ref')")
    pg.wait_for_selector("#view .dc", timeout=60000)
    pg.wait_for_timeout(3000)
    t = pg.text_content("#view") or ""
    ok = "Tamaño de posición" in t and ("Límite:" in t or "no se sugiere" in t)
    check("Fase 6: tamaño de posición en Decisión", ok)
    if pg.locator("[data-capref]").count():
        pg.evaluate("document.querySelectorAll('details.lec-det').forEach(d => d.open = true)")   # 19: el tamaño va plegado en el bloque 1
        pg.fill("[data-capref]", "20000")
        pg.dispatch_event("[data-capref]", "change")
        pg.wait_for_timeout(1200)
        check("Fase 6: el capital de referencia cambia los euros", pg.evaluate("localStorage.getItem('capital_ref')") == "20000" and "de una cartera de" in (pg.text_content("#view") or ""))
        pg.evaluate("localStorage.removeItem('capital_ref')")
    pg.goto(base + "#/laboratorio")
    pg.wait_for_timeout(5000)
    n = pg.locator(".lab-f6 tbody tr").count()
    check("Fase 6: termómetro como estrategia en el Laboratorio", n >= 1 and "comprar y mantener" in (pg.text_content(".lab-f6") or "").lower(), str(n))


def interfaz_f4(pg, base):
    """Fase 4 (hoja de ruta 3.0): «Empresas a investigar» con plantillas y motivo; el Top 10 queda plegado."""
    pg.set_viewport_size({"width": 1440, "height": 900})
    pg.goto(base + "#/hoy")
    pg.wait_for_selector("#view [data-hoyidea]", timeout=60000)
    n0 = pg.locator("#view [data-hoyidea]").count()
    check("Fase 4: plantillas en Hoy", n0 >= 4, str(n0))
    pg.locator("#view [data-hoyidea]").nth(1).click()
    pg.wait_for_timeout(800)
    on = pg.get_attribute("#view [data-hoyidea].on", "data-hoyidea")
    check("Fase 4: cambiar de plantilla", on == pg.locator("#view [data-hoyidea]").nth(1).get_attribute("data-hoyidea"), str(on))
    check("Fase 4: cada empresa con su motivo y etiqueta de filtro", "sin ventaja demostrada" in (pg.text_content("#view") or "") and (pg.locator(".hi-l li").count() == 0 or pg.locator(".hi-l .hi-m").count() == pg.locator(".hi-l li").count()))
    check("Fase 4: Top 10 plegado (fuera de primer plano)", pg.locator("details.hoy-more .t10").count() == 1 and not pg.locator(".t10").first.is_visible())
    pg.click("[data-hoyideago]")
    pg.wait_for_timeout(1500)
    check("Fase 4: «Ver en el Screener» aplica la plantilla", pg.evaluate("location.hash").startswith("#/screener"))
    pg.evaluate("localStorage.removeItem('filtros')")


def diseno3(pg, base):
    """Diseño A · entrega 3: Screener de una línea, «Hoy» en rejilla, rotación sectorial nueva y atajos."""
    pg.set_viewport_size({"width": 1440, "height": 900})
    pg.goto(base + "#/hoy")
    pg.wait_for_timeout(3000)
    t = pg.text_content("#view") or ""
    check("«Hoy» (fase 4): riesgo validado, tus avisos y valores, qué ha cambiado y empresas a investigar",
          pg.locator(".hoy4 .hs").count() >= 6 and pg.locator(".hoy-riesgo").count() == 1 and all(x in t for x in ("Qué ha cambiado", "Tus avisos", "Tus valores", "Empresas a investigar", "Lectura del día")) and pg.locator(".ixs > div").count() >= 1,
          f"{pg.locator('.ixs > div').count()} índices")
    pg.goto(base + "#/screener")
    pg.wait_for_selector("table.scr tbody tr[data-sym]", timeout=20000)
    check("Screener: cabecera de página", (pg.text_content(".pg-head h1") or "").strip() == "Screener")
    check("Screener: filas sin logotipo ni etiquetas", pg.locator("table.scr .logo, table.scr .tgs").count() == 0)
    heads = [x.strip() for x in pg.locator("table.scr thead th").all_inner_texts()]
    check("Screener: la nota va tras el sector", "Sector" in heads and heads.index("Sector") + 1 < len(heads) and heads[heads.index("Sector") + 1].startswith("Nota"), " · ".join(heads[:6]))
    pg.evaluate("document.activeElement && document.activeElement.blur()")
    pg.keyboard.press("j"); pg.keyboard.press("j"); pg.keyboard.press("k")
    first = pg.locator("table.scr tbody tr[data-sym]").first.get_attribute("data-sym")
    kf = pg.locator("table.scr tr.kf").get_attribute("data-sym")
    check("atajos J/K", kf == first, f"{kf} vs {first}")
    pg.keyboard.press("c")
    check("atajo C añade al comparador", pg.locator(".cmp-bar").count() == 1)
    pg.click("[data-act=cmpclear]")
    pg.keyboard.press("Enter")
    pg.wait_for_timeout(1500)
    check("atajo Intro abre la ficha", f"/empresa/{first}" in pg.url, pg.url)
    pg.goto(base + "#/sectores")
    pg.wait_for_timeout(3000)
    n = pg.locator(".rrg2 svg g[data-rrgsel]").count()
    if n:
        pg.locator(".rrgt tbody tr").first.click()
        pg.locator(".rrgt tbody tr").nth(1).click()
        check("rotación: etiquetas, tabla y recorridos de los elegidos", n >= 5 and pg.locator(".rrg2 svg polyline").count() == 2 and pg.locator(".rrgt tbody tr").count() == n, f"{n} sectores")
    else:
        check("rotación: aviso hasta el próximo cálculo", "próxima actualización" in (pg.text_content("#view") or ""))


def main():
    base = serve(SITE)
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=CHROME, args=["--no-sandbox"]) if CHROME else p.chromium.launch()
        pg = b.new_page(viewport={"width": 1366, "height": 900})
        errs = []
        where = ["inicio"]
        pg.on("pageerror", lambda e: errs.append(f"{where[0]}: {e}"))
        for fn in (fichas, navegacion, movil, fase2, tanda2, fase5, fase6, fase7, fase9, diseno1, diseno3, ranking, grafico, riesgo, geopolitica, escenarios, r1, r2, r3, r4, radar, contagio, ra4, fuentes, interfaz_f4, interfaz_f5, riesgo_f6, anchos, cartera_n, multiplos_f9, robustez_f10, area_vieja, europa_f13, informe_15a, stress_f16, mercado_f17, opciones_f18, lectura_f19, valoracion_f20, murphy_f21, conclusion_f22, datos_f23, valoracion_f24, decision_f25, pdf_f27, revision_f28, indices_completos):
            try:
                fn(pg, base)
            except Exception as e:  # noqa: BLE001
                check(fn.__name__, False, str(e)[:200])
        try:
            usabilidad_info(pg, base)
        except Exception as e:  # noqa: BLE001
            print(f"USABILIDAD no se pudo medir: {str(e)[:200]}")
        for v in AREAS:
            where[0] = v
            pg.goto(base + "#/" + v)
            pg.wait_for_timeout(2500)
        check("sin errores de JavaScript", not errs, "; ".join(errs[:3]))
        b.close()
    print(f"Interfaz: {sum(RESULTS)} de {len(RESULTS)} comprobaciones correctas", flush=True)
    return 0 if all(RESULTS) else 1


if __name__ == "__main__":
    sys.exit(main())
