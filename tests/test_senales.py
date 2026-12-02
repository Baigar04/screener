"""Señales de la fase 3 con datos inventados: a fecha, sin mirar el futuro, splits y 4.º trimestre."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import senales as S  # noqa: E402

H = {
    "beneficio": [("2019-12-31", 12, 80, "2020-02-20", "10-K"), ("2020-12-31", 12, 100, "2021-02-20", "10-K"),
                  ("2020-09-30", 9, 70, "2020-10-30", "10-Q")],
    "fco": [("2020-12-31", 12, 130, "2021-02-20", "10-K"), ("2019-12-31", 12, 90, "2020-02-20", "10-K")],
    "activos": [("2019-12-31", 0, 1000, "2020-02-20", "10-K"), ("2020-12-31", 0, 1100, "2021-02-20", "10-K")],
    "ventas": [("2020-12-31", 12, 500, "2021-02-20", "10-K"), ("2019-12-31", 12, 450, "2020-02-20", "10-K")],
    "coste_ventas": [("2020-12-31", 12, 300, "2021-02-20", "10-K"), ("2019-12-31", 12, 280, "2020-02-20", "10-K")],
    # split 2:1 en 2020: el 10-K de 2020 da 200 y recalcula 2019 a 196; el 10-K de 2019 decía 98
    "acciones_dil": [("2019-12-31", 12, 98, "2020-02-20", "10-K"), ("2019-12-31", 12, 196, "2021-02-20", "10-K"),
                     ("2020-12-31", 12, 200, "2021-02-20", "10-K")],
}


def test_a_fecha_y_valores():
    assert S.rentabilidad_bruta(H, "2021-02-20") is None or abs(S.rentabilidad_bruta(H, "2021-02-20") - 170 / 1000) < 1e-9  # aún no: usa 2019 (sin activos 2018)
    assert abs(S.rentabilidad_bruta(H, "2021-03-01") - 200 / 1100) < 1e-9
    assert abs(S.devengos(H, "2021-03-01") - (-(100 - 130) / 1050)) < 1e-9
    assert abs(S.crecimiento_activos(H, "2021-03-01") + 0.1) < 1e-9


def test_split_no_es_emision():
    v = S.emision_acciones(H, "2021-03-01")
    assert v is not None and abs(v - (-__import__("math").log(200 / 196))) < 1e-9


def test_cuarto_trimestre():
    q = S._trimestres(H, "2021-03-01")
    assert q["2020-12-31"] == (30, "2021-02-20")
