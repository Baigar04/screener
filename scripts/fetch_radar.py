"""Ra1 · Radar de modas: atención por tema (Wikipedia, GDELT, Google Trends si responde), cesta de valores frente al ACWI,
crecimiento de ventas, fase del ciclo, semáforo fundamento/especulación y las 7 grandes como origen (menciones en sus informes
a la SEC e inversión trimestral).

Reglas fijadas el 29-nov-2026 antes de descargar ningún dato (documento del proyecto «claude/radar-ra1-reglas.md»).
Solo contexto: no entra en nota, valoración, etiqueta del Informe ni listas (decisión de Borja, 28-nov).
Salida: data/radar.json.
"""
import json
import math
import os
import re
import sys
import time
import urllib.parse
from datetime import date, datetime, timedelta, timezone

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetch_prob import clean_jumps, load_weekly, weekly_frame  # noqa: E402
from fetch_risk import CAPEX_TAGS, UA_SEC, facts_dur, http_get  # noqa: E402

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
NOW = datetime.now(timezone.utc)
ERRORS = []
UA = "ScreenerPersonal/1.0 (investigacion personal; contacto via GitHub Baigar04/screener)"
DESDE = "2016-01-01"
SITE = os.environ.get("SITE_URL", "https://baigar04.github.io/screener/")
EX_OPS, EX_MESES = [], []
PUB = {}              # radar.json publicado (cachés de Wikipedia y GDELT)
GD_MAX = 6            # temas de GDELT por actualización
GD_SEG = 420          # tope de tiempo para GDELT (s)
VENTANA = 156          # semanas de historia para el percentil del nivel
PASO_T = 13            # semanas para la tendencia
FASES = ["Euforia", "Agotamiento", "Aceleración", "Incipiente", "Reposo"]

