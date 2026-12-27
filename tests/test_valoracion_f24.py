"""Fase 24: valoración 2.0 (claude/valoracion2-f24-reglas.md). TER con sus datos publicados del 16-dic."""
import copy
import json
import os
import shutil
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import escenarios as E  # noqa: E402

FX = json.load(open(os.path.join(ROOT, "tests", "fixtures", "escenarios.json")))
TER = json.load(open(os.path.join(ROOT, "tests", "fixtures", "ter_f24.json")))
NODE = shutil.which("node")


def caso(m=True, q=True, hoy="2026-12-16", mon=None):
    d = copy.deepcopy(TER["d"])
    if m:
        d["m"] = copy.deepcopy(TER["m"])
        if mon:
            d["m"]["mon_bpa"] = mon
    if not q:
        d["sec"]["q"] = []
    return TER["r"], d, hoy


def py(r, d, hoy):
    return E.escenarios(r, d, FX["tipos10"], FX["fx"], FX["us10y"], FX["ez10y"], hoy=hoy)


def test_ter_con_consenso_a_mano():
    e = py(*caso())
    assert e["base"]["src"] == "año en curso (consenso)" and round(e["base"]["v"] / 1e6) == 5232
    # margen actual: flujo operativo de 12 meses 1.329,5 M$ / 5.000,8 M$ − inversión 7,02 % − pagos en acciones 2,01 % = 17,56 %
    assert round(e["mAct"], 2) == 17.56 and round(e["mUlt"], 1) == 12.1 and round(e["mMed"], 1) == 13.7
    # estable: 17,56 / 12,11 / 14,68 % (2024) están todos a menos de un 25 % de su media (14,78 %)
    assert e["estable"] is True and round(e["mBase"], 2) == 17.56
    assert e["ciclico"] is True
    assert round(e["camino"][0], 1) == 25.0 and round(e["camino"][4], 1) == round(e["gBase"], 1)
    P = e["puente"]
    assert abs(P["anterior"] + P["base"] + P["margen"] + P["consenso"] - P["hoy"]) < 1e-6
    assert 90 < e["S"][1]["px"] < 100 and round(e["gi"]["g"]) == 31


def test_ramas_del_ano_base():
    e = py(*caso(hoy="2027-01-10"))                 # consenso caducado → últimos 12 meses
    assert e["base"]["src"].startswith("últimos 12 meses") and round(e["base"]["v"] / 1e6, 1) == 5000.8
    e = py(*caso(m=False, q=False))                # sin consenso ni trimestres → último ejercicio
    assert e["base"]["src"] == "último ejercicio (2025)" and e["mAct"] == e["mUlt"]
    e = py(*caso(mon="EUR"))                       # otra divisa: no se usa el consenso
    assert e["cons"] is None


@pytest.mark.skipif(not NODE, reason="sin Node")
def test_python_y_web_coinciden_ter(tmp_path):
    casos = [caso(), caso(hoy="2027-01-10"), caso(m=False, q=False), caso(mon="EUR")]
    fx = dict(FX)
    fx["cases"] = [{"r": r, "d": d, "hoy": h} for r, d, h in casos]
    f = tmp_path / "c.json"
    f.write_text(json.dumps(fx))
    h = tmp_path / "h.js"
    h.write_text(r"""
const fs = require('fs'); const F = JSON.parse(fs.readFileSync(process.argv[2]));
global.window = { SCRStress: { data: () => ({ tipos10: F.tipos10, divisas: { fx: F.fx } }) } };
const nf = (x, d = 1) => (x == null ? '—' : x.toFixed(d)), sgn = (x, d = 1) => (x >= 0 ? '+' : '') + nf(x, d);
window.SCR = { S: { data: { series: { us10y: { valor: F.us10y }, ez10y: { valor: F.ez10y } } } }, esc: (s) => s, nf, sgn, fmtDate: (s) => s, store: { get: (k, d) => d, set() {} } };
eval(fs.readFileSync(process.argv[3], 'utf8'));
console.log(JSON.stringify(F.cases.map((c) => { const e = window.SCRTesis.escenarios(c.r, c.d, { hoy: c.hoy }); delete e.consenso; return e; })));
""")
    js = json.loads(subprocess.run([NODE, str(h), str(f), os.path.join(ROOT, "assets", "tesis.js")], capture_output=True, text=True, check=True).stdout)
    for (r, d, hoy), j in zip(casos, js):
        p = py(r, d, hoy)
        for a, b in zip(p["S"], j["S"]):
            assert abs(a["px"] - b["px"]) <= 1e-6 * max(1, abs(b["px"])), (hoy, a, b)
        assert abs(p["gi"]["g"] - j["gi"]["g"]) < 1e-6
        for k in ("anterior", "base", "margen", "consenso"):
            assert abs(p["puente"][k] - j["puente"][k]) <= 1e-6 * max(1, abs(j["puente"][k]))
        assert p["base"]["src"] == j["base"]["src"] and p["estable"] == j["estable"] and p["ciclico"] == j["ciclico"]
