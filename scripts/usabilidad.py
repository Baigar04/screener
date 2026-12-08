"""Medición de usabilidad (fases 1 y 11): 5 tareas por el camino más corto, sin atajos de teclado,
con la memoria del navegador vacía. Se ejecuta con el banco de pruebas local (pg = página de Playwright, 1280×900).
Tiempo estimado = 2,5 s por clic + 0,3 s por tecla + 1 s por 600 px de desplazamiento + 4 s por pantalla nueva."""
import json

ALTO = 900


class Medidor:
    def __init__(self, pg, base):
        self.pg, self.base = pg, base
        self.clics = self.teclas = self.scroll = 0
        self.pantallas = 1

    def limpio(self, ruta="#/hoy"):
        self.pg.goto(self.base + ruta)
        self.pg.evaluate("localStorage.clear(); sessionStorage.clear()")
        self.pg.goto(self.base + "#/hoy")
        self.pg.reload()
        self.pg.wait_for_timeout(1500)
        if ruta != "#/hoy":
            self.pg.goto(self.base + ruta)
            self.pg.wait_for_timeout(1200)
        self.clics = self.teclas = self.scroll = 0
        self.pantallas = 1

    def _visible(self, loc):
        loc.wait_for(state="attached", timeout=20000)
        b = loc.bounding_box()
        y = self.pg.evaluate("scrollY")
        if b and b["y"] + b["height"] > ALTO:
            self.scroll += b["y"] + b["height"] - ALTO + 40
        elif b and b["y"] < 0:
            self.scroll += -b["y"] + 40
        return y

    def clic(self, sel):
        loc = self.pg.locator(sel).first
        self._visible(loc)
        h = self.pg.evaluate("location.hash")
        loc.click()
        self.clics += 1
        self.pg.wait_for_timeout(1200)
        if self.pg.evaluate("location.hash") != h:
            self.pantallas += 1

    def escribir(self, sel, texto, enter=True):
        self.clic(sel)
        h = self.pg.evaluate("location.hash")
        self.pg.keyboard.type(texto)
        self.teclas += len(texto)
        self.pg.wait_for_timeout(800)
        if enter:
            self.pg.keyboard.press("Enter")
            self.teclas += 1
            self.pg.wait_for_timeout(1500)
        if self.pg.evaluate("location.hash") != h:
            self.pantallas += 1

    def ver(self, sel):
        """La respuesta está en sel: suma el desplazamiento necesario para verla y devuelve su texto."""
        loc = self.pg.locator(sel).first
        loc.wait_for(state="visible", timeout=30000)
        self._visible(loc)
        return loc.inner_text()[:160].replace("\n", " ")

    def resultado(self, tarea, respuesta, primera, atasco=""):
        t = 2.5 * self.clics + 0.3 * self.teclas + self.scroll / 600 + 4 * self.pantallas
        return {"tarea": tarea, "clics": self.clics, "teclas": self.teclas, "desplazamiento_px": round(self.scroll),
                "pantallas": self.pantallas, "tiempo_s": round(t), "respuesta_en_primera_pantalla": primera,
                "respuesta": respuesta, "atasco": atasco}


def medir(pg, base):
    m, out = Medidor(pg, base), []

    # a) ¿Está hoy el mercado en riesgo?
    m.limpio()
    r = m.ver(".hoy-riesgo")
    out.append(m.resultado("a) ¿Está hoy el mercado en riesgo?", r, m.clics == 0))

    # b) Comparar AAPL y MSFT
    m.limpio()
    m.escribir("#gq", "AAPL")
    m.clic("[data-cmp-toggle]")
    m.escribir("#gq", "MSFT")
    m.clic("[data-cmp-toggle]")
    ok = "comparar" in pg.evaluate("location.hash")
    r = m.ver("#view table, #view .cmp") if ok else ""
    out.append(m.resultado("b) Comparar AAPL y MSFT", r, ok, "" if ok else "El comparador no se abre al tener 2 valores"))

    # c) ¿Cuánto perdería mi cartera en una crisis como 2008? (desde cero: Watchlist vacía)
    m.limpio()
    m.escribir("#gq", "AAPL")
    m.clic("[data-watch]")
    m.escribir("#gq", "MSFT")
    m.clic("[data-watch]")
    m.clic('[data-area="hoy"]')
    m.clic("[data-crisis]")
    txt = pg.inner_text("#view")
    ok = "2008" in txt and "al menos 2 valores" not in txt
    fila = pg.locator("#view tr", has_text="2008").first
    r = m.ver('#view tr:has-text("2008")') if ok and fila.count() else txt[:160]
    atasco = "" if ok else "Escenarios no muestra la pérdida de la cartera"
    out.append(m.resultado("c) Crisis como 2008 · desde cero", r, ok, atasco))
    # c') con la Watchlist ya llena
    clics, teclas, pant, scr = m.clics, m.teclas, m.pantallas, m.scroll
    m.clics = m.teclas = m.scroll = 0
    m.pantallas = 1
    m.pg.goto(base + "#/hoy")
    m.pg.wait_for_timeout(1500)
    m.clic("[data-crisis]")
    out.append(m.resultado("c') Crisis como 2008 · con Watchlist llena", r, ok, atasco))
    m.clics, m.teclas, m.pantallas, m.scroll = clics, teclas, pant, scr

    # d) Diez empresas europeas baratas y de calidad
    m.limpio()
    m.clic('[data-area="screener"]')
    m.clic('[data-scr="Europa"]')
    m.clic('[data-tmpl="Calidad a precio razonable"]')
    n = pg.evaluate("document.querySelectorAll('#view table tbody tr').length")
    mot = pg.evaluate("document.querySelectorAll('#view .mot').length")
    r = m.ver("#view table tbody tr")
    out.append(m.resultado("d) Diez empresas europeas baratas y de calidad", f"{n} filas · {mot} con motivo · {r}", n >= 10,
                           "" if n >= 10 else f"solo {n} resultados"))

    # e) Añadir un valor a la Watchlist
    m.limpio()
    m.escribir("#gq", "AAPL")
    m.clic("[data-watch]")
    ok = "AAPL" in json.dumps(pg.evaluate("Object.entries(localStorage)"))
    out.append(m.resultado("e) Añadir un valor a la Watchlist", "AAPL en la Watchlist" if ok else "no se guardó", ok))
    return out
