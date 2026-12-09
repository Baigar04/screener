"""B2: una serie caída mantiene su último dato bueno, marcado, como mucho 14 días."""
import json, sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
import fetch_macro as M


def _run(prev, hoy):
    M.http_get = lambda url, tries=3: json.dumps({"series": prev})
    s = {"dfr": {"id": "dfr", "estado": "error", "motivo": "HTTP 503"}, "ok1": {"id": "ok1", "estado": "ok", "valor": 1.0}}
    return M.mantener_anteriores(s), s


def test_mantiene_y_marca():
    n, s = _run({"dfr": {"id": "dfr", "estado": "ok", "valor": 2.0, "fecha_dato": "2026-12-05"}}, None)
    assert n == 1 and s["dfr"]["estado"] == "ok" and s["dfr"]["no_actualizada"] and s["dfr"]["valor"] == 2.0
    assert s["dfr"]["motivo"] == "HTTP 503" and s["dfr"]["sin_actualizar_desde"] == M.TODAY.isoformat()


def test_caduca_a_los_14_dias():
    viejo = (M.TODAY - M.timedelta(days=15)).isoformat()
    n, s = _run({"dfr": {"id": "dfr", "estado": "ok", "valor": 2.0, "no_actualizada": True, "sin_actualizar_desde": viejo}}, None)
    assert n == 0 and s["dfr"]["estado"] == "error"


def test_no_toca_series_bien():
    n, s = _run({"ok1": {"id": "ok1", "estado": "ok", "valor": 9.0}}, None)
    assert n == 0 and s["ok1"]["valor"] == 1.0
