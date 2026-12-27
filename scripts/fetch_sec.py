"""Fundamentales «a fecha» de EE. UU. desde la SEC (EDGAR, XBRL companyfacts) para el laboratorio.

Por cada empresa guarda, ejercicio a ejercicio, las cifras del 10-K ORIGINAL con su fecha real de presentación
(sin reexpresiones posteriores): así el laboratorio solo usa lo que se sabía en cada fecha.

Salida: data/sec_cache.json  {"generado", "n", "sim": {SYM: {"cik", "act", "v",
    "fy": [[fin, presentado, ventas, bn, ebit, patrimonio, deuda, cfo, capex, acciones, activos, bruto, activo_corriente, pasivo_corriente], ...],
    "q":  [[fin, presentado, ventas_3m, bn_3m, ebit_3m, bruto_3m, activos, patrimonio, bpa_diluido_3m, periodo, forma, cfo_ytd], ...]}}}
    (trimestres: 10-Q y 4.º trimestre deducido del 10-K; periodo = "FY2027Q1" con el ejercicio fiscal de la empresa;
     forma = "10-Q" o "10-K" (4.º trimestre deducido); cfo_ytd = flujo de caja operativo acumulado del ejercicio)
Requiere la variable SEC_UA ("nombre correo"), como exige la SEC para el acceso automatizado.
"""
import json
import re
import os
import sys
import time
import urllib.request
from datetime import date, datetime, timedelta, timezone

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
SITE = os.environ.get("SITE_URL", "https://baigar04.github.io/screener/")
UA = os.environ.get("SEC_UA", "").strip()
NOW = datetime.now(timezone.utc)
REFRESH_DAYS = 30      # se vuelve a pedir una empresa como muy pronto cada 30 días…
VERSION = 7            # al cambiar el formato se vuelven a pedir todas
MAX_PER_RUN = 1200     # …y nunca más de estas por ejecución (límite de la SEC: 10 peticiones/s)

TAGS = {
    # ventas: se toma el mayor importe entre estas etiquetas para cada fecha (ver merge_tags); bancos
    # (RevenuesNetOfInterestExpense), eléctricas (RegulatedAndUnregulatedOperatingRevenue) y SOCIMI (OperatingLeaseLeaseIncome)
    "ventas": ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax", "SalesRevenueNet",
               "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueGoodsNet", "RevenuesNetOfInterestExpense",
               "RegulatedAndUnregulatedOperatingRevenue", "OperatingLeaseLeaseIncome"],
    # beneficio atribuible a la sociedad antes que el total con minoritarios (ProfitLoss)
    "bn": ["NetIncomeLoss", "NetIncomeLossAvailableToCommonStockholdersBasic", "ProfitLoss"],
    "ebit": ["OperatingIncomeLoss"],
    "patrimonio": ["StockholdersEquity", "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest"],
    "deuda": ["LongTermDebt", "LongTermDebtNoncurrent", "DebtInstrumentCarryingAmount"],
    "deuda_cp": ["DebtCurrent", "LongTermDebtCurrent", "ShortTermBorrowings"],
    "cfo": ["NetCashProvidedByUsedInOperatingActivities", "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"],
    "capex": ["PaymentsToAcquirePropertyPlantAndEquipment", "PaymentsToAcquireProductiveAssets"],
    "activos": ["Assets"],
    "bruto": ["GrossProfit"],
    "coste_ventas": ["CostOfRevenue", "CostOfGoodsAndServicesSold", "CostOfGoodsSold"],
    "ac": ["AssetsCurrent"],
    "pc": ["LiabilitiesCurrent"],
    "bpa": ["EarningsPerShareDiluted", "EarningsPerShareBasicAndDiluted", "EarningsPerShareBasic"],
    # fase 9 · calidad del beneficio y balance
    "caja": ["CashAndCashEquivalentsAtCarryingValue", "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents", "Cash"],
    "inv_cp": ["ShortTermInvestments", "MarketableSecuritiesCurrent", "AvailableForSaleSecuritiesDebtSecuritiesCurrent"],
    "venc1": ["LongTermDebtMaturitiesRepaymentsOfPrincipalInNextTwelveMonths"],
    "venc2": ["LongTermDebtMaturitiesRepaymentsOfPrincipalInYearTwo"],
    "sbc": ["ShareBasedCompensation", "AllocatedShareBasedCompensationExpense"],
    "intereses": ["InterestExpense", "InterestExpenseNonoperating", "InterestExpenseDebt"],
    "recompras": ["PaymentsForRepurchaseOfCommonStock"],
    "acc_dil": ["WeightedAverageNumberOfDilutedSharesOutstanding"],
}
UNIT = {"bpa": "USD/shares", "acc_dil": "shares"}
FLOW = {"ventas", "bn", "ebit", "cfo", "capex", "bruto", "coste_ventas", "sbc", "intereses", "recompras", "acc_dil"}
# deuda financiera (sin arrendamientos): «LongTermDebt» ya incluye la parte a corto del largo plazo
DEBT_TAGS = ("LongTermDebt", "LongTermDebtNoncurrent", "LongTermDebtCurrent", "DebtCurrent", "ShortTermBorrowings", "CommercialPaper")
QFLOW = ("ventas", "bn", "ebit", "bruto", "coste_ventas", "bpa")


