"""Fase 21: lectura técnica según Murphy con series construidas a mano (reglas en claude/murphy-f21-reglas.md)."""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import murphy as M  # noqa: E402


def velas(closes, rango=0.01, start="2024-01-01"):
    c = pd.Series(closes, dtype=float, index=pd.bdate_range(start, periods=len(closes)))
    return pd.DataFrame({"Open": c, "High": c * (1 + rango), "Low": c * (1 - rango), "Close": c, "Volume": 1e6})


def onda(n, base=100, amp=10, per=40, tendencia=0.0):
    i = np.arange(n)
    return base + amp * np.sin(2 * np.pi * i / per) + tendencia * i


def test_pivotes_y_niveles_mas_cercanos():
    # oscila entre ~90 y ~110; acaba subiendo hacia 100: soporte ≈ último mínimo (89,1), resistencia ≈ máximo (111,1)
    c = list(onda(300)) + [95, 97, 99, 100]
    m = M.niveles(velas(c))
    assert 88 < m["soporte"]["p"] < 100 and m["soporte"]["origen"].startswith("mínimo")
    assert 100 < m["resistencia"]["p"] < 112 and m["resistencia"]["origen"].startswith("máximo")
    assert abs(m["resistencia"]["rompe"] - m["resistencia"]["p"] * 1.03) < 0.002        # regla del 3 % (pp. 97-98)
    # el nivel es la vela real de su fecha (intradía) y lleva el cierre de ese día
    df = velas(c)
    d = m["resistencia"]["fecha"]
    assert abs(df.loc[d, "High"] - m["resistencia"]["p"]) < 0.01 and abs(df.loc[d, "Close"] - m["resistencia"]["cierre"]) < 0.01


def test_cambio_de_papeles_un_maximo_roto_es_soporte():
    # techo en ~110 durante meses y luego sube a 130 y se queda: el antiguo máximo (110) pasa a ser soporte (pp. 87-89)
    c = list(onda(260, base=100, amp=10)) + list(np.linspace(111, 130, 15)) + [130 + (i % 3) for i in range(40)]
    m = M.niveles(velas(c, rango=0.002))
    s = m["soporte"]
    assert s["cambio_papel"] or s["origen"].startswith("mínimo")
    assert m["ruptura"] is None or m["ruptura"]["lado"] == "alcista"


def test_ruptura_valida_tres_por_ciento_o_dos_cierres():
    assert M._valida([100, 103.1], 100, +1)              # un cierre un 3 % más allá
    assert M._valida([100.5, 100.6], 100, +1)            # dos cierres seguidos más allá
    assert not M._valida([100.5, 99, 100.4, 99], 100, +1)  # cierres sueltos por encima: no vale
    assert M._valida([96.9], 100, -1) and not M._valida([99.5, 100.2], 100, -1)


def test_retroceso_entre_un_tercio_y_la_mitad():
    # sube de 100 a 200 y corrige a 160: ha devuelto el 40 % (zona 33-50 %, p. 112)
    c = [100] * 30 + list(np.linspace(100, 200, 120)) + list(np.linspace(200, 160, 30))
    r = M.retroceso(velas(c, rango=0.001), 1.5)
    assert r and r["sube"] and 37 <= r["pct"] <= 43 and r["zona"] == "33-50 %"
    assert abs(r["n50"] - 150) < 1.5 and abs(r["n33"] - 166.7) < 1.5


def test_rsi_umbral_80_en_tendencia_fuerte():
    c = list(np.linspace(50, 150, 400))
    df = velas(c)
    t = M.tendencias(df["Close"])
    assert t["diaria"] == "alcista" and t["semanal"] == "alcista" and t["fuerte"]
    r = M.lectura_rsi(df, t["fuerte"], t["diaria"])
    assert r["alto"] == 80 and r["bajo"] == 20                       # cap. 10, p. 266
    assert M.lectura_rsi(df, False, "mixta")["alto"] == 70


def test_divergencia_bajista_y_su_confirmacion():
    # subida fuerte (RSI > 70), corrección, nuevo máximo algo más alto con subida lenta (RSI más bajo) y caída
    base = list(100 + np.sin(np.arange(150)))
    sube = list(np.linspace(100, 130, 12))
    cae = list(np.linspace(130, 122, 8))
    sube2 = [122 + 0.36 * i + (1.5 if i % 2 else -1.5) for i in range(25)] + [131]   # sube a tirones: RSI más bajo
    cae2 = list(np.linspace(131, 118, 10))
    df = velas(base + sube + cae + sube2 + cae2, rango=0.0005)
    r = M.lectura_rsi(df, False, "alcista")
    assert r["div"] and r["div"]["tipo"] == "bajista" and r["div"]["r1"] > 70 and r["div"]["r2"] < r["div"]["r1"]
    assert r["div"]["confirmada"]                                    # el RSI cae bajo el valle entre los picos (p. 268)


