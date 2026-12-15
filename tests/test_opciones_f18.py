"""Fase 18 · opciones del evento: vencimiento, fiabilidad, movimiento implícito y probabilidades (Natenberg, ap. B)."""
import math, sys, types
from datetime import date
from pathlib import Path

import pandas as pd

try:
    import yfinance  # noqa: F401
except ImportError:
    sys.modules["yfinance"] = types.ModuleType("yfinance")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import fetch_opciones as O  # noqa: E402


def test_vencimiento_segun_momento():
    v = ["2026-12-11", "2026-12-14", "2026-12-18"]
    assert O.elegir_vencimiento(v, "2026-12-14", "c") == "2026-12-18"     # tras el cierre: el del mismo día no lo recoge
    assert O.elegir_vencimiento(v, "2026-12-14", "a") == "2026-12-14"     # antes de abrir: sí
    assert O.elegir_vencimiento(v, "2026-12-14", "?") == "2026-12-18"
    assert O.elegir_vencimiento(v, "2026-12-19", "c") is None


def _op(k, bid, ask, oi=500, iv=0.6):
    return {"strike": k, "bid": bid, "ask": ask, "openInterest": oi, "impliedVolatility": iv}


AHORA = pd.Timestamp("2026-12-14 19:00", tz="UTC")   # 14:00 en Nueva York; vence el 18 a las 16:00


def test_calculo_a_mano():
    calls = [_op(95, 7.9, 8.1), _op(100, 4.9, 5.1), _op(105, 2.9, 3.1, iv=0.55), _op(110, 1.4, 1.6, iv=0.5), _op(115, 0.6, 0.8, iv=0.48)]
    puts = [_op(85, 0.5, 0.7, iv=0.75), _op(90, 1.2, 1.4, iv=0.7), _op(95, 2.4, 2.6, iv=0.65), _op(100, 4.9, 5.1), _op(105, 7.9, 8.1)]
    r = O.calcular(calls, puts, 100.0, "2026-12-18", AHORA)
    assert r["fiable"] and r["strike"] == 100
    assert r["mov"] == 10.0 and r["rango"] == [90.0, 110.0]               # (5 + 5) / 100
    assert r["forward"] == 100.0                                         # 100 + 5 − 5
    t = (pd.Timestamp("2026-12-18 16:00", tz="America/New_York") - AHORA).total_seconds() / (365 * 86400)
    assert abs(r["t_anios"] - t) < 1e-5
    p5 = next(x for x in r["probs"] if x["nivel"] == 5)                  # K = 105, volatilidad de la call 105 (0,55)
    d = math.log(105 / 100) / (0.55 * math.sqrt(t))
    assert not p5["aprox"] and p5["iv"] == 0.55 and abs(p5["prob"] - round(100 * (1 - O.ncdf(d)), 1)) < 1e-9
    m10 = next(x for x in r["probs"] if x["nivel"] == -10)               # K = 90, volatilidad de la put 90 (0,70): por debajo
    d = math.log(90 / 100) / (0.70 * math.sqrt(t))
    assert m10["iv"] == 0.7 and abs(m10["prob"] - round(100 * O.ncdf(d), 1)) < 1e-9
    m15 = next(x for x in r["probs"] if x["nivel"] == -15)               # K = 85: put 85 fiable
    assert not m15["aprox"]
    p15 = next(x for x in r["probs"] if x["nivel"] == 15)                # K = 115: call 115 fiable (0,48)
    assert p15["iv"] == 0.48


def test_cadena_no_fiable_no_se_muestra():
    calls = [_op(100, 0.0, 0.0, iv=0.00001)]; puts = [_op(100, 0.0, 0.0, iv=0.00001)]     # fuera de sesión (sonda del 11-dic)
    r = O.calcular(calls, puts, 100.0, "2026-12-18", AHORA)
    assert not r["fiable"] and any("sin compra o venta" in m for m in r["motivos"]) and "mov" not in r
    r = O.calcular([_op(100, 4, 6)], [_op(100, 4.9, 5.1)], 100.0, "2026-12-18", AHORA)    # diferencial 40 %
    assert not r["fiable"] and any("diferencial" in m for m in r["motivos"])
    r = O.calcular([_op(100, 4.9, 5.1, oi=50)], [_op(100, 4.9, 5.1)], 100.0, "2026-12-18", AHORA)
    assert not r["fiable"] and any("interés abierto" in m for m in r["motivos"])