def log(*a):
    print(datetime.now(timezone.utc).strftime("%H:%M:%S"), *a, flush=True)


def get(url, timeout=60):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "identity"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def days(a, b):
    return (datetime.fromisoformat(b) - datetime.fromisoformat(a)).days


def _annual_tag(units, key):
    out = {}
    for f in units:
        if not str(f.get("form", "")).startswith("10-K") or not f.get("filed") or not f.get("end"):
            continue
        if key in FLOW:
            if not f.get("start") or not 330 <= days(f["start"], f["end"]) <= 400:
                continue
        prev = out.get(f["end"])
        if prev is None or f["filed"] < prev[1]:
            out[f["end"]] = (f["val"], f["filed"])
    return out


def merge_tags(per_tag, key):
    """Une las etiquetas contables de un concepto (las empresas cambian de etiqueta con los años, p. ej. «Revenues» →
    «RevenueFromContractWithCustomer…» en 2018). Para cada fecha: en ventas, el mayor importe entre las etiquetas
    (la cifra total); en el resto, la primera etiqueta de la lista de prioridad que tenga esa fecha."""
    merged = {}
    for d in per_tag:
        for e, v in d.items():
            if e not in merged:
                merged[e] = v
            elif key == "ventas" and v[0] is not None and merged[e][0] is not None and v[0] > merged[e][0]:
                merged[e] = v
    return merged


def annual(facts, key):
    """{fin_de_ejercicio: (valor, fecha_presentación)} del 10-K original (el primero presentado para ese ejercicio),
    uniendo todas las etiquetas del concepto."""
    gaap = facts.get("facts", {}).get("us-gaap", {})
    per_tag = [_annual_tag(gaap.get(t, {}).get("units", {}).get(UNIT.get(key, "USD")) or [], key) for t in TAGS[key]]
    out = merge_tags(per_tag, key)
    return out if len(out) >= 2 else {}


def _quarterly_tag(units):
    q, fy = {}, {}
    for f in units:
        form, fl, e, s = str(f.get("form", "")), f.get("filed"), f.get("end"), f.get("start")
        if not fl or not e or not s:
            continue
        dur = days(s, e)
        if form.startswith("10-Q") and 80 <= dur <= 100:
            if e not in q or fl < q[e][1]:
                q[e] = (f["val"], fl, f.get("fy"), f.get("fp"), "10-Q")
        elif form.startswith("10-K") and 330 <= dur <= 400:
            if e not in fy or fl < fy[e][1]:
                fy[e] = (f["val"], fl, s, f.get("fy"))
    for e, (v, fl, s, fyr) in fy.items():
        prior = [k for k in q if s < k < e and days(s, k) < 300]
        if len(prior) == 3 and e not in q:
            q[e] = (v - sum(q[k][0] for k in prior), fl, fyr, "Q4", "10-K")
    return q


