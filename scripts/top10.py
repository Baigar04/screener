"""R4 · Top 10 por plazo para la portada, con su examen histórico y su seguimiento semanal.

Reglas fijadas el 28-nov-2026 antes de calcular ninguna lista (documento del proyecto, «R4 · reglas fijadas antes de mirar»):
- Universo: capitalización ≥ 2.000 M$ y bolsa con índice con dividendos (BENCH de la fase 5); máx. 3 por sector; desempate por tamaño.
- Corto (3 m), filtro técnico semanal: precio > media 40 s; media 10 s > media 40 s; 26 s frente a su índice > 0;
  precio ≤ 1,25 × media 10 s; su bolsa sin «alerta» a 3 meses si su termómetro está validado. Orden: 26 s frente a su índice.
  Examen 2016-2026 cada 13 semanas sin solapar, coste 0,4 % por periodo; aprueba si el exceso frente a la media de los
  elegibles (mismo sesgo de supervivencia) es > 0 con t ≥ 2 y positivo en ≥ 60 % de los años.
- Medio (12 m): los 10 de mayor nota; tasa base de su bolsa al lado; resultado del Laboratorio; sin ventaja demostrada.
- Largo (3-5 años): margen del escenario base (motor de R3, scripts/escenarios.py); filtros escritos en el documento.
- Seguimiento: foto semanal de cada lista como cartera ficticia; resultado semanal = media de (valor − su índice), encadenado.
Entradas: universe.json, score.json, risk.json, prob.json, stress.json, macro.json, lab.json, t/*.json y los precios semanales
de los stress tests. Salida: data/top10.json.
"""
import json
import math
import os
import re
import sys
import urllib.request
from datetime import datetime, timezone

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from escenarios import CAPINT, escenarios  # noqa: E402
from fetch_prob import BENCH, NOMBRE, clean_jumps, load_weekly, mercado_prob, weekly_frame  # noqa: E402

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
SITE = os.environ.get("SITE_URL", "https://baigar04.github.io/screener/")
NOW = datetime.now(timezone.utc)
ERRORS = []
MCAP_MIN = 2e9
MAX_SECTOR = 3
N = 10
PASO = 13            # semanas por periodo del examen (≈ 3 meses)
COSTE = 0.4          # % por periodo (rotación completa)
EXAMEN = 2016
VERSION = 2
# v2 (28-nov, aprobada por Borja tras ver la v1 con datos reales): la v1 corta elegía valores «de lotería» (Moderna +388 % en 26 s) y su
# examen aprobaba por unas pocas subidas extremas (51 % de aciertos) infladas por el sesgo de supervivencia; la v1 larga se pegaba al tope
# del 200 % y elegía los mayores errores del método (anticipos de clientes, flujos atípicos). Cambios: ver REGLAS y CAMBIOS_V2.
CAMBIOS_V2 = ("Segunda versión, rediseñada tras ver la primera con datos reales. Corta: se ordena por la subida frente a su índice dividida por su "
              "volatilidad y se excluyen las subidas de más del 100 % en 26 semanas (la primera elegía valores de lotería y su examen aprobaba por unas "
              "pocas subidas extremas, con un 51 % de aciertos). Larga: se ordena por el escenario bajista, se exigen 5 ejercicios y se excluyen los "
              "precios que descuentan caídas de ventas de más del 5 % anual (la primera elegía los mayores errores del método).")
