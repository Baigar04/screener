"""Ra3 · Red de contagio: proveedores del universo que declaran en su 10-K a una de las 7 grandes como cliente de ≥ 10 % de sus ventas.

Reglas fijadas el 1-dic-2026 antes de descargar ningún dato (documento del proyecto «claude/red-ra3-reglas.md»).
Solo contexto: no entra en nota, valoración, etiqueta del Informe ni listas. Salida: data/red.json.
Para no descargar cientos de 10-K cada día, los resultados por documento se guardan en red.json (cache) y se releen de la web publicada.
"""
import json
import math
import os
import re
import sys
import time
import urllib.parse

import numpy as np
from datetime import datetime, timedelta, timezone


sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetch_prob import clean_jumps, load_weekly, weekly_frame  # noqa: E402
from fetch_risk import UA_SEC, http_get  # noqa: E402

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
SITE = os.environ.get("SITE_URL", "https://baigar04.github.io/screener/")
NOW = datetime.now(timezone.utc)
ERRORS = []
MESES = 18
MAX_DOCS = int(os.environ.get("RED_MAX_DOCS", "700"))   # documentos nuevos por actualización (el resto, en las siguientes)
GIGANTES = {
    "AAPL": ("Apple", ["Apple"]),
    "MSFT": ("Microsoft", ["Microsoft"]),
    "GOOGL": ("Alphabet", ["Alphabet", "Google"]),
    "AMZN": ("Amazon", ["Amazon"]),
    "META": ("Meta Platforms", ["Meta Platforms", "Meta", "Facebook"]),
    "NVDA": ("Nvidia", ["NVIDIA", "Nvidia"]),
    "TSLA": ("Tesla", ["Tesla"]),
}
MISMA = {"GOOGL": ("GOOG",), "META": ("FB",)}   # otras clases de acción de la misma empresa
# búsqueda: el nombre y «accounted for» en el mismo 10-K (dos frases exactas); más «sales to <gigante>» y «revenue from <gigante>»
FRASES = ['{n}" "accounted for', "sales to {n}", "revenue from {n}", '{n}" "% of our net']
VENTAS = re.compile(r"revenue|net sales|\bsales\b|net revenues?", re.I)


def log(*a):
    print(*a, flush=True)


def load(name, default=None):
    try:
        return json.load(open(os.path.join(DATA, name)))
    except (OSError, ValueError):
        return default