def quarterly(facts, key):
    """{fin_de_trimestre: (valor_3_meses, fecha_presentación, ejercicio_fiscal, periodo, forma)} de los 10-Q originales;
    el 4.º trimestre se deduce del ejercicio del 10-K menos los tres trimestres anteriores (si están los tres, de la
    misma etiqueta). Se unen todas las etiquetas del concepto (ver merge_tags).
    En el BPA, el 4.º trimestre deducido es aproximado (el número de acciones cambia entre trimestres)."""
    gaap = facts.get("facts", {}).get("us-gaap", {})
    per_tag = [_quarterly_tag(gaap.get(t, {}).get("units", {}).get(UNIT.get(key, "USD")) or []) for t in TAGS[key]]
    out = merge_tags(per_tag, key)
    return out if len(out) >= 4 else {}


def q4_ok(rows, i):
    """El 4.º trimestre deducido es fiable si sus ventas no son negativas ni están fuera de 0,4-2,5 veces la media de
    los tres trimestres anteriores. Si no, casi siempre es porque el 10-K reexpresa el ejercicio (actividades
    interrumpidas, escisiones) y los 10-Q no: se descarta en lugar de mostrar una cifra falsa."""
    v = rows[i][2]
    prev = [r[2] for r in rows[max(0, i - 3):i] if r[2] is not None]
    if v is None:
        return True
    if v < 0:
        return False
    if len(prev) < 3:
        return True
    m = sum(prev) / 3
    return m <= 0 or 0.4 <= v / m <= 2.5


def ytd_cfo(facts):
    """{fin: (flujo de caja operativo acumulado del ejercicio, presentado)} de 10-Q y 10-K originales (la SEC lo publica acumulado)."""
    gaap = facts.get("facts", {}).get("us-gaap", {})
    for tag in TAGS["cfo"]:
        units = gaap.get(tag, {}).get("units", {}).get("USD")
        if not units:
            continue
        out = {}
        for f in units:
            form, fl, e, s = str(f.get("form", "")), f.get("filed"), f.get("end"), f.get("start")
            if not fl or not e or not s or not form.startswith(("10-Q", "10-K")):
                continue
            dur = days(s, e)
            # el acumulado del ejercicio en curso: el de mayor duración presentado en el propio documento
            if 80 <= dur <= 400 and (e not in out or fl < out[e][1] or (fl == out[e][1] and dur > out[e][2])):
                out[e] = (f["val"], fl, dur)
        if out:
            return out
    return {}


def label(fyr, fp, end, filed=None):
    """«FY2027Q1»; si la SEC no trae el ejercicio fiscal, se usa el trimestre natural del cierre («CY2026Q3»).
    Fase 28: «fy»/«fp» son los de la presentación, no los del dato. Un trimestre que aparece por primera vez como comparativo
    de un 10-Q de un año después (empresa con CIK nuevo: XOM, 27-dic, «T2 FY2026» para el cierre del 30-jun-2025) llevaría el
    ejercicio de la presentación: se resta un año por cada año entre el cierre y la presentación."""
    if fyr and fp in ("Q1", "Q2", "Q3", "Q4"):
        if filed:
            lag = days(end, filed)
            if lag > 200:
                fyr = int(fyr) - round((lag - 45) / 365)
        return f"FY{fyr}{fp}"
    y, m = int(end[:4]), int(end[5:7])
    return f"CY{y}Q{(m - 1) // 3 + 1}"


