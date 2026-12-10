"""Fase 16: las crisis estimadas cuadran con beta × caída de su bolsa y ningún escenario se llama «Capex»."""
import math, sys, pathlib
import pytest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
import validate as V


def _d(v2008, nombre="Semiconductores −30 %"):
    E = [{"id": f"e{i}", "nombre": f"E{i}", "base": "x"} for i in range(10)] + [{"id": "capex", "nombre": nombre, "etiqueta": nombre, "base": "x"}]
    I = {f"i{k}": {"v": [-56.0] + [0.0] * 10} for k in range(8)}
    return {"escenarios": E, "indices": I, "valores": {"AVGO": {"m": "i0", "b": 1.08, "v": [v2008] + [0.0] * 10, "q": [0.5] + [1] * 10}}}


def test_estimada_coherente(monkeypatch):
    monkeypatch.setattr(V, "check_generado", lambda *a, **k: None)
    est = round((math.exp(1.08 * math.log(0.44)) - 1) * 100, 1)
    assert "11 escenarios" in V.v_stress(_d(est), None)


def test_estimada_incoherente(monkeypatch):
    monkeypatch.setattr(V, "check_generado", lambda *a, **k: None)
    with pytest.raises(V.Invalid):
        V.v_stress(_d(-30.0), None)


def test_nombre_capex(monkeypatch):
    monkeypatch.setattr(V, "check_generado", lambda *a, **k: None)
    est = round((math.exp(1.08 * math.log(0.44)) - 1) * 100, 1)
    with pytest.raises(V.Invalid):
        V.v_stress(_d(est, "Capex IA −30 %"), None)