TEMAS = [
    ("robotica", "Robótica", ["Robotics", "Humanoid_robot", "Industrial_robot"], '(robotics OR "humanoid robot" OR "industrial robot")',
     r"\brobot\w*|humanoid", ["ISRG", "ROK", "TER", "SYM", "CGNX", "ZBRA", "6954.T", "6506.T", "6861.T", "6273.T", "ABBN.SW", "KGX.DE"]),
    ("ia", "IA generativa y semiconductores", ["Generative_artificial_intelligence", "Large_language_model", "Nvidia"],
     '("generative AI" OR "large language model" OR chatbot)', r"artificial intelligence|\bai\b|generative|large language model|\bllms?\b",
     ["NVDA", "AMD", "AVGO", "TSM", "2330.TW", "ASML.AS", "ASML", "MU", "000660.KS", "MRVL", "ARM", "ANET"]),
    ("datacenter", "Centros de datos y energía para la IA", ["Data_center", "Hyperscale_computing"], '("data center" OR "data centre" OR datacenter)',
     r"data cent(?:er|re)s?|datacenters?", ["VRT", "ETN", "EQIX", "DLR", "SMCI", "VST", "CEG", "PWR", "NRG", "TLN"]),
    ("nuclear", "Nuclear y uranio", ["Nuclear_power", "Small_modular_reactor", "Uranium"], '("nuclear power" OR "small modular reactor" OR uranium)',
     r"nuclear|uranium|small modular reactor", ["CCJ", "BWXT", "OKLO", "SMR", "LEU", "NXE", "UEC", "CEG"]),
    ("cuantica", "Computación cuántica", ["Quantum_computing"], '"quantum computing"', r"quantum",
     ["IONQ", "RGTI", "QBTS", "QUBT", "IBM", "HON"]),
    ("defensa", "Defensa y rearme", ["Arms_industry", "NATO"], '(rearmament OR "defence spending" OR "defense spending" OR "arms industry")',
     r"defen[cs]e|military|national security", ["RHM.DE", "LDO.MI", "BA.L", "SAAB-B.ST", "HO.PA", "AM.PA", "IDR.MC", "HAG.DE", "R3NK.DE", "KOG.OL", "LMT", "NOC", "GD", "RTX"]),
    ("ciber", "Ciberseguridad", ["Computer_security", "Ransomware"], '(cybersecurity OR ransomware OR cyberattack)', r"cyber\w*|ransomware",
     ["CRWD", "PANW", "FTNT", "ZS", "S", "OKTA", "NET", "CHKP", "CYBR"]),
    ("glp1", "Obesidad (GLP-1)", ["Semaglutide", "Tirzepatide", "Anti-obesity_medication"], '(semaglutide OR tirzepatide OR Ozempic OR Wegovy OR Zepbound)',
     r"glp-1|obesity|semaglutide|tirzepatide", ["LLY", "NVO", "NOVO-B.CO", "VKTX", "ZEAL.CO", "HIMS"]),
    ("espacio", "Espacio", ["SpaceX", "Starlink", "Commercial_spaceflight"], '(SpaceX OR Starlink OR "commercial spaceflight" OR "satellite launch")',
     r"satellites?|spaceflight|launch vehicle|starlink|\borbit", ["RKLB", "ASTS", "LUNR", "PL", "IRDM", "VSAT"]),
    ("solar", "Energía solar y renovable", ["Solar_power", "Renewable_energy"], '("solar power" OR "renewable energy" OR "wind power")', r"\bsolar\b|renewable",
     ["FSLR", "ENPH", "SEDG", "NXT", "VWS.CO", "ORSTED.CO", "RUN"]),
    ("ev", "Vehículo eléctrico y baterías", ["Electric_vehicle", "Lithium-ion_battery"], '("electric vehicle" OR "EV battery" OR "lithium battery")',
     r"electric vehicles?|\bbatter(?:y|ies)\b|lithium", ["TSLA", "RIVN", "LCID", "373220.KS", "006400.KS", "ALB", "SQM", "1211.HK"]),
    ("cripto", "Criptoactivos", ["Bitcoin", "Stablecoin"], '(bitcoin OR stablecoin OR cryptocurrency)', r"bitcoin|crypto\w*|digital assets?|stablecoins?|blockchain",
     ["COIN", "MSTR", "MARA", "RIOT", "HOOD", "CLSK"]),
    ("lujo", "Lujo", ["Luxury_goods"], '("luxury goods" OR "luxury brands" OR LVMH)', r"luxury",
     ["MC.PA", "RMS.PA", "KER.PA", "CFR.SW", "MONC.MI", "RACE", "CDI.PA"]),
    ("crispr", "Edición genética", ["CRISPR_gene_editing"], '(CRISPR OR "gene editing")', r"crispr|gene editing",
     ["CRSP", "NTLA", "BEAM", "VRTX", "EDIT"]),
]
# Término de Google Trends por tema (fijado el 29-nov al confirmar que la sonda responde; antes de ver ninguna serie de Trends)
TRENDS = {"robotica": "robotics", "ia": "generative AI", "datacenter": "data center", "nuclear": "nuclear power", "cuantica": "quantum computing",
          "defensa": "defense spending", "ciber": "cybersecurity", "glp1": "Ozempic", "espacio": "SpaceX", "solar": "solar power",
          "ev": "electric vehicle", "cripto": "bitcoin", "lujo": "luxury", "crispr": "CRISPR"}
GRANDES = {"AAPL": 320193, "MSFT": 789019, "GOOGL": 1652044, "AMZN": 1018724, "META": 1326801, "NVDA": 1045810, "TSLA": 1318605}


def log(*a):
    print(*a, flush=True)


def load(name, default=None):
    try:
        return json.load(open(os.path.join(DATA, name)))
    except (OSError, ValueError):
        return default


