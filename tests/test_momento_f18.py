"""Fase 18 · momento de la publicación de resultados y reacción medida según ese momento."""
import json, subprocess, sys, types
from pathlib import Path

import pandas as pd

try:
    import yfinance  # noqa: F401
except ImportError:  # en local sin yfinance: las funciones probadas no lo usan
    sys.modules["yfinance"] = types.ModuleType("yfinance")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import fetch_equities as F  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
NY, MAD = "America/New_York", "Europe/Madrid"


def test_momento_eeuu_con_hora_real():
    # casos de la sonda del 11-dic: AVGO y ORCL a las 16:00 (tras el cierre), JPM 08:30 y BAC 06:00 (antes de abrir)
    assert F.fecha_momento(pd.Timestamp("2026-12-09 16:00-05:00"), NY) == ("2026-12-09", "c")
    assert F.fecha_momento(pd.Timestamp("2027-01-14 08:30-05:00"), NY) == ("2027-01-14", "a")
    assert F.fecha_momento(pd.Timestamp("2026-10-14 06:00-04:00"), NY) == ("2026-10-14", "a")
    assert F.fecha_momento(pd.Timestamp("2026-03-02 11:00-05:00"), NY) == ("2026-03-02", "s")
    assert F.fecha_momento(pd.Timestamp(1804107600, unit="s"), NY) == ("2027-03-03", "c")   # marca de tiempo en segundos


def test_momento_fuera_de_eeuu_sin_hora_y_fecha_local():
    # Santander: la fecha es la de Madrid (no la de Nueva York) y la hora no es fiable → «?»
    assert F.fecha_momento(pd.Timestamp("2025-04-30 02:00-04:00"), MAD) == ("2025-04-30", "?")
    assert F.fecha_momento(pd.Timestamp("2024-10-29 07:00-04:00"), MAD) == ("2024-10-29", "?")
    # 00:00 UTC exacto = fecha sin hora: la fecha UTC, momento «?» (antes salía el día anterior por la zona de Nueva York)
    assert F.fecha_momento(pd.Timestamp("2026-10-27 20:00-04:00"), MAD) == ("2026-10-28", "?")
    assert F.fecha_momento(pd.Timestamp("2026-10-27 20:00-04:00"), NY) == ("2026-10-28", "?")


def _reac(t, c, f, mo):
    expr = f"reaccionUna({json.dumps(t)}, {json.dumps(c)}, {json.dumps(f)}, {json.dumps(mo)})"
    out = subprocess.run(["node", str(ROOT / "tests/js_eval.mjs"), str(ROOT / "assets/ficha.js"), "reaccionUna", expr],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)


T = ["2026-01-12", "2026-01-13", "2026-01-14", "2026-01-15", "2026-01-16"]
C = [100, 110, 121, 133.1, 146.41]


def test_reaccion_segun_momento():
    assert _reac(T, C, "2026-01-14", "c")["desde"] == "2026-01-14" and _reac(T, C, "2026-01-14", "c")["hasta"] == "2026-01-15"
    r = _reac(T, C, "2026-01-14", "a"); assert (r["desde"], r["hasta"]) == ("2026-01-13", "2026-01-14") and abs(r["v"] - 10) < 1e-9
    r = _reac(T, C, "2026-01-14", "s"); assert (r["desde"], r["hasta"]) == ("2026-01-13", "2026-01-14")
    r = _reac(T, C, "2026-01-14", None); assert (r["desde"], r["hasta"], r["mo"]) == ("2026-01-13", "2026-01-15", "?")
    assert abs(r["v"] - 21) < 1e-9


def test_reaccion_fecha_sin_sesion_y_bordes():
    t = ["2026-01-09", "2026-01-12", "2026-01-13"]; c = [100, 105, 110]   # resultados el sábado 10
    assert (_reac(t, c, "2026-01-10", "c")["desde"], _reac(t, c, "2026-01-10", "c")["hasta"]) == ("2026-01-09", "2026-01-12")
    assert (_reac(t, c, "2026-01-10", "a")["desde"], _reac(t, c, "2026-01-10", "a")["hasta"]) == ("2026-01-09", "2026-01-12")
    assert _reac(t, c, "2026-01-13", "c") is None          # aún no hay sesión siguiente
    assert _reac(t, c, "2026-01-09", "a") is None          # no hay sesión anterior