def fin(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


# ---------------------------------------------------------------- extracción (pieza pura, con tests)
def texto(html):
    t = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", html)
    t = re.sub(r"<[^>]+>", " ", t)
    t = re.sub(r"&nbsp;|&#160;|&#xa0;", " ", t, flags=re.I)
    t = re.sub(r"&amp;", "&", t)
    t = re.sub(r"&[a-z#0-9]+;", " ", t)
    return re.sub(r"\s+", " ", t)


VERBO = r"(?:accounted for|represented|generated|comprised|was|were|totaled)"
CUANTO = r"(?:approximately |about |over |more than |nearly |roughly |an aggregate of )?"
PCT = r"(\d{1,3}(?:\.\d+)?)\s?(?:%|percent)"
DE = r"\s+of\s+(?:our\s+|its\s+|the\s+company'?s\s+|total\s+|consolidated\s+|worldwide\s+|net\s+)*(?:net\s+)?(?:revenues?|sales)"
# dependencias que no son un cliente directo (plataformas de cobro o de venta, productos revendidos) y sumas de varios clientes
NO_CLIENTE = re.compile(r"\b(app store|play store|platform|consoles?|marketplaces?|products?|store)\b", re.I)
SUMA = re.compile(r"\b(combined|collectively|together|aggregate|in total|largest customers|largest clients|top (?:two|three|four|five|\d+) customers)\b", re.I)


def _sin_anios(items):
    return [x for x in items if not re.fullmatch(r"(?:in |fiscal |for )?(?:fiscal )?(?:years? )?\d{4}", x.strip(), re.I)]


def respectivamente(fr, nombres):
    """«Apple and Qualcomm accounted for 29.8% and 11.1% of our net sales, respectively» → % del gigante por su posición.
    Con un solo cliente y varios ejercicios («In 2025, 2024 and 2023, Amazon accounted for 27.4%, 30.9% and 30.7%, respectively»)
    → el primero (último ejercicio). None si la lista no cuadra."""
    v = re.search(r"\b" + VERBO + r"\b", fr)
    if not v:
        return None
    antes, tras = fr[:v.start()], fr[v.end():]
    if re.search(r"\bpurchases?\b|\bsegment\b", fr, re.I) or not re.search(DE, tras, re.I):
        return None     # compras al gigante (es proveedor, no cliente) o % de un segmento: fuera
    low = tras.lower()
    tras = tras[:low.find("respectively")] if "respectively" in low else tras
    # fuera los umbrales («more than 10% of our net revenue, at 27.4%…»): solo cuentan las cifras
    pcts = [float(mm.group(1)) for mm in re.finditer(PCT, tras) if not re.search(r"(more than|less than|over|under|at least)\s*$", tras[max(0, mm.start() - 15):mm.start()], re.I)]
    seg = re.split(r"[:;(]|\bcustomers?\b|\bclients?\b|\bincluding\b", antes)[-1]
    items = _sin_anios([x.strip(" ,") for x in re.split(r",|\band\b", seg) if x.strip(" ,")])
    pat = re.compile(r"\b(" + "|".join(re.escape(n) for n in nombres) + r")\b")
    idx = [i for i, it in enumerate(items) if pat.search(it)]
    if len(idx) != 1 or not pcts:
        return None
    if len(items) == 1:
        return pcts[0]
    return pcts[idx[0]] if len(items) == len(pcts) else None


def frases_cliente(txt, nombres):
    """[(pct, frase)]: «<gigante> … accounted for / represented / generated X % of our revenue / sales» en la misma frase,
    con el % justo después del verbo; listas con «respectively» emparejadas por posición. Fuera: cuentas a cobrar, «less than»,
    plataformas y productos revendidos, y sumas de varios clientes."""
    out = []
    nom = r"\b(?:" + "|".join(re.escape(n) for n in nombres) + r")\b"
    for m in re.finditer(nom, txt):
        a = max(txt.rfind(". ", max(0, m.start() - 300), m.start()) + 2, m.start() - 300, 0)
        b_pt = txt.find(". ", m.end())
        b = min(b_pt if b_pt > 0 else len(txt), m.end() + 300)
        fr = txt[a:b + 1].strip()
        if len(fr) > 450 or "receivable" in fr.lower():
            continue
        if "respectively" in fr.lower():
            v = respectivamente(fr, nombres)
            if v is not None and 10 <= v <= 100 and not re.search(r"less than\s+" + re.escape(f"{v:g}"), fr):
                out.append((v, fr))
            continue
        k = re.compile(r"(?P<gap>[^.%]{0,90}?)\b" + VERBO + r"\s+" + CUANTO + PCT + DE, re.I).match(txt, m.end())
        if not k or k.end() > b + 1:
            continue
        gap = k.group("gap")
        if re.search(r"\bsegment\b|\bpurchases?\b", fr, re.I):
            continue
        if NO_CLIENTE.search(gap) or "$" in gap or SUMA.search(fr) or re.search(r"(,|\band\b|\bor\b)\s+[A-Z][\w&.-]+", gap):
            continue
        if re.search(r"\b(less than|under|below)\s*$", txt[max(0, k.start(2) - 30):k.start(2)], re.I):
            continue
        antes = txt[max(a, m.start() - 60):m.start()]
        if re.search(r"[A-Z][\w&.-]+\s*(,|\band\b)\s*$", antes):
            continue
        v = float(k.group(2))
        if 10 <= v <= 100:
            out.append((v, fr))
    return out


def mejor(fr):
    """Si el 10-K menciona varias veces al cliente: la frase del ejercicio más reciente (año más alto citado); a igualdad, el
    mayor porcentaje (corrección del 1-dic: antes elegía siempre el mayor y podía tomar un ejercicio anterior)."""
    def anio(f):
        a = [int(y) for y in re.findall(r"\b(20\d{2})\b", f)]
        return max(a) if a else 0
    return max(fr, key=lambda x: (anio(x[1]), x[0])) if fr else None


# ---------------------------------------------------------------- SEC
def efts(q, desde, hasta, paginas=5):
    out, hits = [], []
    for pg in range(paginas):     # la búsqueda devuelve 100 resultados por página
        url = ("https://efts.sec.gov/LATEST/search-index?q=" + urllib.parse.quote(f'"{q}"') +
               f"&forms=10-K&dateRange=custom&startdt={desde}&enddt={hasta}&from={pg * 100}")
        j = json.loads(http_get(url, ua=UA_SEC, timeout=60))
        hh = (j.get("hits") or {}).get("hits") or []
        hits += hh
        tot = ((j.get("hits") or {}).get("total") or {}).get("value", 0)
        if len(hh) < 100 or (pg + 1) * 100 >= tot:
            break
        time.sleep(0.15)
    for h in hits:
        s = h.get("_source") or {}
        adsh, _, fn = (h.get("_id") or "").partition(":")
        for c in s.get("ciks") or []:
            out.append({"cik": int(c), "adsh": adsh, "file": fn, "fecha": s.get("file_date"), "form": s.get("form")})
    return out


def doc_url(cik, adsh, fn):
    return f"https://www.sec.gov/Archives/edgar/data/{cik}/{adsh.replace('-', '')}/{fn}"


def mapa_cik(U):
    tick = json.loads(http_get("https://www.sec.gov/files/company_tickers.json", ua=UA_SEC))
    cik2sym = {}
    for v in tick.values():
        t = str(v["ticker"]).upper().replace("-", ".")
        for cand in (t, t.replace(".", "-")):
            if cand in U:
                cik2sym[int(v["cik_str"])] = cand
    return cik2sym


def candidatos(cik2sym, desde, hasta):
    cand = {}
    for g, (_, nombres) in GIGANTES.items():
        for n in nombres:
            for f in FRASES:
                try:
                    for h in efts(f.format(n=n), desde, hasta):
                        if h["cik"] in cik2sym and h["form"] == "10-K" and h["file"].lower().endswith((".htm", ".html")):
                            k = h["cik"]
                            if k not in cand or h["fecha"] > cand[k]["fecha"]:
                                cand[k] = h
                except Exception as e:  # noqa: BLE001
                    ERRORS.append({"fuente": "SEC búsqueda", "serie": f.format(n=n), "motivo": str(e)[:120]})
                time.sleep(0.15)
    return cand


def leer(cik, h, sym):
    txt = texto(http_get(doc_url(cik, h["adsh"], h["file"]), ua=UA_SEC, timeout=120))
    res = {}
    for g, (_, nombres) in GIGANTES.items():
        if sym in (g, *MISMA.get(g, ())):
            continue
        b = mejor(frases_cliente(txt, nombres))
        if b:
            res[g] = [b[0], b[1][:450]]
    return res


def historia(desde_anio=2015):
    """Ra4: enlaces «a fecha» de cada año (10-K presentados ese año), para examinar la hipótesis 1 sin usar información futura.
    Se ejecuta una vez (flujo de prueba) y el resultado se guarda en scripts/datos/red_hist.json."""
    U = {r["sym"]: r for r in ((load("universe.json") or {}).get("filas") or [])}
    cik2sym = mapa_cik(U)
    enl, leidos = [], 0
    for y in range(desde_anio, NOW.year):
        cand = candidatos(cik2sym, f"{y}-01-01", f"{y}-12-31")
        n0 = len(enl)
        for cik, h in cand.items():
            try:
                for g, (p, fr) in leer(cik, h, cik2sym[cik]).items():
                    enl.append([cik2sym[cik], g, p, h["fecha"], fr[:300]])
                leidos += 1
            except Exception as e:  # noqa: BLE001
                ERRORS.append({"fuente": "SEC 10-K", "serie": f"{cik2sym[cik]} {y}", "motivo": str(e)[:100]})
            time.sleep(0.12)
        log(f"{y}: {len(cand)} candidatos · {len(enl) - n0} enlaces")
    os.makedirs(os.path.join(os.path.dirname(os.path.abspath(__file__)), "datos"), exist_ok=True)
    out = {"generado": NOW.isoformat(timespec="seconds"), "enlaces": enl, "leidos": leidos, "errores": len(ERRORS),
           "nota": "Enlaces de cada 10-K desde 2015 con la extracción estricta del Ra3 (fetch_red.frases_cliente)."}
    json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "datos", "red_hist.json"), "w"), ensure_ascii=False)
    log(f"red_hist.json: {len(enl)} enlaces en {leidos} 10-K · {len(ERRORS)} errores")


