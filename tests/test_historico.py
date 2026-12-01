"""Fase 2: cruce de nombres, semanas al viernes y datos «a fecha» (primera presentación, sin mirar el futuro)."""
import os, sys
from datetime import date

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import historico as h  # noqa: E402


def test_norm_nombres():
    assert h.norm("TWITTER, INC.") == h.norm("Twitter Inc") == "twitter"
    assert h.norm("Johnson & Johnson") == "johnson and johnson"
    assert h.norm("Celgene Corp") == h.norm("CELGENE CORPORATION")


def test_viernes():
    assert h.viernes(date(2026, 11, 30)) == date(2026, 12, 4)     # lunes de Yahoo → viernes
    assert h.viernes(date(2026, 12, 4)) == date(2026, 12, 4)
    assert h.viernes(date(2026, 12, 6)) == date(2026, 12, 4)      # domingo → viernes anterior


def test_extraer_primera_presentacion_y_a_fecha():
    j = {"facts": {"us-gaap": {"Revenues": {"units": {"USD": [
        {"start": "2019-01-01", "end": "2019-12-31", "val": 100, "filed": "2020-02-20", "form": "10-K"},
        {"start": "2019-01-01", "end": "2019-12-31", "val": 90, "filed": "2021-02-20", "form": "10-K"},   # corrección posterior
        {"start": "2020-01-01", "end": "2020-12-31", "val": 120, "filed": "2021-02-20", "form": "10-K"},
    ]}}}}}
    H = h.extraer(j)
    assert H["ventas"] == [("2019-12-31", 12, 100, "2020-02-20", "10-K"), ("2020-12-31", 12, 120, "2021-02-20", "10-K")]
    assert h.a_fecha(H, "ventas", "2020-02-20", 12) is None                 # el mismo día aún no se puede usar
    assert h.a_fecha(H, "ventas", "2020-02-21", 12) == ("2019-12-31", 100)
    assert h.a_fecha(H, "ventas", "2021-03-01", 12) == ("2020-12-31", 120)


def test_cesta_y_sector():
    import panel
    assert panel.cesta(date(2016, 4, 1)) == 2015 and panel.cesta(date(2017, 3, 31)) == 2015 and panel.cesta(date(2017, 4, 7)) == 2016
    assert panel.division("3571") == "Industria manufacturera" and panel.division("6022").startswith("Finanzas") and panel.division("") == "Sin sector"
