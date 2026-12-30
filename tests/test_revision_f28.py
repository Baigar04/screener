"""Fase 28 · revisión como analista: correcciones de raíz tras leer los informes con datos reales."""
import sys, types, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
sys.modules.setdefault("yfinance", types.ModuleType("yfinance"))
import fetch_equities as F


def test_multiplos_al_precio_de_cierre():
    r = {"precio": 220.35, "per": 27.3, "per_fwd": 19.6, "ps": 9.0, "mcap": 37e9}
    F.ajusta_multiplos(r, {"px_fund": 237.7})
    assert round(r["per"], 1) == 25.3 and round(r["per_fwd"], 1) == 18.2 and r["mcap"] < 37e9


def test_referencia_antigua_por_capitalizacion_y_fuera_de_rango():
    r = {"precio": 110.0, "per": 20.0}
    F.ajusta_multiplos(r, {"mcap": 1000.0, "acciones": 10.0})
    assert r["per"] == 22.0
    r = {"precio": 5000.0, "per": 20.0}          # GBp frente a GBP: no se toca
    F.ajusta_multiplos(r, {"mcap": 500.0, "acciones": 10.0})
    assert r["per"] == 20.0


def test_etiqueta_del_trimestre_comparativo():
    import fetch_sec as S
    assert S.label(2026, "Q2", "2025-06-30", "2026-08-03") == "FY2025Q2"     # comparativo de un CIK nuevo
    assert S.label(2026, "Q2", "2026-06-30", "2026-08-03") == "FY2026Q2"
    assert S.label(2027, "Q1", "2026-04-30", "2026-06-05") == "FY2027Q1"     # ejercicio desplazado: se respeta


def test_reetiqueta_la_cache():
    import fetch_sec as S
    sim = {"XOM": {"q": [["2025-06-30", "2026-08-03", 1, 1, 0, 0, 0, 0, 0, "FY2026Q2"], ["2026-06-30", "2026-08-03", 1, 1, 0, 0, 0, 0, 0, "FY2026Q2"]]}}
    assert S.reetiqueta(sim) == 1 and sim["XOM"]["q"][0][9] == "FY2025Q2" and sim["XOM"]["q"][1][9] == "FY2026Q2"


def test_opciones_solo_eeuu():
    import json, subprocess
    from datetime import date, timedelta
    from test_natenberg_f26 import NOMBRES, AYUDAS, ROOT
    I = {"r": {"sym": "SAN.MC", "precio": 10.0, "region": "Europa"}, "E": None, "mur": {"diaria": "bajista", "semanal": "mixta"}, "B": None, "m": None,
         "ev": {"fecha": (date.today() + timedelta(days=40)).isoformat(), "nReac": 8, "habitual": 2.2, "opc": None},
         "ins": None, "sm": None, "VD": None, "cur": "EUR"}
    expr = f"(() => {{ const F = hechosHz({json.dumps(I)}); return mapaNatenberg(F, null); }})()"
    out = subprocess.run(["node", str(ROOT / "tests/js_eval.mjs"), str(ROOT / "assets/ficha.js"), NOMBRES, f"(() => {{ {AYUDAS} return {expr}; }})()"],
                         capture_output=True, text=True, check=True).stdout
    M = json.loads(out)
    assert M["noUS"] is True and "solo se lee para valores de EE. UU." in M["motivo"]


def test_largo_plazo_frente_a_lo_que_espera_la_valoracion():
    from test_conclusion_f22 import caso, run, txt
    # ASML: pide 18,5 %; su historia 15,6 % (en contra con la regla vieja); la valoración espera ~22 %: a favor
    E = {"S": [{}, {"px": 1436.0}, {}], "k": 10.1, "gi": {"g": 18.5}, "cg": 15.6, "camino": [29.6, 26.1, 22.6, 19.1, 15.6]}
    x = run(caso(r={"sym": "ASML.AS", "precio": 1271.8}, E=E))
    hz = {h["id"]: h for h in x["C"]["hz"]}
    assert hz["largo"]["l"] == "a favor" and "que espera la valoración" in txt(hz["largo"]["f"]) and x["bad"] == []


def test_indice_incompleto_conserva_el_publicado():
    # 30-dic: el Nasdaq-100 llegó vacío (Wikipedia movió la tabla) y el universo lo perdió en silencio
    rows = {f"S{i}": {"indices": ["S&P 500"]} for i in range(500)}
    rows.update({f"N{i}": {"indices": ["Nasdaq-100"]} for i in range(3)})
    for k, m in F.MINIMOS.items():
        if k not in ("S&P 500", "Nasdaq-100"):
            rows.update({f"{k}{i}": {"indices": [k]} for i in range(m)})
    pub = [{"sym": "ANT", "indices": ["Nasdaq-100"]}, {"sym": "S1", "indices": ["S&P 500", "Nasdaq-100"]}]
    F.ERRORS.clear()
    assert F.minimos_indices(rows, pub) == ["Nasdaq-100"]
    assert "Nasdaq-100" in rows["ANT"]["indices"] and "Nasdaq-100" in rows["S1"]["indices"]
    assert any(e["serie"] == "Nasdaq-100" for e in F.ERRORS)
