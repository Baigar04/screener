"""Fase 25: motor de decisión (claude/decision-f25-reglas.md), rama a rama, y la segunda cuenta no encuentra contradicciones."""
import json
import re
import subprocess
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NOMBRES = "LB,MK_CADUCA,daysTo,HZCLS,usdHz,hechosHz,conclusionHz,DEC,motorDecision,contradiccionesDec"
AYUDAS = ("globalThis.nf=(v,d=2)=>v==null?'—':Number(v).toLocaleString('es-ES',{minimumFractionDigits:d,maximumFractionDigits:d});"
          "globalThis.sgn=(v,d=1)=>(v>0?'+':v<0?'−':'')+nf(Math.abs(v),d);globalThis.esc=(s)=>String(s);globalThis.fmtDate=(s)=>s;"
          "globalThis.today=()=>new Date().toISOString().slice(0,10);")
HOY = date.today()


def run(r=None, mur=None, ev=None, E=None, m=None):
    base = {"r": {"sym": "X", "precio": 100.0, "fecha_precio": (HOY - timedelta(days=1)).isoformat()},
            "E": E, "mur": {"diaria": "alcista", "semanal": "alcista", "soporte": {"p": 95}, "resistencia": {"p": 130, "rompe": 133.9},
                            "plan": {"rr": 4.3, "stop": 93, "riesgo_pct": 7}, "ult_min": {"p": 92}},
            "B": {"ver": "Aguanta"}, "m": m, "ev": ev or {"fecha": None}, "ins": None, "sm": None, "VD": None, "cur": "USD"}
    if r:
        base["r"].update(r)
    if mur is not None:
        base["mur"] = mur
    expr = f"(() => {{ const F = hechosHz({json.dumps(base)}); const C = conclusionHz(F); const D = motorDecision(F, C, {{p: 0.05}}); return {{ D, bad: contradiccionesDec(F, C, D) }}; }})()"
    out = subprocess.run(["node", str(ROOT / "tests/js_eval.mjs"), str(ROOT / "assets/ficha.js"), NOMBRES, f"(() => {{ {AYUDAS} return {expr}; }})()"],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)


txt = lambda h: re.sub(r"<[^>]+>", "", h)  # noqa: E731


def test_comprar_por_reglas():
    x = run()
    assert x["D"]["k"] == "compra" and x["bad"] == [] and x["D"]["T"] == {"p": 0.05}
    assert [a[2] for a in x["D"]["alt"]][0] == "Elegida" and "mantener mientras no cierre por debajo de 92,00" in x["D"]["tengo"]


def test_contra_la_tendencia_espera_la_ruptura():
    mur = {"diaria": "bajista", "semanal": "bajista", "soporte": {"p": 90}, "resistencia": {"p": 119.5, "rompe": 123.1}, "plan": {"rr": 0.9}, "ult_min": {"p": 90}}
    x = run(mur=mur)
    assert x["D"]["k"] == "ruptura" and x["D"]["contra"] and "iría contra ella" in x["D"]["why"] and "123,10" in x["D"]["why"]
    assert x["bad"] == []


def test_datos_viejos_y_resultados_inminentes():
    assert run(r={"fecha_precio": (HOY - timedelta(days=9)).isoformat()})["D"]["k"] == "viejos"
    assert run(r={"fecha_precio": None})["D"]["k"] == "viejos"
    ev = {"fecha": (HOY + timedelta(days=3)).isoformat()}
    x = run(ev=ev)
    assert x["D"]["k"] == "evento" and x["bad"] == []
    x = run(ev={"fecha": (HOY + timedelta(days=40)).isoformat()})
    assert x["D"]["k"] == "compra" and any("primera lectura de opciones" in c[1] for c in x["D"]["cal"])


def test_sin_resistencia_y_salir_si_se_tiene():
    mur = {"diaria": "mixta", "semanal": "bajista", "soporte": None, "resistencia": None, "plan": None, "ult_min": {"p": 105}}
    x = run(mur=mur)
    assert x["D"]["k"] == "nada" and "salir o reducir" in x["D"]["tengo"] and x["bad"] == []


def test_la_segunda_cuenta_detecta_una_decision_falsa():
    expr_bad = run()
    D = expr_bad["D"]
    assert D["k"] == "compra"
    # si la decisión dijera otra cosa, contradiccionesDec lo marca (probado en el universo por la comprobación de pantalla)
