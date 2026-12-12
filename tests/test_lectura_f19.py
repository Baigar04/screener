"""Fase 19 · lectura rápida: cada rama de las plantillas dice lo que dice su dato (reglas en claude/lectura-f19-reglas.md)."""
import json, re, subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NOMBRES = "LB,MOMENTO,lecTecnico,lecLista,lecValor,lecRiesgo,lecEvento,lecMercado,lecResumen,lecResValor,lecResMercado,lecResEvento"
AYUDAS = ("globalThis.nf=(v,d=2)=>v==null?'—':Number(v).toLocaleString('es-ES',{minimumFractionDigits:d,maximumFractionDigits:d});"
          "globalThis.sgn=(v,d=1)=>(v>0?'+':v<0?'−':'')+nf(Math.abs(v),d);globalThis.esc=(s)=>String(s);globalThis.fmtDate=(s)=>s;")


def js(expr):
    out = subprocess.run(["node", str(ROOT / "tests/js_eval.mjs"), str(ROOT / "assets/ficha.js"), NOMBRES, f"(() => {{ {AYUDAS} return {expr}; }})()"],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)


txt = lambda h: re.sub(r"<[^>]+>", "", h)


def test_tecnico():
    t = js("lecTecnico({veredicto:'Alcista', sobre_mm200:true, rsi:75, r1a:12})")
    assert '<b class="pos">alcista</b>' in t and "sobrecompra" in txt(t) and "precio sobre" in txt(t) and "+12 %" in txt(t)
    t = txt(js("lecTecnico({veredicto:'Bajista', sobre_mm200:false, rsi:25})"))
    assert "Técnico bajista" in t and "precio bajo" in t and "sobreventa" in t
    assert "sin extremos" in txt(js("lecTecnico({veredicto:'Neutral', rsi:50})")) and "Sin lectura" in js("lecTecnico({})")


def test_lista():
    t = txt(js("lecLista([['Balance','bien'],['Dilución','mal'],['Técnico','ojo'],['Calidad','sd']])"))
    assert t.startswith("1 de 4 criterios están bien") and "Falla dilución" in t and "Además, hay que vigilar técnico" in t and "1 sin dato" in t
    assert "Ninguno en contra" in txt(js("lecLista([['A','bien'],['B','neutro']])"))


def test_valor():
    E = "{S:[{px:80},{px:120,up:20},{px:150}], gi:{g:12}, cg:5}"
    t = txt(js(f"lecValor({E}, 100, 'USD')"))
    assert "vale 120,00 USD hoy" in t and "20 % por encima del precio" in t and "Por tanto" in t and "+12,0 %" in t and "más de lo que ha hecho" in t
    t = txt(js("lecValor({S:[{px:20},{px:40,up:-60},{px:60}], gi:{above:true}, cg:3}, 100, 'USD')"))
    assert "60 % por debajo del precio" in t and "descuenta mucho más" in t
    assert "negativo" in txt(js("lecValor({S:[{px:-1},{px:-5,up:null},{px:2}], gi:{}}, 100, 'USD')"))
    assert "Sin valoración" in txt(js("lecValor({na:'financiera'}, 100, 'USD')"))


def test_mercado_sentido_y_conector():
    m = "{obj:{media:150, usable:true, n:20, avisos:[]}, precio_ref:100, rev:{'+1y':{r90:3}}}"
    t = txt(js(f"lecMercado({m}, 110, 'USD')"))
    assert t.startswith("Los analistas ven más recorrido que nosotros") and "Además" in t and "sube" in t and "un 3,0 %" in t
    m = "{obj:{media:150, usable:true, n:20, avisos:[]}, precio_ref:100, rev:{'+1y':{r90:-4}}}"
    t = txt(js(f"lecMercado({m}, 110, 'USD')"))
    assert "Sin embargo" in t and "baja" in t and "un 4,0 %" in t and "−4" not in t
    t = txt(js("lecMercado({obj:{media:90, usable:true}, precio_ref:100, rev:{'+1y':{r90:-2}}}, 120, 'USD')"))
    assert "menos recorrido" in t and "Además" in t
    t = txt(js("lecMercado({obj:{media:900, usable:false, avisos:['dudoso: 9 veces el precio']}, precio_ref:100}, 120, 'USD')"))
    assert "no es fiable" in t and "no se compara" in t and "recorrido" not in t
    assert "no cambia" in txt(js("lecMercado({obj:{}, precio_ref:100, rev:{'+1y':{r90:0.4}}}, null, 'USD')"))


def test_evento_umbrales():
    base = "fecha:'2026-12-17', momento:'c', nReac:8, habitual:9, bat:7, conDato:7"
    assert "más de lo habitual" in txt(js(f"lecEvento({{{base}, opc:{{fiable:true, mov:11}}}})"))       # 1,22
    assert "menos de lo habitual" in txt(js(f"lecEvento({{{base}, opc:{{fiable:true, mov:7}}}})"))      # 0,78
    assert "en línea" in txt(js(f"lecEvento({{{base}, opc:{{fiable:true, mov:9}}}})"))
    assert "Sin cadena de opciones fiable" in txt(js(f"lecEvento({{{base}, opc:null}})"))
    t = txt(js("lecEvento({fecha:'2026-12-17', momento:'a', nReac:2, habitual:3, opc:{fiable:true, mov:5}})"))
    assert "pocas para hablar" in t and "habitual" not in t.split("Las opciones")[1] and "antes de la apertura" in t
    assert "Sin fecha" in txt(js("lecEvento({nReac:1, habitual:0.5})")) and "mediana" not in txt(js("lecEvento({nReac:1, habitual:0.5})"))


def test_riesgo_y_resumen():
    w = "{v:-45, ref:-50, ver:'Tensión', e:{nombre:'2008'}}"
    t = txt(js(f"lecRiesgo({w}, {{ver:'Rompe'}}, {{p:0.034, lim:'volatilidad'}})"))
    assert "caería un 45 %" in t and "rompe" in t and "Por tanto, tamaño máximo 3,4 %" in t
    r = js(f"lecResumen({{label:'Vigilar', cls:'warn', valor:'según sus cuentas vale X', w:{w}, B:{{ver:'Aguanta'}}, T:{{p:0.05}}, tec:'Alcista'}})")
    assert 'id="flec-mkt"' in r and 'id="flec-evt"' in r and txt(r).startswith("Vigilar. Según sus cuentas") and "Técnico alcista" in txt(r)


def test_sin_dato_siempre_con_negrita():
    """19: incluso sin datos, cada lectura lleva su frase clave en negrita (falló en JPM, financiera, el 12-dic)."""
    for e in ("lecTecnico({})", "lecValor({na:'financiera'}, 100, 'USD')", "lecMercado(null)", "lecMercado({obj:{}, precio_ref:100}, null, 'USD')",
              "lecRiesgo(null, null, null)", "lecEvento({nReac:0})", "lecLista([])"):
        assert "<b" in js(e), e
    assert "flujo de caja libre no mide" in txt(js("lecValor({na:'financiera'}, 100, 'USD')"))