def test_fuerza_relativa():
    idx = pd.Series(np.linspace(100, 110, 200), index=pd.bdate_range("2024-01-01", periods=200))
    gana = pd.Series(np.linspace(100, 140, 200), index=idx.index)
    pierde = pd.Series(np.linspace(100, 95, 200), index=idx.index)
    assert M.fuerza(gana, idx)["sube"] and M.fuerza(gana, idx)["c3m"] > 0
    assert not M.fuerza(pierde, idx)["sube"] and M.fuerza(pierde, idx)["c3m"] < 0
    assert M.fuerza(gana, None) is None


def test_plan_recompensa_riesgo_tres_a_uno():
    niv = {"soporte": {"p": 95.0}, "resistencia": {"p": 130.0}}
    p = M.plan(100.0, niv, 2.0)          # protección 93, riesgo 7, premio 30: 4,3 a 1
    assert p["stop"] == 93.0 and p["rr"] == 4.3 and p["ok"]
    p = M.plan(100.0, {"soporte": {"p": 95.0}, "resistencia": {"p": 110.0}}, 2.0)
    assert p["rr"] == 1.4 and not p["ok"]                           # no llega al 3 a 1 (p. 419)


def test_invalidacion_es_el_ultimo_minimo_de_reaccion():
    m = {"ult_min": {"p": 90.0}, "ult_max": {"p": 120.0}}
    assert M.invalidacion(m, "Alcista") == 90.0 and M.invalidacion(m, "Bajista") == 120.0 and M.invalidacion(m, "Neutral") is None


def test_lectura_completa_y_mercado_lateral():
    c = list(onda(400, amp=4, per=20))
    m = M.lectura(velas(c))
    assert m and m["lateral"] and m["diaria"] in ("mixta", "alcista", "bajista")
    assert m["soporte"]["p"] < m["precio"] < m["resistencia"]["p"]
    assert M.lectura(velas([100] * 50)) is None                    # historia insuficiente


# ---- front: la frase y las tablas dicen lo que dicen los datos ----
import json, re, subprocess  # noqa: E401,E402
from pathlib import Path  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
NOMBRES = "LB,TCLS,daysTo,lecTecnico,lecMurphy,tabMurphy"
AYUDAS = ("globalThis.nf=(v,d=2)=>v==null?'—':Number(v).toLocaleString('es-ES',{minimumFractionDigits:d,maximumFractionDigits:d});"
          "globalThis.sgn=(v,d=1)=>(v>0?'+':v<0?'−':'')+nf(Math.abs(v),d);globalThis.esc=(s)=>String(s);globalThis.fmtDate=(s)=>s;"
          "globalThis.today=()=>'2026-12-15';")
EJ = {"precio": 348.12, "atr": 14.2, "diaria": "mixta", "semanal": "bajista", "m50_dir": "sube", "m200_dir": "plana", "m40s": 360.5,
      "m40s_dir": "baja", "lateral": False, "fuerte": False,
      "soporte": {"p": 335.81, "cierre": 338.2, "fecha": "2026-09-16", "origen": "mínimo", "cambio_papel": False, "dist": -3.5, "rompe": 325.74},
      "resistencia": {"p": 356.43, "cierre": 360.1, "fecha": "2026-07-02", "origen": "mínimo", "cambio_papel": True, "dist": 2.4, "rompe": 367.12},
      "ruptura": None, "ult_min": {"p": 278.0, "fecha": "2026-11-25"}, "ult_max": {"p": 369.8, "fecha": "2026-11-12"},
      "retro": {"pct": 76, "zona": "más de dos tercios", "sube": False, "filtro": 20, "desde": ["2026-06-03", 495.0], "hasta": ["2026-11-25", 278.0],
                "n33": 349.6, "n50": 386.5, "n66": 422.7},
      "rsi": {"v": 56.4, "alto": 70, "bajo": 30, "estado": "neutral", "div": None},
      "fr_indice": {"sube": True, "c3m": 11.4}, "fr_sector": {"sube": False, "c3m": -2.0},
      "plan": {"stop": 321.61, "objetivo": 356.43, "riesgo_pct": 7.6, "premio_pct": 2.4, "rr": 0.3, "ok": False}, "ref_nombre": "el S&P 500"}


def js(expr):
    out = subprocess.run(["node", str(ROOT / "tests/js_eval.mjs"), str(ROOT / "assets/ficha.js"), NOMBRES, f"(() => {{ {AYUDAS} return {expr}; }})()"],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)


txt = lambda h: re.sub(r"<[^>]+>", "", h)  # noqa: E731


def test_front_frase_de_murphy():
    t = txt(js(f"lecTecnico({{veredicto:'Neutral', sobre_mm200:true}}, {json.dumps(EJ)}, 'USD')"))
    assert t.startswith("Según Murphy") and "Señal corta del screener (medias y RSI): neutral, con el precio sobre su media de 200 sesiones." in t
    assert "tendencia diaria es mixta y la semanal bajista" in t
    assert "soporte 335,81" in t and "resistencia 356,43" in t and "antiguo mínimo del 2026-07-02" in t
    assert "cierre sobre 367,12 USD" in t and "intradía no basta" in t
    assert "76 %" in t and "más de dos tercios" in t
    assert "RSI 56, sin extremos (umbrales 70/30)" in t
    assert "frente al S&P 500 al alza (línea sobre su media de 50 sesiones; +11,4 % en 3 meses) y frente a su sector a la baja (línea bajo su media de 50 sesiones; −2,0 % en 3 meses)" in t
    assert t.endswith("Sin ventaja demostrada.")


