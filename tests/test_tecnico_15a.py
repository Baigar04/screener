"""Fase 15a: el técnico se calcula sobre los precios del gráfico y la rentabilidad a 1 año es de año natural."""
import sys, pathlib
import pandas as pd
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
try:
    import yfinance  # noqa: F401
except ImportError:
    import types
    sys.modules["yfinance"] = types.ModuleType("yfinance")
from fetch_equities import technical


def _df(close, idx):
    return pd.DataFrame({"Open": close, "High": close, "Low": close, "Close": close, "Volume": [1000.0] * len(close)}, index=idx)


def test_media_200_y_rentabilidad_anual():
    idx = pd.bdate_range("2024-01-01", "2026-12-08")
    close = [100 + 0.05 * i for i in range(len(idx))]
    tec, s50, s200 = technical(_df(close, idx))
    assert abs(tec["sma200"] - sum(close[-200:]) / 200) < 0.01
    ref = idx[idx <= idx[-1] - pd.Timedelta(days=365)][-1]
    esperado = (close[-1] / close[list(idx).index(ref)] - 1) * 100
    assert abs(tec["r1a"] - esperado) < 0.01
    assert tec["sobre_mm200"] is True and tec["fecha_precio"] == "2026-12-08"


def test_sin_un_anio_de_historia_no_hay_r1a():
    idx = pd.bdate_range("2026-03-02", "2026-12-08")
    tec, _, _ = technical(_df([50.0 + i * 0.1 for i in range(len(idx))], idx))
    assert tec["r1a"] is None
