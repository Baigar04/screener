"""Fase 17: reglas de avisos y lectura de un valor con una fuente simulada."""
import sys, pathlib, types, json
import pandas as pd
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
import fetch_mercado as M


def test_avisos_objetivo():
    assert M.avisos_objetivo({"media": 500, "min": 350, "max": 660}, 320) == []
    assert M.avisos_objetivo({"media": 430166, "min": 213000, "max": 690000}, 160000)[0].startswith("dudoso")
    assert M.avisos_objetivo({"media": 10, "min": 12, "max": 11}, 10)[0].startswith("roto")
    assert M.avisos_objetivo({"media": 20, "min": 5, "max": 15}, 10)[0].startswith("roto")


def test_aviso_cambio():
    assert M.aviso_cambio(2200, 100, 300) is not None          # el ejemplo de Borja: de 100 a 2.200
    assert M.aviso_cambio(80, 400, 300) is not None             # objetivo < 30 % del precio
    assert M.aviso_cambio(425, 475, 312) is None                # TD Cowen, normal


class _T:
    def __init__(self, sym):
        idx = ["0q", "+1q", "0y", "+1y"]
        self.analyst_price_targets = {"current": 312.0, "mean": 500.0, "median": 500.0, "low": 350.0, "high": 660.0}
        self.info = {"numberOfAnalystOpinions": 47, "recommendationMean": 1.28, "currency": "USD", "financialCurrency": "USD"}
        self.earnings_estimate = pd.DataFrame({"avg": [3.83, 4.6, 19.5, 30.0], "low": [3.7, 4.4, 18.9, 24.7], "high": [4.0, 4.9, 20.7, 34.1],
                                               "numberOfAnalysts": [32, 32, 43, 44], "growth": [0.87, 0.89, 0.68, 0.55]}, index=idx)
        self.revenue_estimate = self.earnings_estimate.assign(avg=[34.9e9, 40e9, 175e9, 250e9])
        self.eps_trend = pd.DataFrame({"current": [3.83, 4.6, 19.5, 30.0], "30daysAgo": [3.80, 4.5, 19.4, 30.4], "90daysAgo": [3.60, 4.4, 19.0, 30.3]}, index=idx)
        self.eps_revisions = pd.DataFrame({"upLast30days": [1, 1, 0, 1], "downLast30days": [0, 0, 2, 1]}, index=idx)
        self.recommendations_summary = pd.DataFrame({"period": ["0m"], "strongBuy": [8], "buy": [39], "hold": [3], "sell": [0], "strongSell": [0]})
        hoy = pd.Timestamp(M.NOW.replace(tzinfo=None))
        self.upgrades_downgrades = pd.DataFrame({"Firm": ["TD Cowen", "Viejo"], "FromGrade": ["Buy", "Buy"], "ToGrade": ["Buy", "Hold"],
                                                 "priceTargetAction": ["Lowers", "Lowers"], "currentPriceTarget": [425.0, 300.0], "priorPriceTarget": [475.0, 0.0]},
                                                index=[hoy - pd.Timedelta(days=40), hoy - pd.Timedelta(days=200)])
        self.earnings_history = pd.DataFrame({"epsActual": [3.32, 3.91], "epsEstimate": [3.238, 3.828]}, index=[pd.Timestamp("2026-07-31"), pd.Timestamp("2026-10-31")])

    Ticker = None


def test_leer_y_registro():
    yf = types.SimpleNamespace(Ticker=_T)
    r = M.leer("AVGO", yf)
    assert r["bpa"]["0q"][0] == 3.83 and r["bpa"]["0q"][3] == 32 and r["obj"]["usable"] and r["obj"]["reparto"] == [8, 39, 3, 0, 0]
    assert r["rev"]["0q"]["r90"] == round((3.83 / 3.60 - 1) * 100, 1)
    assert len(r["cambios"]) == 1 and r["cambios"][0][1] == "TD Cowen" and r["cambios"][0][7] is None and r["cambios_retraso"] is True
    assert r["sorpresas"][-1][3] == round((3.91 / 3.828 - 1) * 100, 1)
    # registro: foto 2 días antes y, tras los resultados, BPA real
    cache = {"AVGO": r}
    fila = [{"sym": "AVGO", "resultados": (M.TODAY + M.timedelta(days=2)).isoformat()}]
    reg = []
    assert M.registrar(reg, fila, cache) == (1, 0) and reg[0]["bpa"] == 3.83
    assert M.registrar(reg, fila, cache) == (0, 0)          # no duplica ni reescribe
    reg[0]["fecha"] = "2026-12-09"                          # simula que ya pasó, pero la fuente aún no trae un trimestre nuevo
    assert M.registrar(reg, [{"sym": "AVGO", "resultados": "2026-12-09"}], cache) == (0, 0) and reg[0]["real"] is None
    reg[0]["ult_q"] = "2026-07-31"                          # la foto se hizo cuando el último publicado era el de julio
    n, c = M.registrar(reg, [{"sym": "AVGO", "resultados": "2026-12-09"}], cache)
    assert c == 1 and reg[0]["real"] == 3.91 and reg[0]["trimestre"] == "2026-10-31"


def test_alarma_dudosos_17r():
    import fetch_mercado as M
    assert M.alarmas({"dudoso": 75}, 1749) == []                    # 4,3 % (11-dic): sin alarma
    assert M.alarmas({"dudoso": 202}, 3840) == []                   # 5,3 % (15-dic, universo completo): lo normal, sin alarma
    a = M.alarmas({"dudoso": 300}, 3840)
    assert len(a) == 1 and "7.8 %" in a[0] and "> 7 %" in a[0]
    assert M.alarmas({}, 0) == []