REGLAS = {
    "corto": "Precio por encima de su media de 40 semanas; media de 10 semanas por encima de la de 40; en 26 semanas ha subido más que su índice, "
             "pero no más de un 100 %; precio como mucho un 25 % sobre su media de 10 semanas; su bolsa sin «alerta» a 3 meses donde ese termómetro "
             "está validado. Orden: subida frente a su índice en 26 semanas dividida por su volatilidad (premia subidas constantes, no saltos). "
             "Capitalización ≥ 2.000 M$, máximo 3 por sector.",
    "medio": "Los 10 de mayor nota de ordenación con capitalización ≥ 2.000 M$, máximo 3 por sector. Al lado, la tasa base de su bolsa: "
             "cuántos valores de esa bolsa baten a su índice en 12 meses.",
    "largo": "Mayor margen del escenario BAJISTA frente al precio (motor de escenarios del Informe): valores en los que incluso el caso pesimista "
             "queda por encima del precio. Solo valores con escenarios aplicables y 5 o más ejercicios; el precio no puede descontar caídas de ventas "
             "de más del 5 % anual (suele ser un flujo de caja atípico); fuera eléctricas, inmobiliarias y telecos (el método las mide mal) y "
             "márgenes del escenario base de más del 200 % (probable error de datos). Capitalización ≥ 2.000 M$, máximo 3 por sector.",
}


def log(*a):
    print(*a, flush=True)


def load(name, default=None):
    try:
        return json.load(open(os.path.join(DATA, name)))
    except (OSError, ValueError):
        return default