def examen_contagio(enl, M, bench_de):
    """Ra4 · hipótesis 1 (reglas fijadas antes de mirar). enl: [proveedor, gigante, pct, fecha]; M: precios mensuales (fin de mes);
    bench_de: {proveedor: serie mensual de su índice}. Cada mes t: enlaces activos (10-K presentado antes de empezar t y hace
    menos de 15 meses); señal = gigante en t; resultado = proveedor − su índice en t + 1. Diferencial = suben − bajan."""
    import pandas as pd
    fechas = [pd.Timestamp(e[3]) for e in enl]
    dif, usados, meses = [], set(), []
    for k in range(1, len(M.index) - 1):
        t0, t = M.index[k - 1], M.index[k]
        up, dn = [], []
        for e, f in zip(enl, fechas):
            s, g = e[0], e[1]
            if not (f <= t0 and f > t - pd.DateOffset(months=15)) or s not in M or g not in M or s not in bench_de:
                continue
            sg = M[g].iloc[k] / M[g].iloc[k - 1] - 1
            b = bench_de[s]
            out = (M[s].iloc[k + 1] / M[s].iloc[k] - 1) - (b.iloc[k + 1] / b.iloc[k] - 1)
            if not (math.isfinite(sg) and math.isfinite(out)) or sg == 0:
                continue
            (up if sg > 0 else dn).append(out * 100)
            usados.add((s, g))
        if not up and not dn:
            continue
        v = (np.mean(up) if up else 0) - (np.mean(dn) if dn else 0)
        dif.append(v)
        meses.append(t.strftime("%Y-%m"))
    x = np.array(dif, float)
    n = len(x)
    if n < 2:
        return {"meses": n, "enlaces": len(usados), "aprueba": False}
    m, sd = x.mean(), x.std(ddof=1)
    tt = m / (sd / math.sqrt(n)) if sd > 0 else 0.0
    return {"meses": n, "enlaces": len(usados), "media": round(float(m), 2), "t": round(float(tt), 2), "aciertos": round(float((x > 0).mean() * 100)),
            "desde": meses[0], "hasta": meses[-1], "aprueba": bool(m > 0 and tt >= 2 and n >= 60 and len(usados) >= 10)}


