import math, sys, pathlib
import pandas as pd
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
try:
    import yfinance  # noqa: F401
except ImportError:  # en local sin yfinance: la función no lo usa
    import types
    sys.modules["yfinance"] = types.ModuleType("yfinance")
from fetch_equities import desplit


def _df(close):
    return pd.DataFrame({"Open": close, "High": close, "Low": close, "Close": close, "Volume": [1000.0] * len(close)})


def test_contrasplit_sin_ajustar():
    close = [1.0, 1.02, 0.99, 1.01, 10.1, 10.3, 10.2]  # contrasplit 1:10 sin ajustar
    d = desplit(_df(close))
    r = d["Close"].pct_change().dropna()
    assert r.abs().max() < 0.05
    assert math.isclose(d["Close"].iloc[-1], 10.2)
    assert math.isclose(d["Volume"].iloc[0], 100.0)


def test_split_sin_ajustar_y_movimiento_real():
    close = [100.0, 101.0, 50.4, 51.0, 30.0]  # split 2:1 y luego una caída real del 41 %
    d = desplit(_df(close))
    r = d["Close"].pct_change().dropna()
    assert abs(r.iloc[1]) < 0.01
    assert r.iloc[3] < -0.4


def test_serie_normal_intacta():
    close = [10.0, 10.5, 10.2, 9.8, 10.1]
    assert desplit(_df(close))["Close"].tolist() == close


def test_no_tapa_el_registro_de_splits():
    import fetch_equities as F
    assert isinstance(F.SPLITS, dict)  # el 5-dic una lista con el mismo nombre rompió la descarga de Yahoo