def reetiqueta(sim):
    """Fase 28: aplica la corrección de label() a la caché ya guardada (columna 9; cierre en 0, presentación en 1)."""
    n = 0
    for x in sim.values():
        for row in x.get("q") or []:
            m = re.match(r"^FY(\d{4})(Q[1-4])$", str(row[9] or "")) if len(row) > 9 else None
            if m and row[1]:
                nuevo = label(int(m.group(1)), m.group(2), row[0], row[1])
                if nuevo != row[9]:
                    row[9] = nuevo
                    n += 1
    return n


def instant(facts, key, forms=("10-Q", "10-K")):
    """{fecha: (valor, presentado)} de un dato de balance en 10-Q y 10-K originales."""
    gaap = facts.get("facts", {}).get("us-gaap", {})
    for tag in TAGS[key]:
        units = gaap.get(tag, {}).get("units", {}).get("USD")
        if not units:
            continue
        out = {}
        for f in units:
            if not str(f.get("form", "")).startswith(forms) or not f.get("filed") or not f.get("end") or f.get("start"):
                continue
            if f["end"] not in out or f["filed"] < out[f["end"]][1]:
                out[f["end"]] = (f["val"], f["filed"])
        if out:
            return out
    return {}


def _inst_tag(gaap, tag, forms):
    out = {}
    for f in gaap.get(tag, {}).get("units", {}).get("USD") or []:
        if not str(f.get("form", "")).startswith(forms) or not f.get("filed") or not f.get("end") or f.get("start"):
            continue
        if f["end"] not in out or f["filed"] < out[f["end"]][1]:
            out[f["end"]] = (f["val"], f["filed"])
    return out


def debt(facts, forms=("10-Q", "10-K")):
    """{fecha: (deuda financiera, presentado)} sin contar dos veces la parte a corto plazo:
    LongTermDebt (incluye la parte corriente) + préstamos a corto; si no, la parte no corriente + la deuda corriente."""
    gaap = facts.get("facts", {}).get("us-gaap", {})
    T = {t: _inst_tag(gaap, t, forms) for t in DEBT_TAGS}
    out = {}
    for e in set().union(*[set(d) for d in T.values()]):
        g = lambda t: T[t][e][0] if e in T[t] else None  # noqa: E731
        fl = min(T[t][e][1] for t in DEBT_TAGS if e in T[t])
        stb = (g("ShortTermBorrowings") or 0) + (g("CommercialPaper") or 0)
        if g("LongTermDebt") is not None:
            v = g("LongTermDebt") + stb
        elif g("LongTermDebtNoncurrent") is not None:
            cur = g("DebtCurrent") if g("DebtCurrent") is not None else (g("LongTermDebtCurrent") or 0) + stb
            v = g("LongTermDebtNoncurrent") + cur
        elif g("DebtCurrent") is not None or stb:
            v = g("DebtCurrent") if g("DebtCurrent") is not None else stb
        else:
            continue
        out[e] = (v, fl)
    return out


def inst_merged(facts, key, forms=("10-Q", "10-K")):
    """Como instant() pero uniendo las etiquetas por fecha (prioridad en el orden de la lista)."""
    gaap = facts.get("facts", {}).get("us-gaap", {})
    return merge_tags([_inst_tag(gaap, t, forms) for t in TAGS[key]], key)


def q_shares(facts):
    """{fin: acciones diluidas medias} de 10-Q (3 meses) y 10-K (media del ejercicio, aproximación para el 4.º trimestre)."""
    gaap = facts.get("facts", {}).get("us-gaap", {})
    out = {}
    for tag in TAGS["acc_dil"]:
        for f in gaap.get(tag, {}).get("units", {}).get("shares") or []:
            form, fl, e, st = str(f.get("form", "")), f.get("filed"), f.get("end"), f.get("start")
            if not fl or not e or not st:
                continue
            dur = days(st, e)
            if (form.startswith("10-Q") and 80 <= dur <= 100) or (form.startswith("10-K") and 330 <= dur <= 400):
                if e not in out or fl < out[e][1]:
                    out[e] = (f["val"], fl)
        if out:
            return out
    return out


