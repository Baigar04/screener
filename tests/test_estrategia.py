"""Fase 6: la regla de exposición del termómetro se aplica al mes siguiente y cobra costes."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import estrategia_termometro as T  # noqa: E402

U = {"tension": 20, "alerta": 30}


def test_regimen_y_desfase():
    hist = [["2016-01", 10], ["2016-02", 35], ["2016-03", 25], ["2016-04", 10]]
    px = {"2016-01": 100, "2016-02": 110, "2016-03": 99, "2016-04": 99, "2016-05": 108.9}
    f = T.estrategia(hist, px, U)
    assert [x[3] for x in f] == [1.0, 0.0, 0.5, 1.0]           # ene Normal → feb invertido; feb Alerta → mar fuera…
    assert abs(f[0][2] - 0.10) < 1e-9                            # febrero: +10 % invertido, sin cambio de exposición
    assert abs(f[1][2] - (-0.001)) < 1e-9                        # marzo: fuera (cae −10 % sin pérdida), paga el cambio
    assert abs(f[3][2] - (0.10 - 0.0005)) < 1e-9


def test_medidas():
    m = T.medidas([0.1, -0.5, 0.2])
    assert round(m["caida_max"], 3) == -0.5 and m["final"] > 0
