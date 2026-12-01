"""Ra1: piezas puras del Radar de modas (reglas fijadas antes de mirar)."""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import fetch_radar as R  # noqa: E402


def test_fases_en_orden():
    assert R.fase_de(95, 0, 30, False) == "Euforia"
    assert R.fase_de(80, -30, 5, False) == "Agotamiento"
    assert R.fase_de(50, 0, -20, True) == "Agotamiento"
    assert R.fase_de(50, 0, -20, False) == "Reposo"
    assert R.fase_de(60, 40, 15, False) == "Aceleración"
    assert R.fase_de(60, 40, 5, False) == "Incipiente"
    assert R.fase_de(95, 40, 5, False) == "Reposo"         # nivel ≥ 90 sin subida: ni incipiente ni euforia
    assert R.fase_de(None, 40, 5, False) is None


def test_semaforo():
    assert R.semaforo(20, 25) == "Verde"
    assert R.semaforo(20, 45) == "Ámbar"
    assert R.semaforo(20, 70) == "Rojo"
    assert R.semaforo(-5, 25) == "Rojo"
    assert R.semaforo(None, 25) is None


def test_nivel_y_tendencia():
    idx = pd.date_range("2016-01-01", periods=200, freq="W-FRI")
    s = pd.Series(np.r_[np.full(180, 100.0), np.full(20, 300.0)], index=idx)
    nivel, tend = R.nivel_tendencia(s)
    assert np.isnan(nivel.iloc[150]) and nivel.iloc[183] == 100     # 4 semanas tras el salto: máximo de 3 años
    assert abs(tend.iloc[183] - 200) < 1e-9 and abs(tend.iloc[-1]) < 1e-9
    assert abs(nivel.iloc[170] - 50) < 1e-9        # serie plana: empate → percentil 50


def test_menciones_por_diez_mil_palabras():
    txt = "<p>" + ("word " * 9990) + "robots robotics humanoid " + "</p>"
    assert abs(R.menciones(txt, r"\brobot\w*|humanoid") - 3.0) < 0.01
    assert R.menciones("<p>robot</p>", r"robot") is None


def test_semanal_descarta_semanas_incompletas():
    d = {f"2026-11-{k:02d}": 1 for k in range(2, 26)}
    w = R.semanal(d)
    assert list(w.values) == [7.0, 7.0] and w.index[-1].strftime("%Y-%m-%d") == "2026-11-20"   # 2-6 y 21-25 nov, incompletas


def test_sin_picos_limita_semanas_anomalas():
    idx = pd.date_range("2020-01-03", periods=40, freq="W-FRI")
    s = pd.Series(100.0, index=idx)
    s.iloc[30] = 5000.0
    c = R.sin_picos(s)
    assert c.iloc[30] == 500.0 and c.iloc[29] == 100.0


def test_operaciones_incipiente_a_euforia():
    idx = pd.date_range("2020-01-03", periods=12, freq="W-FRI")
    f = ["Reposo", "Reposo", "Incipiente", "Incipiente", "Aceleración", "Euforia", "Euforia", "Reposo", "Incipiente", "Reposo", "Reposo", "Reposo"]
    B = pd.Series([100, 100, 100, 100, 110, 120, 130, 125, 125, 125, 125, 125], index=idx, dtype=float)
    A = pd.Series(100.0, index=idx)
    ops = R.operaciones(f, B, A)
    assert ops[0][:2] == (3, 6) and abs(ops[0][2] - 30.0) < 1e-9      # entra en la 3, sale la semana siguiente a la euforia
    assert len(ops) == 1                                               # la segunda queda abierta al final: fuera
    ex = R.examen_ops([(0, 0, v) for v in [5, 6, 4, 7, 5, 6, 5, 4, 6, 5]], 70)
    assert ex["aprueba"] is True and R.examen_ops([(0, 0, v) for v in [5, 6]], 70)["aprueba"] is False
