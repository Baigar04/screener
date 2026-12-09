"""Fase 13a: cruce por nombre, extracción de hechos ESEF y controles de cordura."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scripts"))
import fetch_esef as E  # noqa: E402


def test_cruce_exacto_unico_y_por_pais():
    ents = {"L1": ("INDUSTRIA DE DISEÑO TEXTIL SOCIEDAD ANONIMA", "ES"), "L2": ("BANCO SANTANDER, S.A.", "ES"), "L3": ("Banco Santander Totta SA", "PT")}
    filas = [{"sym": "ITX.MC", "nombre": "Industria de Diseño Textil, S.A."}, {"sym": "SAN.MC", "nombre": "Banco Santander, S.A."},
             {"sym": "XYZ.MC", "nombre": "Otra Empresa SA"}]
    c = E.cruzar(ents, filas)
    assert c == {"ITX.MC": "L1", "SAN.MC": "L2"}


def test_cruce_ambiguo_no_se_cruza():
    ents = {"A": ("Grupo Ejemplo Energia SA", "ES"), "B": ("Grupo Ejemplo Energia SA", "ES")}
    assert E.cruzar(ents, [{"sym": "GEE.MC", "nombre": "Grupo Ejemplo Energia, S.A."}]) == {}


def _hecho(concepto, periodo, valor, unidad="iso4217:EUR", **dims):
    return {"value": str(valor), "dimensions": {"concept": concepto, "entity": "lei:X", "period": periodo, "unit": unidad, **dims}}


def test_extraer_ejercicio_y_acciones():
    año = "2025-01-01T00:00:00/2026-01-01T00:00:00"
    xj = {"facts": {
        "1": _hecho("ifrs-full:Revenue", año, 1000),
        "2": _hecho("ifrs-full:Revenue", "2024-01-01T00:00:00/2025-01-01T00:00:00", 900),   # año anterior: no
        "3": _hecho("ifrs-full:ProfitLossAttributableToOwnersOfParent", año, 100),
        "4": _hecho("ifrs-full:EquityAttributableToOwnersOfParent", "2026-01-01T00:00:00", 500),
        "5": _hecho("ifrs-full:Assets", "2026-01-01T00:00:00", 2000),
        "6": _hecho("ifrs-full:BasicEarningsLossPerShare", año, 2, "iso4217:EUR/xbrli:shares"),
        "7": _hecho("ifrs-full:DilutedEarningsLossPerShare", año, 1.98, "iso4217:EUR/xbrli:shares"),
        "8": _hecho("ifrs-full:Revenue", año, 7, segmento="ifrs-full:X"),   # con dimensión: no
    }}
    d, mon, mot = E.extraer(xj, "2025-12-31")
    assert mot is None and mon == "EUR"
    assert d["v"] == 1000 and d["bn"] == 100 and d["pat"] == 500 and d["act"] == 2000 and d["acc"] == 50 and d["bpa_dil"] == 1.98


def test_cordura_patrimonio_igual_beneficio():
    año = "2025-01-01T00:00:00/2026-01-01T00:00:00"
    xj = {"facts": {"1": _hecho("ifrs-full:ProfitLossAttributableToOwnersOfParent", año, 60),
                    "2": _hecho("ifrs-full:EquityAttributableToOwnersOfParent", "2026-01-01T00:00:00", 60)}}
    d, _, mot = E.extraer(xj, "2025-12-31")
    assert d is None and "patrimonio" in mot


def test_ejercicio_partido():
    # ejercicio de abril a marzo (como en la sonda)
    xj = {"facts": {"1": _hecho("ifrs-full:Revenue", "2025-04-01T00:00:00/2026-04-01T00:00:00", 868)}}
    d, _, mot = E.extraer(xj, "2026-03-31")
    assert mot is None and d["v"] == 868


def test_lei_manual_solo_si_hay_informes():
    ents = {"5493006QMFDDMYWIAM13": ("Banco Santander, S.A.", "ES"), "OTRO": ("Banco Santander, S.A.", "ES")}
    filas = [{"sym": "SAN.MC", "nombre": "Banco Santander, S.A."}]
    assert E.cruzar(ents, filas) == {"SAN.MC": "5493006QMFDDMYWIAM13"}
    assert E.cruzar({"OTRO": ("Banco Santander, S.A.", "ES"), "OTRO2": ("Banco Santander, S.A.", "ES")}, filas) == {}
    assert E.sin_cruce({"OTRO": ("Banco Santander, S.A.", "ES"), "OTRO2": ("Banco Santander, S.A.", "ES")}, filas, {})["varios emisores"] == ["SAN.MC"]
