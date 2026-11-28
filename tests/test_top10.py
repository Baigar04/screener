"""R4: piezas puras del top 10 por plazo (reglas fijadas antes de mirar)."""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import top10 as T  # noqa: E402


def test_tope_por_sector():
    c = ["a", "b", "c", "d", "e", "f"]
    sec = {"a": "X", "b": "X", "c": "X", "d": "X", "e": "Y", "f": None}
    assert T.tope_sector(c, sec, n=5, maxs=3) == ["a", "b", "c", "e", "f"]


def test_termometro_a_fecha_usa_el_mes_anterior():
    hist = [["2020-01", 10.0], ["2020-02", 40.0], ["2020-03", 5.0]]
    assert T.alerta_en(hist, 30, "2020-03") is True     # usa febrero
    assert T.alerta_en(hist, 30, "2020-04") is False    # usa marzo
    assert T.alerta_en(hist, 30, "2020-01") is False    # sin dato anterior


def test_filtro_corto():
    idx = pd.date_range("2020-01-03", periods=60, freq="W-FRI")
    sube = pd.Series(np.linspace(100, 160, 60), index=idx)
    baja = pd.Series(np.linspace(160, 100, 60), index=idx)
    sube = sube * (1 + 0.01 * np.sin(np.arange(60)))          # algo de volatilidad
    vertical = sube.copy()
    vertical.iloc[-1] = sube.iloc[-2] * 1.6
    cohete = pd.Series(np.geomspace(10, 100, 60), index=idx)   # +100 % largo en 26 semanas: fuera (lotería)
    P = pd.DataFrame({"sube": sube, "baja": baja, "vertical": vertical, "cohete": cohete})
    Bm = pd.DataFrame({k: pd.Series(100.0, index=idx) for k in P.columns})
    ok, rel, orden = T.señales_corto(P, Bm)
    assert bool(ok["sube"].iloc[-1]) and not bool(ok["baja"].iloc[-1]) and not bool(ok["vertical"].iloc[-1]) and not bool(ok["cohete"].iloc[-1])
    assert orden["sube"].iloc[-1] > 0
    assert not bool(ok["sube"].iloc[30])     # aún sin 40 semanas de media


def test_criterio_de_aprobado():
    f = [f"{2016 + i // 4}-0{1 + 3 * (i % 4)}-01" for i in range(40)]
    assert T.stats_examen([1.0 + (i % 3) * 0.5 for i in range(40)], f)["aprueba"] is True
    assert T.stats_examen([(-1) ** i * 2.0 for i in range(40)], f)["aprueba"] is False
    assert T.stats_examen([1.0] * 5, f[:5])["aprueba"] is False


def test_seguimiento_semanal_encadenado():
    seg = T.seguir(None, [("A", "IDX")], {"A": 100.0}, {"IDX": 50.0}, "2026-W48", "2026-11-28")
    assert seg["serie"] == [] and seg["foto"]["items"][0][1] == 100.0
    seg = T.seguir(seg, [("A", "IDX")], {"A": 110.0}, {"IDX": 52.5}, "2026-W48", "2026-11-29")   # misma semana: solo en curso
    assert seg["serie"] == [] and abs(seg["en_curso"]["ex"] - 5.0) < 1e-9
    seg = T.seguir(seg, [("B", "IDX")], {"A": 110.0, "B": 20.0}, {"IDX": 52.5}, "2026-W49", "2026-12-05")
    assert seg["serie"][0][2] == 5.0 and seg["foto"]["items"][0][0] == "B"
    seg = T.seguir(seg, [("B", "IDX")], {"B": 22.0}, {"IDX": 52.5}, "2026-W50", "2026-12-12")
    assert seg["serie"][1][2] == 10.0 and abs(seg["serie"][1][3] - 15.5) < 1e-9


def test_fuera_preferentes_de_taiwan():
    U = [{"sym": "2882B.TW", "mcap_usd": 5e9, "mercado": "Taiwán"}, {"sym": "2882.TW", "mcap_usd": 5e9, "mercado": "Taiwán"}]
    assert all(not T.PREFERENTE.match(r["sym"]) for r in T.preparar(U)[0])
    assert T.PREFERENTE.match("2881B.TW") and not T.PREFERENTE.match("2330.TW")
