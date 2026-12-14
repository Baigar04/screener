"""R3/R4: el motor de escenarios en Python (top10.py) y el de la web (assets/tesis.js) dan las mismas cifras."""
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
NODE = shutil.which("node")

HARNESS = r"""
const fs = require('fs'); const F = JSON.parse(fs.readFileSync(process.argv[2]));
global.window = { SCRStress: { data: () => ({ tipos10: F.tipos10, divisas: { fx: F.fx } }) } };
const nf = (x, d = 1) => (x == null ? '—' : x.toFixed(d)), sgn = (x, d = 1) => (x >= 0 ? '+' : '') + nf(x, d);
window.SCR = { S: { data: { series: { us10y: { valor: F.us10y }, ez10y: { valor: F.ez10y } } } }, esc: (s) => s, nf, sgn, fmtDate: (s) => s, store: { get: (k, d) => d, set() {} } };
eval(fs.readFileSync(process.argv[3], 'utf8'));
console.log(JSON.stringify(F.cases.map((c) => window.SCRTesis.escenarios(c.r, c.d))));
"""


def py_all():
    return [E.escenarios(c["r"], c["d"], FX["tipos10"], FX["fx"], FX["us10y"], FX["ez10y"]) for c in FX["cases"]]


def test_casos_basicos():
    out = {c["r"]["sym"]: o for c, o in zip(FX["cases"], py_all())}
    assert out["SAN.MC"]["na"] == "financiera"
    assert out["RHM.DE"]["S"][1]["px"] > 0 and "g" in out["RHM.DE"]["gi"]
    assert all(("na" in o) or len(o["S"]) == 3 for o in out.values())


@pytest.mark.skipif(not NODE, reason="sin Node")
def test_python_y_web_coinciden(tmp_path):
    h = tmp_path / "h.js"
    h.write_text(HARNESS)
    js = json.loads(subprocess.run([NODE, str(h), os.path.join(ROOT, "tests", "fixtures", "escenarios.json"), os.path.join(ROOT, "assets", "tesis.js")],
                                   capture_output=True, text=True, check=True).stdout)
    for c, p, j in zip(FX["cases"], py_all(), js):
        s = c["r"]["sym"]
        assert ("na" in p) == ("na" in j), s
        if "na" in p:
            continue
        for a, b in zip(p["S"], j["S"]):
            assert abs(a["px"] - b["px"]) <= 1e-6 * max(1, abs(b["px"])), (s, a, b)
        assert ("g" in p["gi"]) == ("g" in j["gi"]), s
        if "g" in p["gi"]:
            assert abs(p["gi"]["g"] - j["gi"]["g"]) < 1e-6, s


def test_fase20_wacc_y_pagos_en_acciones_a_mano():
    """Fase 20: WACC con su composición y flujo con los pagos en acciones restados (AAPL, cuentas de la SEC)."""
    c = next(x for x in FX["cases"] if x["r"]["sym"] == "AAPL")
    o = E.escenarios(c["r"], c["d"], FX["tipos10"], FX["fx"], FX["us10y"], FX["ez10y"])
    W, r = o["wacc"], c["r"]
    rf = E.tipo10("USD", FX["tipos10"], FX["us10y"], FX["ez10y"])
    ke = rf + 1.09 * 5
    kd = rf + 2                                     # AAPL: sin intereses en el fixture
    Ecap = r["precio"] * r["acciones"]
    wE = Ecap / (Ecap + r["deuda"])
    esperado = max(6, min(14, wE * ke + (1 - wE) * kd * 0.79))
    assert abs(W["wacc"] - esperado) < 1e-9 and W["t"] == 21 and abs(o["k"] - esperado) < 1e-9
    rows, _ = E.hist_caja(c["d"])
    x = sorted(c["d"]["sec"]["fy"], key=lambda z: z[0])[-1]
    assert abs(rows[-1]["f"] - (x[7] - x[8] - x[15])) < 1 and o["sbc"] and o["sbc"]["px_sin"] > o["S"][1]["px"]


def test_fase20_aviso_de_adquisicion():
    d = {"anual": {"2021": {"ventas": 100, "fcf": 10}, "2022": {"ventas": 105, "fcf": 11}, "2023": {"ventas": 160, "fcf": 15}, "2024": {"ventas": 170, "fcf": 17}}}
    r = {"sym": "X", "industria": "Software", "moneda": "USD", "acciones": 10, "precio": 20, "deuda": 0, "caja": 0, "beta": 1}
    o = E.escenarios(r, d, {}, {}, 4.0, None)
    assert o["adq"] == ["2023"] and o["sbc"] is None
