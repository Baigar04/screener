"""Fase 20 · la descomposición de la diferencia con los analistas suma exactamente la diferencia total."""
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AYUDAS = ("globalThis.nf=(v,d=2)=>v==null?'—':Number(v).toLocaleString('es-ES',{minimumFractionDigits:d,maximumFractionDigits:d});"
          "globalThis.sgn=(v,d=1)=>(v>0?'+':v<0?'−':'')+nf(Math.abs(v),d);globalThis.esc=(s)=>String(s);")


def js(expr):
    out = subprocess.run(["node", str(ROOT / "tests/js_eval.mjs"), str(ROOT / "assets/ficha.js"), "LB,descomp,lecDescomp",
                          f"(() => {{ {AYUDAS} return {expr}; }})()"], capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def test_suma_exacta_y_partes():
    R = js("descomp({obj:500, nos12:210, k:10, base:190, pxSin:220, pxCons:250})")
    D = 500 - 210
    a, b = (220 - 190) * 1.1, (250 - 190) * 1.1
    vals = [p[1] for p in R["partes"]]
    assert abs(R["D"] - D) < 1e-9 and abs(vals[0] - a) < 1e-9 and abs(vals[1] - b) < 1e-9 and abs(sum(vals) - D) < 1e-9


def test_sin_pagos_en_acciones_y_sin_consenso():
    R = js("descomp({obj:120, nos12:100, k:8, base:90, pxSin:null, pxCons:95})")
    assert R["partes"][0][1] == 0 and abs(sum(p[1] for p in R["partes"]) - 20) < 1e-9
    assert js("descomp({obj:120, nos12:100, k:8, base:90, pxSin:null, pxCons:null})") is None
    assert js("descomp({obj:120, nos12:0, k:8, base:90, pxSin:null, pxCons:95})") is None


def test_frase():
    t = re.sub(r"<[^>]+>", "", js("lecDescomp(descomp({obj:500, nos12:210, k:10, base:190, pxSin:220, pxCons:250}), 'USD')"))
    assert t.startswith("La diferencia de +290,00 USD") and "pagos en acciones" in t and "consenso" in t and "el resto" in t
    assert "(+11 %)" in t and "(+23 %)" in t and "(+66 %)" in t    # 33/290, 66/290, 191/290
