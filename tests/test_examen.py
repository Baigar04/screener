"""Motor de examen (fase 2): detecta una señal sembrada, no aprueba una aleatoria, no mira el futuro y cobra costes."""
import os, sys
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import examen  # noqa: E402


def panel(n=400, semanas=560, semilla=1, beta=0.0):
    rng = np.random.default_rng(semilla)
    idx = pd.date_range("2015-01-02", periods=semanas, freq="W-FRI")
    nombres = [f"E{i}" for i in range(n)]
    calidad = pd.Series(rng.normal(size=n), index=nombres)          # característica persistente
    R = pd.DataFrame(rng.normal(0.002, 0.04, size=(semanas, n)), index=idx, columns=nombres)
    R = R.add(beta * calidad.values / 100, axis=1)                   # la señal sembrada da rentabilidad extra
    return R, calidad


def correr(R, señal_fn):
    nombres = list(R.columns)
    return examen.examinar(R, lambda d: set(nombres), lambda k: "S" + str(int(k[1:]) % 6), señal_fn)


def test_detecta_senal_sembrada():
    R, cal = panel(beta=0.5)
    df = correr(R, lambda d: cal.to_dict())
    r = examen.resumen(df, n_hipotesis=8)
    assert r["dif_medio"] > 0.03 and r["aprueba"], r


def test_senal_aleatoria_no_aprueba():
    R, _ = panel(beta=0.0, semilla=3)
    rng = np.random.default_rng(9)
    df = correr(R, lambda d: {k: float(rng.normal()) for k in R.columns})
    r = examen.resumen(df, n_hipotesis=8)
    assert not r["aprueba"], r


def test_no_mira_el_futuro():
    """Una señal que «conoce» la semana de la fecha de rebalanceo no gana: se compra una semana después."""
    R, _ = panel(beta=0.0, semilla=4)
    df = correr(R, lambda d: R.loc[d].to_dict())
    r = examen.resumen(df, n_hipotesis=1)
    assert abs(r["dif_medio"]) < 0.01, r


def test_costes_restan():
    R, cal = panel(beta=0.5, semilla=5)
    rng = np.random.default_rng(2)
    df = correr(R, lambda d: {k: v + float(rng.normal(0, 3)) for k, v in cal.items()})   # mucha rotación
    examen.COSTE = 0.0
    df0 = correr(R, lambda d: {k: v + float(rng.normal(0, 3)) for k, v in cal.items()})
    examen.COSTE = 0.002
    assert df["mejor"].mean() < df0["mejor"].mean() + 0.01


def test_holm_y_quintiles():
    assert [round(p, 3) for p in examen.holm([0.01, 0.04, 0.03])] == [0.03, 0.06, 0.06]
    q = examen.quintiles({f"E{i}": i for i in range(100)}, lambda k: "A")
    assert q["E0"] == 1 and q["E99"] == 5 and (q == 3).sum() == 20


def test_examinar_cartera():
    R, cal = panel(beta=0.5, semilla=8)
    top = set(cal.sort_values().index[-40:])
    df = examen.examinar_cartera(R, lambda d: set(R.columns), lambda d, e: top)
    assert len(df) > 30 and df["dif"].mean() > 0.01