def shares(facts):
    """{fecha_presentación: acciones en circulación} de la portada de cada 10-K."""
    u = facts.get("facts", {}).get("dei", {}).get("EntityCommonStockSharesOutstanding", {}).get("units", {}).get("shares") or []
    return {f["filed"]: f["val"] for f in u if str(f.get("form", "")).startswith("10-K") and f.get("filed")}


def parse(facts):
    cols = {k: annual(facts, k) for k in TAGS}
    for k in ("activos", "patrimonio", "ac", "pc", "caja", "inv_cp", "venc1", "venc2"):   # balances: dato «instantáneo» del 10-K
        if not cols[k]:
            cols[k] = inst_merged(facts, k, ("10-K",))
    cols["deuda_t"] = debt(facts, ("10-K",))
    sh = shares(facts)
    ends = sorted(set(cols["ventas"]) | set(cols["bn"]))
    rows = []
    for e in ends:
        filed = min((cols[k][e][1] for k in ("ventas", "bn") if e in cols[k]), default=None)
        if not filed or e < "2008-01-01":
            continue
        v = lambda k: cols[k][e][0] if e in cols[k] else None  # noqa: E731
        dt = v("deuda_t")
        if dt is None and not (v("deuda") is None and v("deuda_cp") is None):
            dt = (v("deuda") or 0) + (v("deuda_cp") or 0)
        gross = v("bruto") if v("bruto") is not None else (v("ventas") - v("coste_ventas") if v("ventas") is not None and v("coste_ventas") is not None else None)
        rows.append([e, filed, v("ventas"), v("bn"), v("ebit"), v("patrimonio"), dt, v("cfo"), v("capex"), sh.get(filed),
                     v("activos"), gross, v("ac"), v("pc"),
                     # 14-20 (fase 9): caja + inversiones a corto, pagos con acciones, intereses, vencimientos a 12 meses y
                     # en el 2.º año, recompras, acciones diluidas medias
                     None if v("caja") is None and v("inv_cp") is None else (v("caja") or 0) + (v("inv_cp") or 0),
                     v("sbc"), v("intereses"), v("venc1"), v("venc2"), v("recompras"), v("acc_dil")])
    return rows


def parse_q(facts):
    """Trimestres desde 2015: flujos de 3 meses y balance al cierre, con la fecha real de presentación,
    el BPA diluido, la etiqueta del trimestre fiscal, el formulario y el flujo de caja operativo acumulado."""
    cols = {k: quarterly(facts, k) for k in QFLOW}
    bal = {k: instant(facts, k) for k in ("activos", "patrimonio")}
    bal["caja"] = inst_merged(facts, "caja")
    bal["inv_cp"] = inst_merged(facts, "inv_cp")
    bal["deuda"] = debt(facts)
    shq = q_shares(facts)
    cfo = ytd_cfo(facts)
    out = []
    for e in sorted(set(cols["ventas"]) | set(cols["bn"])):
        if e < "2015-01-01":
            continue
        filed = min((cols[k][e][1] for k in ("ventas", "bn") if e in cols[k]), default=None)
        v = lambda k: cols[k][e][0] if e in cols[k] else None  # noqa: E731
        b = lambda k: bal[k][e][0] if e in bal[k] else None  # noqa: E731
        gross = v("bruto") if v("bruto") is not None else (v("ventas") - v("coste_ventas") if v("ventas") is not None and v("coste_ventas") is not None else None)
        src = cols["ventas"].get(e) or cols["bn"].get(e)
        eps = v("bpa")
        out.append([e, filed, v("ventas"), v("bn"), v("ebit"), gross, b("activos"), b("patrimonio"),
                    None if eps is None else round(eps, 4), label(src[2], src[3], e, src[1]), src[4], cfo[e][0] if e in cfo else None,
                    # 12-14 (fase 9): caja + inversiones a corto, deuda financiera, acciones diluidas medias del trimestre
                    None if b("caja") is None and b("inv_cp") is None else (b("caja") or 0) + (b("inv_cp") or 0),
                    b("deuda"), shq[e][0] if e in shq else None])
    for i, r in enumerate(out):   # 4.º trimestre deducido incoherente: flujos a «sin dato» (el balance sí vale)
        if r[10] == "10-K" and not q4_ok(out, i):
            for k in (2, 3, 4, 5, 8):
                r[k] = None
            r[10] = "10-K descartado"
    return out


