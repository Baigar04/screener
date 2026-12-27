"""Fase 23: datos y textos fiables (reglas en claude/datos-f23-reglas.md). Casos sacados del informe de TER del 16-dic."""
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import fetch_mercado as M  # noqa: E402


def test_crecimiento_de_ventas_calculado_y_no_el_campo_de_yahoo():
    # TER (16-dic): Yahoo daba crecimiento 0,0 y 1,0 (0 % y +100 %); con las ventas del año anterior sale +21,4 % y +64,0 %
    v = {"0q": [1315356970.0, 1299600000.0, 1350500000.0, 15, 0.0, 1083337000.0],
         "0y": [5232096810.0, 5214000000.0, 5267934000.0, 18, 1.0, 3190024000.0],
         "+1y": [6538191170.0, 5815000000.0, 7015000000.0, 18, 0.0, 5232096810.0],
         "+1q": [1399472950.0, 1331184000.0, 1599000000.0, 13, 0.0, None]}
    out = M.crec_ventas(v)
    assert round(out["0q"][4] * 100, 1) == 21.4 and round(out["0y"][4] * 100, 1) == 64.0 and round(out["+1y"][4] * 100, 1) == 25.0
    assert out["+1q"][4] is None                                # sin base del año anterior: sin crecimiento, nunca el de Yahoo
    assert M.crec_ventas({"0y": [100.0, 90.0, 110.0, 5, 3.0]})["0y"][4] is None   # lectura antigua de 5 campos


def _ef():
    try:
        import yfinance  # noqa: F401
    except ImportError:   # en local sin yfinance: estas funciones no lo usan
        import types
        sys.modules["yfinance"] = types.ModuleType("yfinance")
    import fetch_equities as F
    return F


def test_noticias_solo_de_la_propia_empresa():
    F = _ef()
    otra = ["2026-12-10", "otras", "Universal Display (OLED) beats estimates on strong demand", "u", "Yahoo", "OLED materials"]
    propia = ["2026-12-10", "otras", "Teradyne shares fall after guidance", "u", "Yahoo"]
    ticker = ["2026-12-10", "otras", "Chip testers: TER and peers rally", "u", "Yahoo"]
    assert not F.de_la_empresa(otra, "TER", "Teradyne, Inc.")
    assert F.de_la_empresa(propia, "TER", "Teradyne, Inc.") and F.de_la_empresa(ticker, "TER", "Teradyne, Inc.")
    assert F.de_la_empresa(["d", "c", "Santander gana un 12 % más", "u", "p"], "SAN.MC", "Banco Santander, S.A.")
    assert F.de_la_empresa(["d", "c", "BBVA sube en bolsa", "u", "p"], "SAN.MC", "Banco Santander, S.A.")      # sin ticker de otra: se queda (prudente)
    assert F.de_la_empresa(["d", "c", "Google unveils new AI chip", "u", "p"], "GOOGL", "Alphabet Inc.")       # la marca, no el nombre legal
    assert not F.de_la_empresa(["d", "c", "Nvidia (NVDA) hits record", "u", "p"], "GOOGL", "Alphabet Inc.")
    assert F.de_la_empresa(["d", "c", "Cualquier cosa", "u", "p"], "MMM", "3M Co")   # sin nombre distintivo: no se filtra


# ---- front ----
NOMBRES = "Q,qLabel,chg,crecVentas"
AYUDAS = ("globalThis.nf=(v,d=2)=>v==null?'—':Number(v).toLocaleString('es-ES',{minimumFractionDigits:d,maximumFractionDigits:d});"
          "globalThis.sgn=(v,d=1)=>(v>0?'+':v<0?'−':'')+nf(Math.abs(v),d);globalThis.esc=(s)=>String(s);globalThis.fmtDate=(s)=>s;"
          "globalThis.FY={fin:0,pres:1,v:2,bn:3,ebit:4,pat:5,deuda:6,cfo:7,capex:8,acc:9,act:10,bruto:11,ac:12,pc:13,caja:14,sbc:15,int:16,v1:17,v2:18,rec:19,accd:20};")


