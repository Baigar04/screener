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


def respectivamente(fr, nombres):
    """«Apple and Qualcomm accounted for 29.8% and 11.1% of our net sales, respectively» → % del gigante por su posición
    en la lista. None si la lista no cuadra."""
    v = re.search(r"\b(accounted for|represented|comprised|were|was)\b", fr)
    if not v:
        return None
    antes, tras = fr[:v.start()], fr[v.end():]
    tras = tras[:tras.lower().find("respectively")] if "respectively" in tras.lower() else tras
    pcts = [float(x) for x in re.findall(r"(\d{1,3}(?:\.\d+)?)\s?(?:%|percent)", tras)]
    # lista de clientes: la última enumeración antes del verbo («…, Target, Walmart, Ulta Beauty and Amazon»)
    seg = re.split(r"[:;]|\bcustomers?\b|\bincluding\b", antes)[-1]
    items = [x.strip(" ,") for x in re.split(r",|\band\b", seg) if x.strip(" ,")]
    pat0 = re.compile(r"\b(" + "|".join(re.escape(n) for n in nombres) + r")\b")
    if pcts and sum(1 for it in items if pat0.search(it)) == 1 and len(re.findall(r"\b[A-Z][a-z]+\b", " ".join(items))) <= 3 and len(items) == 1:
        return pcts[0]     # un solo cliente con varios ejercicios («24 %, 19 % y 15 % en 2025, 2024 y 2023, respectively»)
    if len(items) < 2 or len(items) != len(pcts):
        return None
    pat = re.compile(r"\b(" + "|".join(re.escape(n) for n in nombres) + r")\b")
    idx = [i for i, it in enumerate(items) if pat.search(it)]
    return pcts[idx[0]] if len(idx) == 1 else None


def frases_cliente(txt, nombres):
    """Devuelve [(pct, frase)] para frases con el nombre del gigante, un % y una palabra de ventas, sin cuentas a cobrar.
    pct = primer porcentaje después del nombre."""
    out = []
    pat = re.compile(r"\b(" + "|".join(re.escape(n) for n in nombres) + r")\b")
    for m in pat.finditer(txt):
        # frase: del último punto antes del nombre al siguiente punto (o 450 caracteres)
        a = max(txt.rfind(". ", max(0, m.start() - 300), m.start()) + 2, m.start() - 300, 0)
        b_pt = txt.find(". ", m.end())
        b = min(b_pt if b_pt > 0 else len(txt), m.end() + 300)
        fr = txt[a:b + 1].strip()
        if len(fr) > 450 or "receivable" in fr.lower() or not VENTAS.search(fr):
            continue
        tras = txt[m.end():b + 1]
        p = re.search(r"(\d{1,3}(?:\.\d+)?)\s?(?:%|percent)", tras)
        if not p:
            continue
        # corrección de extracción (1-dic, tras la primera prueba): si entre el nombre y el % aparece otro cliente o una palabra
        # de suma («Costco, Amazon and Walmart together accounted for 74 %»), el % no es solo de este gigante → fuera
        entre = tras[:p.start()]
        antes = txt[max(a, m.start() - 80):m.start()]
        if "respectively" in fr.lower():
            v = respectivamente(fr, nombres)
            if v is not None and 10 <= v <= 100:
                out.append((v, fr))
            continue
        if (re.search(r"\b(combined|collectively|together|aggregate|in total|each)\b", entre + " " + antes, re.I)
                or re.search(r"(,|\band\b|\bor\b)\s+[A-Z][\w&.-]+", entre)
                or re.search(r"[A-Z][\w&.-]+\s*(,|\band\b)\s*$", antes)):
            continue
        v = float(p.group(1))
        if 10 <= v <= 100:
            out.append((v, fr))
    return out


def mejor(fr):
    """Si el 10-K menciona varias veces al cliente, se queda con la frase de mayor porcentaje (la de la nota de concentración)."""
    return max(fr, key=lambda x: x[0]) if fr else None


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


def main():
    if not UA_SEC:
        raise SystemExit("falta SEC_UA")
    U = {r["sym"]: r for r in ((load("universe.json") or {}).get("filas") or [])}
    tick = json.loads(http_get("https://www.sec.gov/files/company_tickers.json", ua=UA_SEC))
    cik2sym = {}
    for v in tick.values():
        t = str(v["ticker"]).upper().replace("-", ".")
        for cand in (t, t.replace(".", "-")):
            if cand in U:
                cik2sym[int(v["cik_str"])] = cand
    log(f"Universo con CIK: {len(cik2sym)}")
    prev = {}
    try:
        prev = json.loads(http_get(SITE + "data/red.json", ua=UA_SEC, tries=2)).get("cache") or {}
    except Exception as e:  # noqa: BLE001
        log("Sin red.json publicado:", str(e)[:80])
    desde, hasta = (NOW - timedelta(days=MESES * 31)).date().isoformat(), NOW.date().isoformat()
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
            txt = texto(http_get(doc_url(cik, h["adsh"], h["file"]), ua=UA_SEC, timeout=120))
            res = {}
            for g, (_, nombres) in GIGANTES.items():
                if cik2sym[cik] in (g, *MISMA.get(g, ())):
                    continue
                b = mejor(frases_cliente(txt, nombres))
                if b:
                    res[g] = [b[0], b[1][:450]]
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
    sin = sum(1 for c in ult.values() if not c["enlaces"])
    res = {"generado": NOW.isoformat(timespec="seconds"), "errores": ERRORS, "gigantes": out_g,
           "n_candidatos": len(cand), "n_leidos": len(ult), "n_sin_enlace": sin, "pendientes": pendientes, "desde": desde,
           "fuente": "SEC EDGAR: búsqueda de texto completo en 10-K y texto del 10-K más reciente de cada proveedor del universo",
           "cache": cache}
    json.dump(res, open(os.path.join(DATA, "red.json"), "w"), ensure_ascii=False, separators=(",", ":"))
    log(f"red.json escrito · {sum(len(x['proveedores']) for x in out_g)} enlaces · {len(ERRORS)} errores")
    return 0


if __name__ == "__main__":
    sys.exit(main())