DIAG = {}


def diagnose(facts, q):
    """Empresas con el último trimestre de hace >135 días: qué hechos posteriores hay en la SEC y por qué no entran
    (formulario, duración, etiqueta). Solo para la auditoría; no cambia los datos."""
    last = max((r[0] for r in q if r[2] is not None or r[3] is not None), default=None)
    if last and (NOW.date() - date.fromisoformat(last)).days <= 135:
        return None
    seen = []
    for tax, tags in facts.get("facts", {}).items():
        for tag, body in tags.items():
            if not any(w in tag for w in ("Revenue", "NetIncome", "ProfitLoss", "EarningsPerShare")):
                continue
            for unit, arr in body.get("units", {}).items():
                for f in arr:
                    if f.get("end") and (not last or f["end"] > last) and f.get("filed", "") >= "2026-01-01":
                        seen.append([tax + ":" + tag, unit, str(f.get("form")), f.get("start"), f["end"], f.get("filed"), f.get("fp")])
    seen.sort(key=lambda x: (x[4], x[0]))
    return {"ultimo": last, "hechos_posteriores": seen[-40:], "n": len(seen)}


def evento_sec(f, act, hoy):
    """R0: pide de nuevo la empresa al día siguiente de publicar resultados (el 10-Q de las grandes suele salir ese día)
    y otra vez a los 21 días (el 10-Q de las pequeñas llega más tarde). Solo resultados de los últimos 45 días."""
    if not act or not isinstance(f, dict):
        return False
    fechas = {e[0] for e in (f.get("ern") or []) if e and e[0] <= hoy.isoformat() and len(e) > 2 and e[2] is not None}
    if f.get("resultados") and f["resultados"] <= hoy.isoformat():
        fechas.add(f["resultados"])
    a = act[:10]
    for d in fechas:
        dd = date.fromisoformat(d)
        if (hoy - dd).days > 45:
            continue
        d21 = (dd + timedelta(days=21)).isoformat()
        if a <= d or (a < d21 <= hoy.isoformat()):
            return True
    return False


