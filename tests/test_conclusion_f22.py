"""Fase 22: conclusión por horizonte. Cada rama dice lo que dicen sus datos y la comprobación independiente no encuentra
contradicciones (reglas en claude/conclusion-f22-reglas.md)."""
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NOMBRES = "LB,MK_CADUCA,daysTo,HZCLS,usdHz,hechosHz,conclusionHz,contradiccionesHz"
AYUDAS = ("globalThis.nf=(v,d=2)=>v==null?'—':Number(v).toLocaleString('es-ES',{minimumFractionDigits:d,maximumFractionDigits:d});"
          "globalThis.sgn=(v,d=1)=>(v>0?'+':v<0?'−':'')+nf(Math.abs(v),d);globalThis.esc=(s)=>String(s);globalThis.fmtDate=(s)=>s;"
          "globalThis.today=()=>new Date().toISOString().slice(0,10);")


def js(expr):
    out = subprocess.run(["node", str(ROOT / "tests/js_eval.mjs"), str(ROOT / "assets/ficha.js"), NOMBRES, f"(() => {{ {AYUDAS} return {expr}; }})()"],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)


txt = lambda h: re.sub(r"<[^>]+>", "", h)  # noqa: E731


def caso(**k):
    """Entradas de hechosHz (las mismas que la ficha) con valores por defecto parecidos a AVGO."""
    base = {
        "r": {"sym": "AVGO", "precio": 350.0},
        "E": {"S": [{}, {"px": 161.21}, {}], "k": 12.35, "gi": {"g": 30.5}, "cg": 18.0},
        "mur": {"semanal": "bajista", "diaria": "mixta", "soporte": {"p": 335.81}, "resistencia": {"p": 356.43, "rompe": 367.12}},
        "B": {"ver": "Aguanta"},
        "m": None, "ev": {"fecha": None}, "ins": None, "sm": {"p": 58, "n": 7, "cong": 0},
        "VD": {"label": "Vigilar", "score": 0, "why": []}, "cur": "USD",
    }
    base.update(k)
    return json.dumps(base)


def run(c):
    return js(f"(() => {{ const F = hechosHz({c}); const C = conclusionHz(F); return {{ C, bad: contradiccionesHz(F, C), F }}; }})()")


def test_doce_meses_en_contra_y_largo_en_contra_avgo():
    x = run(caso())
    hz = {h["id"]: h for h in x["C"]["hz"]}
    # nosotros 161,21 × 1,1235 = 181,12 → −48 % (−1); sin analistas; semanal bajista (−1) → −2: en contra
    assert hz["12m"]["l"] == "en contra" and "−48 %" in txt(hz["12m"]["f"]) and hz["12m"]["total"] == -2
    # pide 30,5 % frente a 18 % → 12,5 puntos más: en contra
    assert hz["largo"]["l"] == "en contra" and "+30,5 %" in txt(hz["largo"]["f"])
    assert hz["res"]["l"] == "sin evento" and "335,81" in txt(hz["res"]["f"]) and "367,12 USD" in txt(hz["res"]["f"])
    assert x["bad"] == []


def test_doce_meses_a_favor_con_analistas_vivos():
    from datetime import date
    m = {"f": date.today().isoformat(), "precio_ref": 100, "obj": {"media": 125, "usable": True}}
    x = run(caso(r={"sym": "X", "precio": 100}, E={"S": [{}, {"px": 110}, {}], "k": 10, "gi": {"g": 3}, "cg": 8}, m=m,
                 mur={"semanal": "alcista"}))
    hz = {h["id"]: h for h in x["C"]["hz"]}
    assert hz["12m"]["l"] == "a favor" and hz["12m"]["total"] == 3 and "+25 %" in txt(hz["12m"]["f"])
    assert hz["largo"]["l"] == "a favor"            # pide 3 % frente a 8 % de historia y el balance aguanta
    assert x["bad"] == []


def test_evento_riesgo_alto_bajo_normal():
    from datetime import date, timedelta
    f = (date.today() + timedelta(days=5)).isoformat()
    for mov, hab, want in ((12, 8, "alto"), (6, 8, "bajo"), (8, 8, "normal")):
        x = run(caso(ev={"fecha": f, "nReac": 8, "habitual": hab, "opc": {"fiable": True, "mov": mov}}))
        hz = {h["id"]: h for h in x["C"]["hz"]}
        assert hz["res"]["l"] == want and hz["res"]["t"] == "Hasta resultados" and f"± {mov},0 %" in txt(hz["res"]["f"])
        assert x["bad"] == []
    x = run(caso(ev={"fecha": f, "nReac": 2, "habitual": 9, "opc": None}))
    assert {h["id"]: h for h in x["C"]["hz"]}["res"]["l"] == "sin dato de opciones" and x["bad"] == []


def test_directivos_smart_y_etiqueta():
    ins = {"n_compras": 2, "n_ventas": 4, "compras": 1.5e6, "ventas": 8e6, "ventas_plan": 6e6, "compradores": 2, "racimo": False}
    x = run(caso(ins=ins, VD={"label": "Vigilar", "score": 0.5, "why": ["+1 técnico alcista", "−0.5 PER muy por encima de su sector"]}))
    s = txt(" ".join(x["C"]["sen"]))
    assert "2 compras por 1,5 M $ (2 directivos)" in s and "4 ventas por 8,0 M $, el 75 % programadas (plan 10b5-1)" in s
    assert "percentil 58" in s and "No es el porcentaje de fondos" in s
    assert "«Vigilar»: suma +0,5" in s and "Favorable desde +1,5" in s
    assert x["bad"] == []
    x = run(caso(r={"sym": "SAN.MC", "precio": 10}, ins=None, sm={"p": None, "n": 0, "cong": 0}))
    s = txt(" ".join(x["C"]["sen"]))
    assert "solo existen en EE. UU." in s and "cuenta 50" in s


def test_la_comprobacion_detecta_una_frase_que_contradice_su_dato():
    bad = js(f"""(() => {{ const F = hechosHz({caso()}); const C = conclusionHz(F);
        C.hz[1].l = 'a favor'; C.hz[2].f = C.hz[2].f.replace('+30,5 %', '+3,0 %'); F.vd.score = 2;
        return contradiccionesHz(F, C); }})()""")
    assert any("12 meses" in b for b in bad) and any("largo plazo: falta" in b for b in bad) and any("etiqueta" in b for b in bad)