def examen_h1(U):
    """Examen de la hipótesis 1 con los enlaces «a fecha» de scripts/datos/red_hist.json (se genera una vez con --historia)."""
    try:
        H = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "datos", "red_hist.json")))
    except (OSError, ValueError):
        return {"aprueba": False, "motivo": "sin historia de enlaces"}
    from fetch_prob import BENCH, mercado_prob
    from top10 import bench_tickers
    enl = [e for e in H.get("enlaces") or [] if e[0] in U]
    syms = sorted({e[0] for e in enl} | {e[1] for e in enl} | {t for c in BENCH.values() for t, _ in c})
    W = load_weekly(syms)
    bt = bench_tickers(W)
    P = weekly_frame(W, [s for s in syms if s in W])
    P = P.copy()
    P[[c for c in P.columns if c not in bt.values()]] = clean_jumps(P[[c for c in P.columns if c not in bt.values()]])
    M = P.resample("ME").last()
    bench_de = {s: M[bt[mercado_prob(U[s])]] for s in {e[0] for e in enl} if mercado_prob(U[s]) in bt and bt[mercado_prob(U[s])] in M}
    ex = examen_contagio(enl, M, bench_de)
    ex.update({"enlaces_hist": len(enl), "leidos_hist": H.get("leidos"), "generado_hist": H.get("generado"),
               "regla": "Cada mes: comprado en proveedores cuyo gigante cliente subió y vendido en los que bajó (resultado del mes siguiente frente a su índice); enlaces de cada 10-K activos 15 meses. Aprueba si diferencial medio > 0 con t ≥ 2, ≥ 60 meses y ≥ 10 enlaces."})
    log(f"Examen hipótesis 1: {ex.get('meses')} meses · {ex.get('enlaces')} enlaces · diferencial {ex.get('media')} % · t {ex.get('t')} → {'APRUEBA' if ex.get('aprueba') else 'no aprueba'}")
    return ex