def main():
    os.makedirs(DATA, exist_ok=True)
    if not UA or "@" not in UA:
        log("SEC_UA no definido (secreto de Actions): la SEC exige nombre y correo; no se piden datos nuevos.")
        # el laboratorio corre antes de restaurar los ficheros publicados: se deja ya la última caché publicada
        try:
            open(os.path.join(DATA, "sec_cache.json"), "wb").write(get_site("data/sec_cache.json"))
            log("Se usa la caché SEC publicada.")
        except Exception as e:  # noqa: BLE001
            log("Sin caché SEC publicada:", e)
        return 0
    try:
        cache = json.loads(get_site("data/sec_cache.json"))
    except Exception:  # noqa: BLE001
        p = os.path.join(DATA, "sec_cache.json")
        cache = json.load(open(p)) if os.path.exists(p) else {"sim": {}}
    sim = cache.get("sim", {})

    # símbolos de EE. UU.: universo actual + extras del laboratorio (ex miembros del S&P que siguen cotizando)
    want = set()
    for f in ("universe.json", "lab_extra.json"):
        try:
            d = json.loads(get_site("data/" + f))
            want |= {r["sym"] if isinstance(r, dict) else r for r in (d.get("filas") or d.get("extra") or [])}
        except Exception as e:  # noqa: BLE001
            log("sin", f, e)
    want = sorted(s for s in want if "." not in s and not s.startswith("IDX_"))
    tick = json.loads(get("https://www.sec.gov/files/company_tickers.json"))
    cik = {v["ticker"].upper().replace(".", "-"): int(v["cik_str"]) for v in tick.values()}
    log("Símbolos de EE. UU.:", len(want), "· con CIK:", sum(s in cik for s in want))

    def stale(s):
        x = sim.get(s)
        # «act» es una fecha sin hora: se compara con la fecha de hoy (antes fallaba al restar con zona horaria)
        return not x or x.get("v") != VERSION or (NOW.date() - date.fromisoformat(x["act"][:10])).days >= REFRESH_DAYS
    # R0 · refresco por evento: fechas de resultados publicadas (caché de fundamentales de la web)
    try:
        FC = json.loads(get_site("data/fund_cache.json"))
        FC = FC.get("datos", FC) if isinstance(FC, dict) else {}
    except Exception as e:  # noqa: BLE001
        FC = {}
        log("Refresco por evento sin fechas de resultados:", e)
    ev = {s for s in want if s in cik and s in sim and evento_sec(FC.get(s) or {}, sim[s].get("act"), NOW.date())}
    log(f"Refresco por evento (SEC): {len(ev)} empresas con resultados recientes")
    todo = [s for s in want if s in cik and (stale(s) or s in ev)]
    todo.sort(key=lambda s: (s not in ev, s in sim))  # primero los de resultados recientes, luego los que no están
    todo = todo[:MAX_PER_RUN]
    ok = err = 0
    t0 = time.time()
    for i, s in enumerate(todo):
        try:
            facts = json.loads(get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik[s]:010d}.json"))
            sim[s] = {"cik": cik[s], "act": NOW.date().isoformat(), "v": VERSION, "fy": parse(facts), "q": parse_q(facts)}
            d = diagnose(facts, sim[s]["q"])
            if d:
                DIAG[s] = d
            ok += 1
        except Exception as e:  # noqa: BLE001
            err += 1
            if err <= 5:
                log("  error", s, str(e)[:120])
        time.sleep(0.12)
        if time.time() - t0 > 25 * 60:
            log("  tiempo máximo alcanzado; el resto en la próxima ejecución")
            break
        if i and i % 200 == 0:
            log("  …", i, "de", len(todo))
    log(f"Fase 28 · etiquetas de trimestres comparativos corregidas en la caché: {reetiqueta(sim)}")
    out = {"generado": NOW.isoformat(timespec="seconds"), "n": len(sim), "sim": sim}
    json.dump(out, open(os.path.join(DATA, "sec_cache.json"), "w"), separators=(",", ":"))
    json.dump({"generado": NOW.isoformat(timespec="seconds"), "empresas": DIAG}, open(os.path.join(DATA, "sec_diag.json"), "w"), separators=(",", ":"))
    print(f"Diagnóstico: {len(DIAG)} empresas con el último trimestre de hace más de 135 días")
    with_data = sum(1 for x in sim.values() if len(x["fy"]) >= 3)
    with_q = sum(1 for x in sim.values() if len(x.get("q") or []) >= 8)
    log(f"SEC: pedidas {ok} (errores {err}) · en caché {len(sim)} · con ≥3 ejercicios {with_data} · con ≥8 trimestres {with_q} · formato v{VERSION}: {sum(1 for x in sim.values() if x.get('v') == VERSION)}")
    return 0


def get_site(path):
    req = urllib.request.Request(SITE + path, headers={"User-Agent": "screener-personal"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


if __name__ == "__main__":
    sys.exit(main())