def get_site(path):
    req = urllib.request.Request(SITE + path, headers={"User-Agent": "screener-personal"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def fin(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def r2(x, d=2):
    return round(float(x), d) if fin(x) else None


# ---------------------------------------------------------------- piezas puras (con tests)
def tope_sector(cands, sector_of, n=N, maxs=MAX_SECTOR):
    """cands ya ordenados: devuelve los n primeros con máximo maxs por sector."""
    out, cnt = [], {}
    for s in cands:
        k = sector_of.get(s) or "—"
        if cnt.get(k, 0) >= maxs:
            continue
        cnt[k] = cnt.get(k, 0) + 1
        out.append(s)
        if len(out) == n:
            break
    return out


def alerta_en(hist, umbral, mes):
    """Termómetro «a fecha»: último dato publicado antes del mes dado ('AAAA-MM'); True si está en alerta."""
    prev = [h for h in hist if h[0] < mes and fin(h[1])]
    return bool(prev) and prev[-1][1] >= umbral


def señales_corto(P, Bm):
    """Indicadores semanales del filtro corto (v2). P: precios; Bm: precio del índice de cada valor (mismas columnas).
    Devuelve (ok, rel, orden): rel = 26 s frente a su índice; orden = rel / volatilidad de 26 s del valor."""
    s10, s40 = P.rolling(10, min_periods=10).mean(), P.rolling(40, min_periods=40).mean()
    r26 = P / P.shift(26) - 1
    rel = r26 - (Bm / Bm.shift(26) - 1)
    vol = np.log(P).diff().rolling(26, min_periods=20).std() * math.sqrt(26)
    ok = (P > s40) & (s10 > s40) & (rel > 0) & (r26 <= 1.0) & (P <= 1.25 * s10) & (vol > 0)
    return ok, rel, rel / vol


def stats_examen(dif, fechas):
    """dif: exceso por periodo (%) frente a la media de elegibles. Criterio fijado antes de mirar."""
    x = np.array(dif, float)
    n = len(x)
    if n < 8:
        return {"n": n, "aprueba": False, "motivo": "pocos periodos"}
    m, sd = x.mean(), x.std(ddof=1)
    t = m / (sd / math.sqrt(n)) if sd > 0 else 0.0
    años = {}
    for f, v in zip(fechas, x):
        años[f[:4]] = años.get(f[:4], 0.0) + v
    pos = sum(1 for v in años.values() if v > 0) / len(años)
    return {"n": n, "media": r2(m), "t": r2(t), "anios_pos": r2(pos * 100, 0), "n_anios": len(años),
            "aprueba": bool(m > 0 and t >= 2 and pos >= 0.6), "por_anio": {k: r2(v) for k, v in sorted(años.items())}}


def seguir(prev, lista, precio_now, bench_now, semana, fecha):
    """Seguimiento semanal de una lista. prev: {'foto', 'serie'}; lista: [(sym, bench_ticker)].
    Cierra la foto de la semana anterior (si la hay) y abre la de esta semana; dentro de la misma semana, solo calcula «en curso»."""
    seg = {"foto": (prev or {}).get("foto"), "serie": list((prev or {}).get("serie") or [])}

    def exceso(foto):
        xs = []
        for s, p0, bt, b0 in foto["items"]:
            p1, b1 = precio_now.get(s), bench_now.get(bt)
            if fin(p1) and fin(b1) and p0 and b0:
                xs.append((p1 / p0 - 1) - (b1 / b0 - 1))
        return (sum(xs) / len(xs) * 100, len(xs)) if xs else (None, 0)

    nueva = {"semana": semana, "fecha": fecha,
             "items": [[s, precio_now[s], bt, bench_now[bt]] for s, bt in lista if fin(precio_now.get(s)) and fin(bench_now.get(bt))]}
    f = seg["foto"]
    if f and f.get("semana") != semana:
        ex, n = exceso(f)
        if ex is not None:
            acum = seg["serie"][-1][3] if seg["serie"] else 0.0
            acum = ((1 + acum / 100) * (1 + ex / 100) - 1) * 100
            seg["serie"].append([f["fecha"], fecha, r2(ex), r2(acum), n])
        seg["foto"] = nueva
    elif not f:
        seg["foto"] = nueva
    ex, n = exceso(seg["foto"]) if seg["foto"] else (None, 0)
    seg["en_curso"] = {"desde": seg["foto"]["fecha"] if seg["foto"] else None, "ex": r2(ex), "n": n}
    seg["desde"] = seg["serie"][0][0] if seg["serie"] else (seg["foto"] or {}).get("fecha")
    return seg


# ---------------------------------------------------------------- listas
PREFERENTE = re.compile(r"^\d{4}[A-Z]\.TW$")   # acciones preferentes de Taiwán (2882B.TW…): renta casi fija, no acciones ordinarias


def preparar(U):
    elig = [r for r in U if fin(r.get("mcap_usd")) and r["mcap_usd"] >= MCAP_MIN and mercado_prob(r) in BENCH and not PREFERENTE.match(r["sym"])]
    return elig, {r["sym"]: r for r in elig}


def bench_tickers(W):
    bt = {}
    for k, cands in BENCH.items():
        for t, _tr in cands:
            s = W.get(t)
            if s and (s[-1][0] - s[0][0]).days > 3650:
                bt[k] = t
                break
    return bt


def corto(elig, R, W, risk):
    mk = {r["sym"]: mercado_prob(r) for r in elig}
    bt = bench_tickers(W)
    syms = [s for s in R if mk[s] in bt and s in W]
    P = clean_jumps(weekly_frame(W, syms))
    B = weekly_frame(W, sorted(set(bt.values())))
    idx = P.index.union(B.index)
    P, B = P.reindex(idx).ffill(limit=2), B.reindex(idx).ffill(limit=2)
    Bm = pd.DataFrame({s: B[bt[mk[s]]] for s in P.columns}, index=idx)
    ok, rel, orden = señales_corto(P, Bm)
    sector = {s: R[s].get("sector") for s in P.columns}
    mcap = {s: R[s]["mcap_usd"] for s in P.columns}
    term = {}
    for k, m in ((risk or {}).get("mercados") or {}).items():
        h3 = m.get("h3") or {}
        if (h3.get("actual") or {}).get("validado"):
            term[k] = (h3.get("hist") or [], (h3.get("umbrales") or {}).get("alerta", 30), h3["actual"])

    def lista_en(i, vivo=False):
        mes = f"{idx[i].year:04d}-{idx[i].month:02d}"
        c = [s for s in P.columns if ok.iat[i, P.columns.get_loc(s)]]
        if term:
            def alerta(s):
                tr = term.get(mk[s])
                if not tr:
                    return False
                if vivo:
                    return fin(tr[2].get("p")) and tr[2]["p"] >= tr[1]
                return alerta_en(tr[0], tr[1], mes)
            c = [s for s in c if not alerta(s)]
        c.sort(key=lambda s: (-orden.iat[i, P.columns.get_loc(s)], -mcap[s]))
        return tope_sector(c, sector)

    # examen
    ini = int(np.searchsorted(idx, pd.Timestamp(f"{EXAMEN}-01-01")))
    per, dif, vs_idx, univ, curva = [], [], [], [], []
    acl, acu, fin_ult = 0.0, 0.0, None
    for i in range(ini, len(idx) - PASO, PASO):
        j = i + PASO
        exs = (P.iloc[j] / P.iloc[i] - 1) - (Bm.iloc[j] / Bm.iloc[i] - 1)
        valid = exs.dropna()
        if len(valid) < 30:
            continue
        L = [s for s in lista_en(i) if s in valid.index]
        if len(L) < 5:
            continue
        lx = valid[L].mean() * 100 - COSTE
        ux = valid.mean() * 100
        f = idx[i].date().isoformat()
        per.append(f)
        dif.append(lx - ux)
        vs_idx.append(lx)
        univ.append(ux)
        acl = ((1 + acl / 100) * (1 + lx / 100) - 1) * 100
        acu = ((1 + acu / 100) * (1 + ux / 100) - 1) * 100
        curva.append([f, r2(acl, 1), r2(acu, 1)])
        fin_ult = idx[j].date().isoformat()
    st = stats_examen(dif, per)
    st["sesgo"] = True   # el examen no puede limpiar el sesgo de supervivencia: la lista queda «sin ventaja demostrada» aunque apruebe
    st.update({"desde": per[0] if per else None, "hasta": fin_ult,
               "lista_vs_indice": r2(np.mean(vs_idx)) if vs_idx else None, "media_vs_indice": r2(np.mean(univ)) if univ else None,
               "acierto": r2(100 * np.mean(np.array(dif) > 0), 0) if dif else None, "peor": r2(min(dif)) if dif else None,
               "curva": curva, "coste": COSTE, "paso_semanas": PASO})
    # lista de hoy
    i = len(idx) - 1
    L = lista_en(i, vivo=True)
    items = [{"sym": s, "rel26": r2(rel.iat[i, P.columns.get_loc(s)] * 100, 1), "orden": r2(orden.iat[i, P.columns.get_loc(s)], 2), "mk": mk[s],
              "sobre40": r2((P.iat[i, P.columns.get_loc(s)] / P[s].iloc[max(0, i - 39):i + 1].mean() - 1) * 100, 1)} for s in L]
    n_ok = int(ok.iloc[i].sum())
    pn = {s: float(P[s].iloc[i]) for s in P.columns if fin(P[s].iloc[i])}
    bn = {t: float(B[t].iloc[i]) for t in B.columns if fin(B[t].iloc[i])}
    return {"items": items, "n_filtro": n_ok, "fecha": idx[i].date().isoformat(), "examen": st}, pn, bn, {s: bt[mk[s]] for s in P.columns}


def medio(elig, R, score, prob, lab):
    nota = (score or {}).get("total_defecto") or {}
    c = [s for s in R if fin(nota.get(s))]
    c.sort(key=lambda s: (-nota[s], -R[s]["mcap_usd"]))
    L = tope_sector(c, {s: R[s].get("sector") for s in c})
    pm = (prob or {}).get("mercados") or {}
    items = []
    for s in L:
        k = mercado_prob(R[s])
        b = pm.get(k, {}).get("base_hoy")
        items.append({"sym": s, "nota": r2(nota[s], 0), "mk": k, "base": r2(float(b), 0) if b not in (None, "") else None})
    comp = ((lab or {}).get("compuesto") or {}).get("actual") or {}
    lab_r = {"meses": comp.get("meses"), "valores": (lab or {}).get("universo"), "horizonte": (lab or {}).get("horizonte"),
             "ls_neto_anual": comp.get("ls_neto_anual"), "ic_t": comp.get("ic_t"), "desde": (lab or {}).get("desde"), "hasta": (lab or {}).get("hasta")}
    return {"items": items, "n_con_nota": len(c), "laboratorio": lab_r}


F20 = {"con_valor": 0, "sbc": 0, "adq": 0, "wacc_menor": 0}
F24 = {"margen estable": 0, "cíclico": 0, "con consenso del año siguiente": 0}   # fase 24: recuento de las reglas en el universo


def largo(elig, R, stress, macro):
    t10 = (stress or {}).get("tipos10") or {}
    fx = ((stress or {}).get("divisas") or {}).get("fx") or {}
    ser = (macro or {}).get("series") or {}
    us = (ser.get("us10y") or {}).get("valor")
    ez = (ser.get("ez10y") or {}).get("valor")
    res, motivos = {}, {}
    for s, r in R.items():
        if CAPINT.search(f"{r.get('sector') or ''} {r.get('industria') or ''}"):
            motivos["sector"] = motivos.get("sector", 0) + 1
            continue
        try:
            d = json.load(open(os.path.join(DATA, "t", f"{s}.json")))
        except (OSError, ValueError):
            motivos["sin cuentas"] = motivos.get("sin cuentas", 0) + 1
            continue
        try:   # fase 24: con los datos del mercado, la valoración parte del año en curso
            d["m"] = json.load(open(os.path.join(DATA, "m", f"{s.replace('/', '_')}.json")))
        except (OSError, ValueError):
            d["m"] = None
        e = escenarios(r, d, t10, fx, us, ez)
        if "na" not in e:
            b = e["base"]["src"].split(" (")[0]
            F24[b] = F24.get(b, 0) + 1
            F24["margen estable"] += bool(e["estable"])
            F24["cíclico"] += bool(e["ciclico"])
            F24["con consenso del año siguiente"] += bool(e["cons"] and e["cons"].get("g1") is not None)
        if "na" not in e:   # fase 20: recuento en todo el universo
            F20["con_valor"] += 1
            F20["sbc"] += bool(e.get("sbc"))
            F20["adq"] += bool(e.get("adq"))
            W = e.get("wacc") or {}
            F20["wacc_menor"] += bool(W and W["wacc"] < min(14, max(6, W["ke"])) - 0.05)
        if "na" in e:
            motivos[e["na"]] = motivos.get(e["na"], 0) + 1
            continue
        if e["n"] + 1 < 5 or not (e["S"][0]["px"] > 0) or "g" not in e["gi"] or e["gi"]["g"] < -5:
            motivos["filtro"] = motivos.get("filtro", 0) + 1
            continue
        up = e["S"][1]["up"]
        if up is None or up > 200:
            motivos["margen > 200 %"] = motivos.get("margen > 200 %", 0) + 1
            continue
        res[s] = e
    c = sorted(res, key=lambda s: (-res[s]["S"][0]["up"], -R[s]["mcap_usd"]))
    L = tope_sector(c, {s: R[s].get("sector") for s in c})
    items = [{"sym": s, "up": r2(res[s]["S"][1]["up"], 0), "up_bajista": r2(res[s]["S"][0]["up"], 0), "base": r2(res[s]["S"][1]["px"]), "bajista": r2(res[s]["S"][0]["px"]),
              "g_desc": r2(res[s]["gi"]["g"], 1), "g_hist": r2(res[s]["cg"], 1), "fuente": res[s]["src"]} for s in L]
    positivos = sum(1 for e in res.values() if e["S"][1]["up"] > 0)
    log(f"Fase 20 · valoración: {F20['con_valor']} valores con valor · pagos en acciones restados en {F20['sbc']} · aviso de adquisición en {F20['adq']} · "
        f"WACC por debajo del coste del capital propio (deuda) en {F20['wacc_menor']}")
    log("Fase 24 · valoración 2.0:", json.dumps(F24, ensure_ascii=False))
    return {"items": items, "n_aplicables": len(res), "n_sobre_precio": positivos, "descartes": motivos}


def main():
    U = (load("universe.json") or {}).get("filas") or []
    if not U:
        log("Sin universo: no se calcula")
        return 0
    elig, R = preparar(U)
    log(f"Elegibles (≥ 2.000 M$ y con índice): {len(elig)} de {len(U)}")
    risk, prob, stress, macro = load("risk.json"), load("prob.json"), load("stress.json"), load("macro.json")
    score, lab = load("score.json"), load("lab.json")
    W = load_weekly(sorted(set(R) | {t for c in BENCH.values() for t, _ in c}))
    out = {"generado": NOW.isoformat(timespec="seconds"), "version": VERSION, "cambios_v2": CAMBIOS_V2, "errores": ERRORS, "reglas": REGLAS, "mcap_min": MCAP_MIN,
           "n_elegibles": len(elig), "nombres_mercado": NOMBRE, "listas": {}}
    pn, bn, btk = {}, {}, {}
    try:
        out["listas"]["corto"], pn, bn, btk = corto(elig, R, W, risk)
        ex = out["listas"]["corto"]["examen"]
        log(f"Corto: {len(out['listas']['corto']['items'])} valores · examen {ex.get('n')} periodos · exceso frente a la media {ex.get('media')} % "
            f"(t {ex.get('t')}, años positivos {ex.get('anios_pos')} %) → {'APRUEBA' if ex.get('aprueba') else 'no aprueba'}")
    except Exception as e:  # noqa: BLE001
        ERRORS.append({"fuente": "lista corta", "serie": "corto", "motivo": str(e)[:200]})
        log("Error en la lista corta:", e)
    try:
        out["listas"]["medio"] = medio(elig, R, score, prob, lab)
        log(f"Medio: {len(out['listas']['medio']['items'])} valores")
    except Exception as e:  # noqa: BLE001
        ERRORS.append({"fuente": "lista media", "serie": "medio", "motivo": str(e)[:200]})
    try:
        out["listas"]["largo"] = largo(elig, R, stress, macro)
        lg = out["listas"]["largo"]
        log(f"Largo: {len(lg['items'])} valores · {lg['n_aplicables']} con escenarios · descartes {lg['descartes']}")
    except Exception as e:  # noqa: BLE001
        ERRORS.append({"fuente": "lista larga", "serie": "largo", "motivo": str(e)[:200]})
    for k, L in out["listas"].items():
        for it in L.get("items", []):
            r = R.get(it["sym"], {})
            it.update({"nombre": r.get("nombre"), "sector": r.get("sector"), "moneda": r.get("moneda"), "precio": r.get("precio")})
    # seguimiento: se relee el publicado
    prev = {}
    try:
        prev = json.loads(get_site("data/top10.json")).get("seguimiento") or {}
    except Exception as e:  # noqa: BLE001
        log("Sin top10.json publicado (primera vez o sin conexión):", str(e)[:80])
    iso = NOW.isocalendar()
    semana = f"{iso[0]}-W{iso[1]:02d}"
    hoy = NOW.date().isoformat()
    seg = {}
    for k, L in out["listas"].items():
        lista = [(it["sym"], btk.get(it["sym"])) for it in L.get("items", []) if btk.get(it["sym"])]
        seg[k] = seguir(prev.get(k), lista, pn, bn, semana, hoy)
    out["seguimiento"] = seg
    json.dump(out, open(os.path.join(DATA, "top10.json"), "w"), ensure_ascii=False, separators=(",", ":"))
    log(f"top10.json escrito · {sum(len(L.get('items', [])) for L in out['listas'].values())} valores · {len(ERRORS)} errores")
    return 0


if __name__ == "__main__":
    sys.exit(main())