def test_front_tendencia_fuerte_y_sin_resistencia():
    m = dict(EJ, diaria="alcista", semanal="alcista", fuerte=True, resistencia=None,
             rsi={"v": 78, "alto": 80, "bajo": 20, "estado": "neutral", "div": {"tipo": "bajista", "confirmada": False, "r1": 85, "r2": 76, "f1": "a", "f2": "b"}})
    t = txt(js(f"lecMurphy({json.dumps(m)}, 'USD')"))
    assert "coinciden, tendencia fuerte" in t and "Sin resistencia en el último año" in t and "divergencia bajista sin confirmar" in t
    assert "umbrales 80/20" in t


def test_front_tablas_y_plan_tras_resultados():
    h = txt(js(f"tabMurphy({json.dumps(EJ)}, 'USD', '2026-12-20')"))
    assert "Plan tras resultados (2026-12-20)" in h and "0,3 a 1" in h and "no llega al 3 a 1" in h
    assert "367,12" in h and "antiguo mínimo (cambio de papeles)" in h and "Retroceso del último tramo" in h
    assert "Konkorde no está en Murphy" in h and "cap. 19, p. 476" in h
    assert "Plan por reglas" in txt(js(f"tabMurphy({json.dumps(EJ)}, 'USD', '2027-03-01')"))


def test_validacion_cuadra_con_las_velas(tmp_path, monkeypatch):
    """La validación (bloquea la publicación) recalcula: cada nivel es la vela de su fecha y queda al lado correcto del precio."""
    c = list(onda(300)) + [95, 97, 99, 100]
    df = velas(c)
    m = M.lectura(df)
    (tmp_path / "t").mkdir()
    (tmp_path / "p").mkdir()
    v = {"t": [d.strftime("%Y-%m-%d") for d in df.index], "h": list(df.High), "l": list(df.Low), "c": list(df.Close)}
    (tmp_path / "p" / "X.json").write_text(json.dumps(v))
    (tmp_path / "t" / "X.json").write_text(json.dumps({"sym": "X", "murphy": m}))
    monkeypatch.setenv("VALIDATE_DATA_DIR", str(tmp_path))
    import importlib
    import validate as V
    importlib.reload(V)
    F = [{"sym": "X", "precio": m["precio"], "soporte": m["soporte"]["p"], "resistencia": m["resistencia"]["p"]}]
    assert "1/1 lecturas cuadran" in V.v_murphy(F)
    assert V.murphy_errores(m, F[0], v) == []
    malo = json.loads(json.dumps(m))
    malo["soporte"]["p"] = m["soporte"]["p"] + 0.5
    assert any("no coincide con la vela" in e for e in V.murphy_errores(malo, F[0], v))
    malo["resistencia"]["p"] = m["precio"] - 1
    assert any("no queda por encima" in e for e in V.murphy_errores(malo, F[0], v))


def test_ruptura_solo_si_es_reciente():
    # rompe el techo de 110 hace 5 sesiones: «acaba de romper»; si lleva 40 sesiones por encima, ya no
    base = list(onda(260, base=100, amp=10))
    m = M.niveles(velas(base + [109] * 10 + [114, 115, 116, 117, 118], rango=0.002))
    assert m["ruptura"] and m["ruptura"]["lado"] == "alcista"
    m = M.niveles(velas(base + [114 + (i % 2) for i in range(40)], rango=0.002))
    assert m["ruptura"] is None


def test_retroceso_con_vela_rota_de_la_fuente():
    # 21 (16-dic): en 14 valores Yahoo dio la última vela con el máximo por debajo del cierre (o vacío) y el retroceso salía
    # negativo (−3 %); la validación quitó la lectura. El cierre también cuenta como extremo.
    c = list(np.linspace(150, 100, 40)) + list(np.linspace(100, 200, 120))
    df = velas(c, rango=0.001)
    df.iloc[-1, df.columns.get_loc("High")] = float("nan")
    df.iloc[-1, df.columns.get_loc("Close")] = 206.0
    r = M.retroceso(df, 1.5)
    assert r and r["pct"] >= 0 and r["zona"] == "sin retroceso"


def test_valor_de_centimos_nivel_distinto_del_precio():
    # 21 (16-dic): MDF.MC (0,194) tenía soporte 0,193 y con 2 decimales ambos salían 0,19; la validación quitó la lectura
    c = list(onda(300, base=0.20, amp=0.01)) + [0.195, 0.1945, 0.194]
    m = M.lectura(velas(c, rango=0.005))
    assert m["soporte"]["p"] < m["precio"] < m["resistencia"]["p"]