def js(expr, nombres=NOMBRES):
    out = subprocess.run(["node", str(ROOT / "tests/js_eval.mjs"), str(ROOT / "assets/ficha.js"), nombres, f"(() => {{ {AYUDAS} return {expr}; }})()"],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def test_front_crecimiento_desde_la_sec_para_ter():
    q = [["2025-09-28", "", 769210000, 1, 1, 1, 1, 1, 0.75, "FY2025Q3", "10-Q"], ["2025-12-31", "", 1083337000, 1, 1, 1, 1, 1, 1.62, "FY2025Q4", "10-K"],
         ["2026-03-29", "", 1282494000, 1, 1, 1, 1, 1, 2.53, "FY2026Q1", "10-Q"], ["2026-06-28", "", 1328990000, 1, 1, 1, 1, 1, 2.38, "FY2026Q2", "10-Q"],
         ["2026-09-27", "", 1305950000, 1, 1, 1, 1, 1, 2.17, "FY2026Q3", "10-Q"]]
    fy = [["2025-12-31", "2026-02-19", 3190024000]]
    m = {"ventas": {"0q": [1315356970.0, 0, 0, 15, 0.0], "+1q": [1399472950.0, 0, 0, 13, 0.0], "0y": [5232096810.0, 0, 0, 18, 1.0], "+1y": [6538191170.0, 0, 0, 18, 0.0]}}
    r = js(f"crecVentas({json.dumps(m)}, {{q: {json.dumps(q)}, fy: {json.dumps(fy)}}})")
    assert round(r["0q"]["g"], 1) == 21.4 and "2025" in r["0q"]["src"]
    assert round(r["+1q"]["g"], 1) == 9.1                      # frente al T1 2026 (1.282 M$)
    assert round(r["0y"]["g"], 1) == 64.0 and r["0y"]["src"] == "SEC, ejercicio 2025"
    assert round(r["+1y"]["g"], 1) == 25.0
    # sin SEC ni base de la fuente: sin dato (nunca el 0 % / +100 % de Yahoo)
    r = js(f"crecVentas({json.dumps(m)}, {{}})")
    assert r["0q"] is None and r["0y"] is None and round(r["+1y"]["g"], 1) == 25.0


def test_ningun_campo_growth_de_ventas_en_el_front():
    src = (ROOT / "assets/ficha.js").read_text()
    assert not re.search(r"ventas\??\.\[p\]\??\.\[4\]", src) and "m.ventas[p][4]" not in src


def test_titular_no_dice_lo_contrario_de_lo_que_pasa():
    src = (ROOT / "assets/ficha.js").read_text()
    # todas las veces que se dice «el beneficio crece menos que las ventas» va condicionado al beneficio interanual
    for m in re.finditer(r"el beneficio crece menos que las ventas", src):
        trozo = src[max(0, m.start() - 160):m.start()]
        assert "gNet" in trozo, trozo


def test_recuento_completo_y_coma_decimal():
    src = (ROOT / "assets/ficha.js").read_text()
    assert 'n("neutro")' in src and '${n("mal")} mal' in src and 'n("ojo") + n("mal")' not in src
    assert "${Math.abs(v)} ${t}" not in src                     # la etiqueta escribía «−0.5»


def test_base_casi_nula_sin_porcentaje():
    # ACHR (27-dic): ventas casi nulas en 2025 y +5.669 % previsto: el % no informa y no se da
    fy = [["2025-12-31", "2026-02-19", 1000000]]
    m = {"ventas": {"0y": [57690000.0, 0, 0, 6, 0.0], "+1y": [60000000.0, 0, 0, 6, 0.0]}}
    r = js(f"crecVentas({json.dumps(m)}, {{q: [], fy: {json.dumps(fy)}}})")
    assert r["0y"]["g"] is None and r["0y"]["sinComp"] is True and round(r["+1y"]["g"], 1) == 4.0
