"""Fase 26: mapa de Natenberg (ap. D, fig. D-1, p. 454) con riesgo definido y examen del eje de volatilidad."""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import examen_opciones as X  # noqa: E402


def velas_con(reacciones):
    """Velas sintéticas: cada resultado (tras el cierre) mueve el precio la reacción dada."""
    t, c, ern, p = [], [], [], 100.0
    for i, r in enumerate(reacciones):
        d0, d1 = f"2025-{i + 1:02d}-10", f"2025-{i + 1:02d}-11"
        t += [d0, d1]
        c += [p, p * (1 + r / 100)]
        p = c[-1]
        ern.append([d0, 1.0, 1.1, 10.0, "c"])
    return {"t": t, "c": c, "ev": {"ern": ern}}


def test_habitual_y_resultado():
    p = velas_con([5, -6, 7, -8, 4])
    h, n = X.habitual(p, "2026-01-01")
    assert n == 5 and round(h, 1) == 6.0
    assert X.habitual(velas_con([5, -6, 7]), "2026-01-01")[0] is None      # menos de 4 reacciones: sin previsión
    assert round(X.resultado(12, 6, 1.5), 2) == 4.8                         # vender: 12 − 6 − 1,2 de coste
    assert round(X.resultado(5, 9, 0.7), 2) == 3.5                          # comprar: 9 − 5 − 0,5
    assert X.resultado(8, 3, 1.0) is None                                   # moderada: no se opera


def test_examen_no_aprueba_con_pocos_eventos():
    reg = [{"sym": "A", "fecha_res": "2026-01-01", "mov_impl": 12.0, "real": 4.0}, {"sym": "A", "fecha_res": "2026-01-01", "mov_impl": 3.0, "real": 9.0},
           {"sym": "A", "fecha_res": "2026-01-01", "mov_impl": 6.0, "real": 6.0}, {"sym": "B", "fecha_res": "2026-01-01", "mov_impl": 6.0, "real": None}]
    out = X.examen(reg, lambda s: velas_con([5, -6, 7, -8, 4]))
    assert out["eventos"] == 3 and out["operados"] == 2 and out["aprueba"] is False
    assert [f["accion"] for f in out["filas"]] == ["vender", "comprar", "no operar"]


# ---- front ----
NOMBRES = "LB,MK_CADUCA,daysTo,HZCLS,usdHz,hechosHz,NAT,mapaNatenberg,contradiccionesNat"
AYUDAS = ("globalThis.nf=(v,d=2)=>v==null?'—':Number(v).toLocaleString('es-ES',{minimumFractionDigits:d,maximumFractionDigits:d});"
          "globalThis.sgn=(v,d=1)=>(v>0?'+':v<0?'−':'')+nf(Math.abs(v),d);globalThis.esc=(s)=>String(s);globalThis.fmtDate=(s)=>s;"
          "globalThis.today=()=>new Date().toISOString().slice(0,10);")


def mapa(diaria, semanal, mov, hab, nreac=8, fiable=True):
    from datetime import date, timedelta
    I = {"r": {"sym": "X", "precio": 100.0}, "E": None, "mur": {"diaria": diaria, "semanal": semanal}, "B": None, "m": None,
         "ev": {"fecha": (date.today() + timedelta(days=10)).isoformat(), "nReac": nreac, "habitual": hab,
                "opc": {"fiable": fiable, "mov": mov, "strike": 100, "precio": 100.0, "rango": [100 - mov, 100 + mov]}},
         "ins": None, "sm": None, "VD": None, "cur": "USD"}
    expr = f"(() => {{ const F = hechosHz({json.dumps(I)}); const M = mapaNatenberg(F, {json.dumps(I['ev']['opc'])}); return {{ M, bad: contradiccionesNat(F, M) }}; }})()"
    out = subprocess.run(["node", str(ROOT / "tests/js_eval.mjs"), str(ROOT / "assets/ficha.js"), NOMBRES, f"(() => {{ {AYUDAS} return {expr}; }})()"],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def test_las_nueve_celdas():
    casos = [(("bajista", "bajista", 6, 10), ("bajista", "baja", "Vertical bajista a débito")),
             (("bajista", "mixta", 10, 10), ("bajista", "moderada", "No operar")),
             (("bajista", "bajista", 13, 10), ("bajista", "alta", "Vertical bajista a crédito")),
             (("mixta", "alcista", 6, 10), ("neutral", "baja", "Comprar straddle")),
             (("mixta", "mixta", 10, 10), ("neutral", "moderada", "No operar")),
             (("mixta", "mixta", 13, 10), ("neutral", "alta", "Comprar mariposa")),
             (("alcista", "alcista", 6, 10), ("alcista", "baja", "Vertical alcista a débito")),
             (("alcista", "mixta", 10, 10), ("alcista", "moderada", "Solo la acción")),
             (("alcista", "alcista", 13, 10), ("alcista", "alta", "Vertical alcista a crédito"))]
    for args, (d, v, est) in casos:
        x = mapa(*args)
        assert x["M"]["dir"] == d and x["M"]["vol"] == v and x["M"]["est"].startswith(est), (args, x["M"])
        assert x["bad"] == []


def test_sin_prevision_ni_cadena():
    assert mapa("alcista", "alcista", 6, 10, nreac=2)["M"]["vol"] is None
    assert mapa("alcista", "alcista", 6, 10, fiable=False)["M"]["est"] is None


def test_solo_riesgo_definido():
    src = (ROOT / "assets/ficha.js").read_text()
    bloque = src[src.index("const NAT ="):src.index("function mapaNatenberg")]
    assert not re.search(r"descubiert|naked|ratio", bloque, re.I)