def fin(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def r2(x, d=1):
    return round(float(x), d) if fin(x) else None


def semanal(diario):
    """{fecha: valor} diario → serie semanal (viernes) con la suma de la semana; semanas incompletas fuera."""
    if not diario:
        return pd.Series(dtype=float)
    s = pd.Series(diario, dtype=float)
    s.index = pd.to_datetime(s.index)
    s = s.sort_index()
    w = s.resample("W-FRI").agg(["sum", "count"])
    return w["sum"][w["count"] >= 6]


# ---------------------------------------------------------------- fuentes de atención
def wiki_total():
    """Visitas diarias totales de usuarios a la Wikipedia en inglés: la atención de cada tema se mide como cuota de ese total
    (las visitas a Wikipedia caen en general desde 2023 y, sin normalizar, todos los temas parecen perder atención)."""
    fin_ = (NOW.date() - timedelta(days=1)).strftime("%Y%m%d")
    j = json.loads(http_get("https://wikimedia.org/api/rest_v1/metrics/pageviews/aggregate/en.wikipedia/all-access/user/daily/"
                            f"2016010100/{fin_}00", ua=UA))
    return {f"{x['timestamp'][:4]}-{x['timestamp'][4:6]}-{x['timestamp'][6:8]}": x["views"] for x in j.get("items", [])}


def sin_picos(s):
    """Limpieza de datos (no es una regla del modelo): una semana más de 5 veces por encima de su mediana de 26 semanas se
    considera tráfico automático o error y se lleva a ese límite."""
    if s.empty:
        return s
    med = s.rolling(26, min_periods=8).median().shift(1)
    lim = med * 5
    return s.where(~(s > lim), lim)


def wiki(articulo):
    fin_ = (NOW.date() - timedelta(days=1)).strftime("%Y%m%d")
    url = ("https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/"
           f"{urllib.parse.quote(articulo, safe='')}/daily/20160101/{fin_}")
    j = json.loads(http_get(url, ua=UA))
    return {f"{x['timestamp'][:4]}-{x['timestamp'][4:6]}-{x['timestamp'][6:8]}": x["views"] for x in j.get("items", [])}


def gdelt(consulta):
    q = urllib.parse.quote(consulta + " sourcelang:english")
    url = (f"https://api.gdeltproject.org/api/v2/doc/doc?query={q}&mode=timelinevolraw&format=json"
           f"&startdatetime=20170101000000&enddatetime={NOW.strftime('%Y%m%d')}000000")
    last = None
    for i in range(2):   # GDELT limita a una consulta cada 5 s y responde 429 a ráfagas
        try:
            j = json.loads(http_get(url, ua=UA, timeout=90, tries=1))
            break
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(30)
    else:
        raise RuntimeError(str(last))
    out = {}
    for ser in j.get("timeline", []):
        for x in ser.get("data", []):
            d = x.get("date", "")
            out[f"{d[:4]}-{d[4:6]}-{d[6:8]}"] = out.get(f"{d[:4]}-{d[4:6]}-{d[6:8]}", 0) + (x.get("value") or 0)
        break
    return out


def wiki_con_reintento(articulo):
    last = None
    for i in range(3):
        try:
            return wiki(articulo)
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(20 * (i + 1))   # Wikimedia también responde 429 a veces desde GitHub
    raise RuntimeError(f"{articulo}: {str(last)[:100]}")


def gdelt_rotacion():
    """GDELT limita las consultas por IP y las máquinas de GitHub son compartidas: cada actualización pide como mucho
    GD_MAX temas (los de dato más antiguo), con un tope de tiempo, y reutiliza para el resto la serie publicada."""
    prev = PUB.get("cache_gdelt") or {}
    orden = sorted([t[0] for t in TEMAS], key=lambda k: (prev.get(k) or {}).get("fecha", ""))
    cache, t0, n = dict(prev), time.time(), 0
    for tid in orden:
        if n >= GD_MAX or time.time() - t0 > GD_SEG:
            break
        consulta = next(t[3] for t in TEMAS if t[0] == tid)
        try:
            w = semanal(gdelt(consulta))
            cache[tid] = {"fecha": NOW.date().isoformat(), "desde": w.index[0].date().isoformat(), "v": [int(x) for x in w.values]}
            n += 1
        except Exception as e:  # noqa: BLE001
            ERRORS.append({"fuente": "GDELT", "serie": tid, "motivo": str(e)[:150] + (" (se usa la serie publicada)" if tid in prev else "")})
        time.sleep(10)
    log(f"GDELT: {n} temas actualizados en {time.time() - t0:.0f} s; resto desde la serie publicada")
    out = {}
    for k, c in cache.items():
        idx = pd.date_range(c["desde"], periods=len(c["v"]), freq="W-FRI")
        out[k] = pd.Series(c["v"], index=idx, dtype=float)
    return out, cache


def trends(termino):
    from pytrends.request import TrendReq
    t = TrendReq(hl="en-US", tz=0, timeout=(10, 30))
    t.build_payload([termino], timeframe="today 5-y")
    df = t.interest_over_time()
    if df.empty:
        raise RuntimeError("respuesta vacía")
    s = df[termino].astype(float)
    s.index = pd.to_datetime(s.index) + pd.Timedelta(days=5)    # semana de domingo a sábado → viernes de esa semana
    return s.resample("W-FRI").last().dropna()


def trends_disponible():
    """Probado el 29-nov desde GitHub: responde a la primera consulta y bloquea las siguientes (429; 1 de 14 temas). No se usa."""
    return False, "bloquea las peticiones automáticas desde servidores: en la prueba del 29-nov respondió 1 de 14 consultas (código 429)"


def _trends_sonda():
    try:
        from pytrends.request import TrendReq  # noqa: F401
    except ImportError:
        return False, "la librería no está instalada en la actualización automática"
    try:
        from pytrends.request import TrendReq
        t = TrendReq(hl="en-US", tz=0, timeout=(10, 30))
        t.build_payload(["robotics"], timeframe="today 5-y")
        df = t.interest_over_time()
        return (not df.empty), ("responde" if not df.empty else "respuesta vacía")
    except Exception as e:  # noqa: BLE001
        return False, f"no responde desde GitHub ({str(e)[:80]})"


# ---------------------------------------------------------------- medidas (piezas puras, con tests)
def nivel_tendencia(s):
    """s: serie semanal de una fuente. Devuelve dos series: nivel (percentil 0-100 de la media de 4 semanas dentro de las
    156 semanas anteriores) y tendencia (% de cambio de la media de 4 semanas frente a la de hace 13)."""
    m4 = s.rolling(4, min_periods=4).mean()
    nivel = pd.Series(np.nan, index=s.index)
    v = m4.values
    for i in range(len(v)):
        if i < VENTANA or not np.isfinite(v[i]):
            continue
        h = v[i - VENTANA:i]
        h = h[np.isfinite(h)]
        if len(h) >= VENTANA * 0.8:
            nivel.iloc[i] = (h < v[i]).mean() * 100 + (h == v[i]).mean() * 50
    tend = (m4 / m4.shift(PASO_T) - 1) * 100
    tend[(m4.shift(PASO_T) <= 0)] = np.nan
    return nivel, tend


def fase_de(nivel, tend, r26, euforia_previa):
    if not (fin(nivel) and fin(tend) and fin(r26)):
        return None
    if nivel >= 90 and r26 >= 25:
        return "Euforia"
    if (nivel >= 70 and tend <= -25) or (r26 <= -15 and euforia_previa):
        return "Agotamiento"
    if tend >= 25 and r26 >= 10:
        return "Aceleración"
    if tend >= 25 and r26 < 10 and nivel < 90:
        return "Incipiente"
    return "Reposo"


def semaforo(g, r52):
    if not (fin(g) and fin(r52)):
        return None
    if r52 > g + 40 or (g < 0 and r52 > 20):
        return "Rojo"
    if r52 > g + 10:
        return "Ámbar"
    return "Verde"


def menciones(texto, patron):
    t = re.sub(r"<[^>]+>", " ", texto)
    t = re.sub(r"&[a-z#0-9]+;", " ", t).lower()
    palabras = len(re.findall(r"[a-z]{2,}", t))
    n = len(re.findall(patron, t))
    return (n / palabras * 1e4) if palabras > 2000 else None


def fases_serie(N, T, r26):
    fases, eu = [], []
    for i in range(len(N)):
        prev = any(x == "Euforia" for x in eu[-26:])
        f = fase_de(N.iloc[i], T.iloc[i], r26.iloc[i], prev)
        fases.append(f)
        eu.append(f)
    return fases


def operaciones(fases, B, A, maxsem=52):
    """Ra4 · hipótesis 2 (reglas fijadas antes de mirar): entrada la semana siguiente a pasar a «incipiente»; salida la semana
    siguiente a pasar a «euforia» o «agotamiento», o a las 52 semanas. Una posición a la vez. Devuelve [(i_entrada, i_salida, exceso %)]
    con exceso = rentabilidad de la cesta − la del ACWI; las abiertas al final quedan fuera."""
    ops, i, n = [], 1, len(fases)
    while i < n - 1:
        if fases[i] == "Incipiente" and fases[i - 1] != "Incipiente":
            e = i + 1
            j = e
            while j < n - 1 and j - e < maxsem and fases[j] not in ("Euforia", "Agotamiento"):
                j += 1
            if fases[j] in ("Euforia", "Agotamiento"):
                j = min(j + 1, n - 1)
            elif j - e < maxsem:
                break   # abierta al final de la historia
            b0, b1, a0, a1 = B.iloc[e], B.iloc[j], A.iloc[e], A.iloc[j]
            if all(fin(x) and x > 0 for x in (b0, b1, a0, a1)):
                ops.append((e, j, ((b1 / b0) - (a1 / a0)) * 100))
            i = j
        i += 1
    return ops


def examen_ops(ops, meses_hist):
    x = np.array([o[2] for o in ops], float)
    n = len(x)
    if n < 2:
        return {"n": n, "aprueba": False, "meses": round(meses_hist), "motivo": "menos de 2 operaciones"}
    m, sd = x.mean(), x.std(ddof=1)
    t = m / (sd / math.sqrt(n)) if sd > 0 else 0.0
    return {"n": n, "media": r2(m), "t": r2(t, 2), "aciertos": r2(100 * (x > 0).mean(), 0), "meses": round(meses_hist),
            "aprueba": bool(m > 0 and t >= 2 and n >= 10 and meses_hist >= 60)}


# ---------------------------------------------------------------- las 7 grandes
def informes(cik):
    j = json.loads(http_get(f"https://data.sec.gov/submissions/CIK{cik:010d}.json", ua=UA_SEC))
    r = j["filings"]["recent"]
    fil = [(r["form"][i], r["filingDate"][i], r["accessionNumber"][i], r["primaryDocument"][i]) for i in range(len(r["form"]))
           if r["form"][i] in ("10-Q", "10-K")]
    fil.sort(key=lambda x: x[1], reverse=True)
    if not fil:
        return None, None
    ult = fil[0]
    d0 = date.fromisoformat(ult[1])
    prev = next((f for f in fil[1:] if f[0] == ult[0] and 330 <= (d0 - date.fromisoformat(f[1])).days <= 400), None)
    return ult, prev


def doc(cik, f):
    return http_get(f"https://www.sec.gov/Archives/edgar/data/{cik}/{f[2].replace('-', '')}/{f[3]}", ua=UA_SEC, timeout=120)


def grandes():
    if not UA_SEC:
        raise RuntimeError("falta SEC_UA")
    emp, men = [], {t[0]: {} for t in TEMAS}
    for sym, cik in GRANDES.items():
        try:
            ult, prev = informes(cik)
            time.sleep(0.3)
            if not ult or not prev:
                raise RuntimeError("sin informe comparable de hace un año")
            a, b = doc(cik, ult), doc(cik, prev)
            for t in TEMAS:
                men[t[0]][sym] = [r2(menciones(a, t[4]), 2), r2(menciones(b, t[4]), 2)]
            f = json.loads(http_get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik:010d}.json", ua=UA_SEC)).get("facts", {})
            cap = facts_dur(f, CAPEX_TAGS)
            ks = sorted(cap)
            c12 = sum(cap[k] for k in ks[-4:]) / 1e9 if len(ks) >= 4 else None
            c12p = sum(cap[k] for k in ks[-8:-4]) / 1e9 if len(ks) >= 8 else None
            emp.append({"sym": sym, "form": ult[0], "fecha": ult[1], "fecha_prev": prev[1], "capex12": r2(c12),
                        "g_capex": r2((c12 / c12p - 1) * 100) if c12 and c12p else None, "trimestre": ks[-1] if ks else None})
            time.sleep(0.3)
        except Exception as e:  # noqa: BLE001
            ERRORS.append({"fuente": "SEC", "serie": sym, "motivo": "7 grandes: " + str(e)[:150]})
    return {"empresas": emp, "menciones": men,
            "fuente": "SEC EDGAR: documento principal del último 10-Q o 10-K y del mismo formulario un año antes; capex de XBRL companyfacts."}


# ---------------------------------------------------------------- cálculo
def main():
    U = {r["sym"]: r for r in ((load("universe.json") or {}).get("filas") or [])}
    tr_ok, tr_motivo = trends_disponible()
    log("Google Trends:", tr_motivo)
    try:
        TOT = semanal(wiki_total())
    except Exception as e:  # noqa: BLE001
        TOT = None
        ERRORS.append({"fuente": "Wikipedia", "serie": "total", "motivo": "sin total para normalizar: " + str(e)[:120]})
    cestas = {t[0]: [s for s in t[5] if s in U] for t in TEMAS}
    W = load_weekly(sorted({s for c in cestas.values() for s in c} | {"ACWI"}))
    REF = "ACWI"
    if not W.get("ACWI"):
        for _ in range(3):   # Yahoo limita a ráfagas (429): reintento antes de recurrir a la referencia de respaldo
            time.sleep(20)
            W.update(load_weekly(["ACWI"]) if "ACWI" not in W else {})
            if W.get("ACWI"):
                break
    if not W.get("ACWI"):
        REF = next((t for t in ("URTH", "SPY") if W.get(t)), None)
        ERRORS.append({"fuente": "Yahoo", "serie": "ACWI", "motivo": f"sin precios del ACWI; referencia de respaldo: {REF}"})
        if not REF:
            raise RuntimeError("sin precios del ACWI ni de respaldo")
    acwi = weekly_frame(W, [REF])[REF]
    out_t, fuentes = [], {"wiki": 0, "gdelt": 0, "trends": 0}
    try:
        PUB.update(json.loads(http_get(SITE + "data/radar.json", ua=UA, tries=2)))
    except Exception as e:  # noqa: BLE001
        log("Sin radar.json publicado:", str(e)[:80])
    GD, cache_gd = gdelt_rotacion()
    cache_wk = dict(PUB.get("cache_wiki") or {})
    for tid, nombre, arts, consulta, patron, cands in TEMAS:
        ser = {}
        try:
            tot = {}
            for a in arts:
                for k, v in wiki_con_reintento(a).items():
                    tot[k] = tot.get(k, 0) + v
                time.sleep(0.3)
            w = semanal(tot)
            if TOT is None:
                raise RuntimeError("sin total de Wikipedia para normalizar")
            ws = (w / TOT.reindex(w.index) * 1e6).dropna()
            cache_wk[tid] = {"fecha": NOW.date().isoformat(), "desde": ws.index[0].date().isoformat(), "v": [round(float(x), 3) for x in ws.values]}
            ser["wiki"] = sin_picos(ws)
            fuentes["wiki"] += 1
        except Exception as e:  # noqa: BLE001
            c = cache_wk.get(tid)
            ERRORS.append({"fuente": "Wikipedia", "serie": tid, "motivo": str(e)[:150] + (f" (se usa la serie publicada del {c['fecha']})" if c else "")})
            if c:
                ser["wiki"] = sin_picos(pd.Series(c["v"], index=pd.date_range(c["desde"], periods=len(c["v"]), freq="W-FRI"), dtype=float))
                fuentes["wiki"] += 1
        if tid in GD and len(GD[tid]):
            ser["gdelt"] = sin_picos(GD[tid])
            fuentes["gdelt"] += 1
        nt = {k: nivel_tendencia(s) for k, s in ser.items() if len(s) > VENTANA + 10}
        idx = acwi.index
        if nt:
            N = pd.concat([v[0].reindex(idx, method="ffill", limit=1) for v in nt.values()], axis=1).mean(axis=1)
            T = pd.concat([v[1].reindex(idx, method="ffill", limit=1) for v in nt.values()], axis=1).mean(axis=1)
        else:
            N = T = pd.Series(np.nan, index=idx)
        cesta = [s for s in cestas[tid] if s in W]
        P = clean_jumps(weekly_frame(W, cesta)).reindex(idx).ffill(limit=2) if cesta else pd.DataFrame(index=idx)
        rets = P.pct_change(fill_method=None)
        bret = rets.mean(axis=1, skipna=True).where(rets.notna().sum(axis=1) >= 4)
        B = (1 + bret.fillna(0)).cumprod()
        A = acwi.reindex(idx).ffill(limit=2)
        r26 = ((B / B.shift(26)) - (A / A.shift(26))) * 100
        r52 = ((B / B.shift(52)) - (A / A.shift(52))) * 100
        r26[bret.rolling(26).count() < 20] = np.nan
        fases = fases_serie(N, T, r26)
        # Ra4 · examen de la hipótesis 2 con fases solo de Wikipedia (historia completa y homogénea)
        if "wiki" in nt:
            fw = fases_serie(nt["wiki"][0].reindex(idx, method="ffill", limit=1), nt["wiki"][1].reindex(idx, method="ffill", limit=1), r26)
            for e_, j_, x_ in operaciones(fw, B, A):
                EX_OPS.append([tid, idx[e_].date().isoformat(), idx[j_].date().isoformat(), r2(x_)])
            EX_MESES.append(sum(1 for f in fw if f) / 4.345)
        g = [U[s].get("crec_ventas") for s in cestas[tid] if fin(U[s].get("crec_ventas"))]
        gmed = float(np.median(g)) if len(g) >= 4 else None
        i = len(idx) - 1
        while i > 0 and fases[i] is None:
            i -= 1
        ult = {"fecha": idx[i].date().isoformat(), "nivel": r2(N.iloc[i], 0), "tendencia": r2(T.iloc[i], 0), "r26": r2(r26.iloc[i]),
               "r52": r2(r52.iloc[-1]), "fase": fases[i]}
        h0 = max(0, len(idx) - 156)
        raw = {k: [r2(x, 2) for x in s.reindex(idx[h0:]).values] for k, s in ser.items()}
        serie = {"fechas": [d.date().isoformat() for d in idx[h0:]], "nivel": [r2(x, 0) for x in N.iloc[h0:]], "fuentes": raw,
                 "cesta": [r2((B.iloc[k] / B.iloc[h0] / (A.iloc[k] / A.iloc[h0]) - 1) * 100) if fin(A.iloc[h0]) and B.iloc[h0] > 0 else None for k in range(h0, len(idx))]}
        hist = [[idx[k].date().isoformat(), fases[k]] for k in range(len(idx)) if fases[k] and (k == 0 or fases[k] != fases[k - 1])]
        out_t.append({"id": tid, "nombre": nombre, "articulos": arts, "consulta": consulta, "palabras": patron, "candidatos": cands,
                      "cesta": cesta, "n_cesta": len(cesta), "g_ventas": r2(gmed), "n_ventas": len(g), "fuentes": sorted(nt),
                      **ult, "semaforo": semaforo(gmed, ult["r52"]) if len(cesta) >= 4 else None,
                      "serie": serie, "cambios_fase": hist[-40:]})
        log(f"{nombre}: cesta {len(cesta)} · fuentes {sorted(nt)} · fase {ult['fase']} · nivel {ult['nivel']} · tendencia {ult['tendencia']} % · "
            f"cesta 26 s {ult['r26']} % · ventas {r2(gmed)} % · semáforo {out_t[-1]['semaforo']}")
    try:
        G = grandes()
    except Exception as e:  # noqa: BLE001
        ERRORS.append({"fuente": "SEC", "serie": "7 grandes", "motivo": str(e)[:150]})
        G = None
    ex = examen_ops([(0, 0, o[3]) for o in EX_OPS], max(EX_MESES) if EX_MESES else 0)
    ex.update({"operaciones": EX_OPS, "regla": "Entrada la semana siguiente a pasar a incipiente; salida la semana siguiente a euforia o agotamiento, o a las 52 semanas; cesta frente al ACWI; fases solo con Wikipedia. Aprueba si exceso medio > 0 con t ≥ 2, ≥ 10 operaciones y ≥ 60 meses."})
    log(f"Examen hipótesis 2: {ex.get('n')} operaciones · exceso medio {ex.get('media')} % · t {ex.get('t')} · {ex.get('meses')} meses → {'APRUEBA' if ex.get('aprueba') else 'no aprueba'}")
    res = {"generado": NOW.isoformat(timespec="seconds"), "errores": ERRORS, "temas": out_t, "grandes": G, "examen": ex,
           "fuentes": {"wikipedia": {"temas": fuentes["wiki"], "fuente": "Wikimedia REST API, visitas de usuarios (en.wikipedia)", "desde": DESDE},
                       "gdelt": {"temas": fuentes["gdelt"], "fuente": "GDELT DOC 2.0, volumen de artículos en inglés", "desde": "2017-01-01"},
                       "trends": {"ok": tr_ok, "motivo": tr_motivo, "temas": fuentes["trends"], "fuente": "Google Trends (pytrends), interés semanal 0-100 a 5 años"}},
           "limpieza": "Wikipedia como cuota de las visitas totales (por millón); semanas más de 5 veces por encima de su mediana de 26 semanas se llevan a ese límite (tráfico automático).",
           "precios": "Yahoo Finance semanal con dividendos; cesta con igual peso frente al MSCI ACWI (ACWI)." if REF == "ACWI" else
                       f"Yahoo Finance semanal con dividendos; cesta con igual peso frente a {REF} (el ACWI no respondió en esta actualización).",
           "referencia": REF,
           "cache_gdelt": cache_gd, "cache_wiki": cache_wk}
    json.dump(res, open(os.path.join(DATA, "radar.json"), "w"), ensure_ascii=False, separators=(",", ":"))
    for e in ERRORS:
        log(f"  incidencia · {e['fuente']} · {e['serie']} · {e['motivo']}")
    log(f"radar.json escrito · {len(out_t)} temas · {len(ERRORS)} errores")
    return 0


if __name__ == "__main__":
    sys.exit(main())