def test_aproximacion_si_no_hay_volatilidad_en_ese_precio():
    calls = [_op(100, 4.9, 5.1)]; puts = [_op(100, 4.9, 5.1)]
    r = O.calcular(calls, puts, 100.0, "2026-12-18", AHORA)
    assert r["fiable"] and all(x["aprox"] and x["iv"] == 0.6 for x in r["probs"])


def test_sesion_y_reaccion():
    assert O.en_sesion(pd.Timestamp("2026-12-14 19:00", tz="UTC"))
    assert not O.en_sesion(pd.Timestamp("2026-12-11 07:20", tz="UTC"))
    assert not O.en_sesion(pd.Timestamp("2026-12-12 19:00", tz="UTC"))   # sábado
    t = ["2026-01-12", "2026-01-13", "2026-01-14", "2026-01-15"]; c = [100, 110, 121, 133.1]
    assert O.reaccion(t, c, "2026-01-13", "c") == 10.0
    assert O.reaccion(t, c, "2026-01-13", "a") == 10.0 and O.reaccion(t, c, "2026-01-14", "a") == 10.0
    assert O.reaccion(t, c, "2026-01-13", "?") == 21.0


def test_registro_una_foto_y_vigencia():
    c = {"f": "2026-12-12T19:00:00+00:00", "fiable": True, "fecha_res": "2026-12-14", "momento": "c", "venc": "2026-12-18",
         "precio": 100, "mov": 10.0, "iv_straddle": 0.6}
    reg = []
    assert O.registrar(reg, {"X": c})[0] == 1 and O.registrar(reg, {"X": dict(c, mov=12.0)})[0] == 0
    assert reg[0]["mov_impl"] == 10.0                                     # nunca se reescribe una foto
    assert O.vigente(c, date(2026, 12, 14)) and not O.vigente(c, date(2026, 12, 16))


def test_f18_straddle_interpolado_si_el_strike_queda_lejos():
    """15-dic (GIS): precios de ejercicio cada 2,5 y la acción a 31,2: se interpola entre 30 y 32,5."""
    calls = [_op(30, 1.35, 1.45), _op(32.5, 0.25, 0.3)]
    puts = [_op(30, 0.25, 0.3), _op(32.5, 1.6, 1.7)]
    r = O.calcular(calls, puts, 31.2, "2026-12-18", AHORA)
    w = (31.2 - 30) / 2.5
    s_esp = (1 - w) * (1.4 + 0.275) + w * (0.275 + 1.65)
    assert r["fiable"] and r["interp"]["k_lo"] == 30 and r["interp"]["k_hi"] == 32.5
    assert abs(r["straddle"] - round(s_esp, 3)) < 1e-3 and abs(r["mov"] - round(100 * s_esp / 31.2, 2)) < 1e-2
    # sin la interpolación habría salido 1,675 / 31,2 = 5,37 % (con valor intrínseco)
    r2 = O.calcular([_op(30, 1.35, 1.45)], [_op(30, 0.25, 0.3)], 31.2, "2026-12-18", AHORA)
    assert not r2["fiable"] and "dos lados" in r2["motivos"][0]


def test_f18_sesion_desde_las_10_y_ventana_del_evento():
    assert not O.en_sesion(pd.Timestamp("2026-12-15 14:35", tz="UTC"))   # 9:35 en Nueva York: cotizaciones vacías
    assert O.en_sesion(pd.Timestamp("2026-12-15 15:05", tz="UTC"))
    hoy = O.TODAY
    c = {"fiable": True, "f": f"{hoy}T15:00:00+00:00", "fecha_res": str(hoy + __import__('datetime').timedelta(days=86))}
    assert not O.vigente(c, hoy)                                          # resultados a 3 meses (ORCL tras publicar)
    c["fecha_res"] = str(hoy + __import__('datetime').timedelta(days=2))
    assert O.vigente(c, hoy)