def main():
    if not UA_SEC:
        raise SystemExit("falta SEC_UA")
    if "--historia" in sys.argv:
        historia()
        return 0
    U = {r["sym"]: r for r in ((load("universe.json") or {}).get("filas") or [])}
    cik2sym = mapa_cik(U)
    log(f"Universo con CIK: {len(cik2sym)}")
    prev = {}
    try:
        prev = json.loads(http_get(SITE + "data/red.json", ua=UA_SEC, tries=2)).get("cache") or {}
    except Exception as e:  # noqa: BLE001
        log("Sin red.json publicado:", str(e)[:80])
    desde, hasta = (NOW - timedelta(days=MESES * 31)).date().isoformat(), NOW.date().isoformat()
    cand = candidatos(cik2sym, desde, hasta)
    log(f"Candidatos del universo: {len(cand)}")
    cache, nuevos = {}, 0
    for cik, h in sorted(cand.items(), key=lambda x: x[1]["fecha"], reverse=True):
        key = f"{cik}:{h['adsh']}"
        if key in prev:
            cache[key] = prev[key]
            continue
        if nuevos >= MAX_DOCS:
            continue
        try:
            res = leer(cik, h, cik2sym[cik])
            cache[key] = {"sym": cik2sym[cik], "fecha": h["fecha"], "url": doc_url(cik, h["adsh"], h["file"]), "enlaces": res}
            nuevos += 1
        except Exception as e:  # noqa: BLE001
            ERRORS.append({"fuente": "SEC 10-K", "serie": cik2sym[cik], "motivo": str(e)[:120]})
        time.sleep(0.15)
    pendientes = sum(1 for cik, h in cand.items() if f"{cik}:{h['adsh']}" not in cache)
    log(f"10-K leídos ahora: {nuevos} · desde la caché: {len(cache) - nuevos} · pendientes: {pendientes}")
    # red por gigante (último 10-K de cada proveedor)
    ult = {}
    for k, c in cache.items():
        if c["sym"] not in ult or c["fecha"] > ult[c["sym"]]["fecha"]:
            ult[c["sym"]] = c
    red = {g: [] for g in GIGANTES}
    for s, c in ult.items():
        for g, (p, fr) in c["enlaces"].items():
            red[g].append({"sym": s, "nombre": U.get(s, {}).get("nombre"), "pct": p, "fecha": c["fecha"], "url": c["url"], "frase": fr})
    # evolución en bolsa: proveedor frente a su gigante en 26 semanas
    syms = sorted({x["sym"] for L in red.values() for x in L} | set(GIGANTES))
    try:
        W = load_weekly(syms)
        P = clean_jumps(weekly_frame(W, [s for s in syms if s in W]))
        r26 = (P.iloc[-1] / P.iloc[-27] - 1) * 100 if len(P) > 27 else None
    except Exception as e:  # noqa: BLE001
        r26 = None
        ERRORS.append({"fuente": "Yahoo", "serie": "precios", "motivo": str(e)[:120]})
    out_g = []
    for g, L in red.items():
        L.sort(key=lambda x: -x["pct"])
        gr = float(r26[g]) if r26 is not None and g in r26 and fin(r26[g]) else None
        for x in L:
            v = float(r26[x["sym"]]) if r26 is not None and x["sym"] in r26 and fin(r26[x["sym"]]) else None
            x["r26"] = round(v, 1) if v is not None else None
            x["r26_vs"] = round(v - gr, 1) if v is not None and gr is not None else None
        out_g.append({"sym": g, "nombre": GIGANTES[g][0], "r26": round(gr, 1) if gr is not None else None, "proveedores": L,
                      "n": len(L), "n_alta": sum(1 for x in L if x["pct"] >= 25)})
        log(f"{g}: {len(L)} proveedores · " + ", ".join(f"{x['sym']} {x['pct']:g} %" for x in L[:8]))
    examen = examen_h1(U)
    sin = sum(1 for c in ult.values() if not c["enlaces"])
    res = {"generado": NOW.isoformat(timespec="seconds"), "errores": ERRORS, "gigantes": out_g,
           "examen": examen, "n_candidatos": len(cand), "n_leidos": len(ult), "n_sin_enlace": sin, "pendientes": pendientes, "desde": desde,
           "fuente": "SEC EDGAR: búsqueda de texto completo en 10-K y texto del 10-K más reciente de cada proveedor del universo",
           "cache": cache}
    json.dump(res, open(os.path.join(DATA, "red.json"), "w"), ensure_ascii=False, separators=(",", ":"))
    log(f"red.json escrito · {sum(len(x['proveedores']) for x in out_g)} enlaces · {len(ERRORS)} errores")
    return 0


if __name__ == "__main__":
    sys.exit(main())
