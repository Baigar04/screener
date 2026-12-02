"""Fase 2 · universo histórico de EE. UU. sin sesgo de supervivencia, precios y fundamentales «a fecha».
Reglas: documento «claude/examen-f2-reglas.md» (fijadas antes de examinar ninguna señal).

Pasos (se ejecutan por separado; todo se guarda en hist/, que el flujo historico.yml lleva a la rama «historico»):
  universo       SEC (capitalización flotante del 10-K, 2015-2025) → 1.000 mayores por año; ticker de la SEC o cruce por nombre con Tiingo
  precios        semanales ajustados: Yahoo para las que cotizan; Tiingo (≤ TIINGO_LOTE por ejecución, con caché) para las desaparecidas
  fundamentales  SEC companyfacts con fecha de presentación y sector SIC
  insiders       compras en mercado abierto de directivos (Form 4, conjuntos trimestrales de la SEC, 2012-hoy)
  calidad        cobertura por empresa y año, resumen
"""
import gzip, io, json, os, pickle, re, sys, time, zipfile, csv, urllib.request, urllib.error
from datetime import date, datetime, timedelta, timezone

HIST = os.environ.get("HIST", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hist"))
UA_SEC = os.environ.get("SEC_UA", "").strip() or "screener personal github.com/Baigar04"
UA_WEB = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36"
TK = os.environ.get("TIINGO_KEY", "").strip()
TIINGO_LOTE = int(os.environ.get("TIINGO_LOTE", "45"))
ANIOS = range(2015, 2026)          # flotante a 30-jun de cada año
TOP = 1000
INICIO = "2014-01-01"              # precios desde aquí (13 semanas de volumen y 52 de historia antes de abr-2016)
NOW = datetime.now(timezone.utc)
SUFIJOS = {"inc", "incorporated", "corp", "corporation", "co", "company", "ltd", "limited", "plc", "holdings", "holding",
           "group", "the", "sa", "nv", "lp", "llc", "trust", "de", "del", "new", "cl", "class", "a", "com", "international", "intl"}
CONCEPTOS = {  # concepto XBRL → nombre corto (primera versión presentada de cada periodo)
    "Revenues": "ventas", "RevenueFromContractWithCustomerExcludingAssessedTax": "ventas", "SalesRevenueNet": "ventas",
    "GrossProfit": "bruto", "CostOfRevenue": "coste_ventas", "CostOfGoodsAndServicesSold": "coste_ventas",
    "OperatingIncomeLoss": "ebit", "NetIncomeLoss": "beneficio", "EarningsPerShareDiluted": "bpa",
    "Assets": "activos", "AssetsCurrent": "activo_corriente", "LiabilitiesCurrent": "pasivo_corriente", "Liabilities": "pasivo",
    "CashAndCashEquivalentsAtCarryingValue": "caja", "LongTermDebt": "deuda_lp", "LongTermDebtNoncurrent": "deuda_lp",
    "StockholdersEquity": "patrimonio", "NetCashProvidedByUsedInOperatingActivities": "fco",
    "PaymentsToAcquirePropertyPlantAndEquipment": "capex", "InterestExpense": "intereses",
    "WeightedAverageNumberOfDilutedSharesOutstanding": "acciones_dil", "PaymentsForRepurchaseOfCommonStock": "recompras",
    "ProceedsFromIssuanceOfCommonStock": "emisiones", "ShareBasedCompensation": "pagos_acciones",
}
DEI = {"EntityCommonStockSharesOutstanding": "acciones"}
TODAS_VERSIONES = {"acciones_dil"}
VERSION_FUND = 2    # sube cuando cambia lo que se extrae: obliga a releer companyfacts


def log(*a):
    print(*a, flush=True)


def get(url, h, timeout=90, tries=3):
    last = None
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            last = e
            if e.code in (404, 400):
                raise
            time.sleep(3 * (i + 1))
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(3 * (i + 1))
    raise RuntimeError(f"{type(last).__name__}: {last}")


def sec(url):
    time.sleep(0.12)   # la SEC admite 10 peticiones por segundo
    return get(url, {"User-Agent": UA_SEC, "Accept-Encoding": "identity"})


def guardar(nombre, obj):
    os.makedirs(HIST, exist_ok=True)
    p = os.path.join(HIST, nombre)
    with gzip.open(p + ".tmp", "wb") as f:
        pickle.dump(obj, f, protocol=pickle.HIGHEST_PROTOCOL)
    os.replace(p + ".tmp", p)


def cargar(nombre, defecto=None):
    try:
        with gzip.open(os.path.join(HIST, nombre), "rb") as f:
            return pickle.load(f)
    except Exception:  # noqa: BLE001
        return defecto


def norm(n):
    n = (n or "").lower().replace("&", " and ")
    n = re.sub(r"[^a-z0-9 ]", " ", n)
    w = [x for x in n.split() if x not in SUFIJOS]
    return " ".join(w)


def viernes(d):
    """Fecha del viernes de la semana de d (las semanas de Yahoo empiezan el lunes; las de Tiingo acaban el viernes)."""
    return d + timedelta(days=(4 - d.weekday()) % 7) if d.weekday() <= 4 else d - timedelta(days=d.weekday() - 4)


# ---------------------------------------------------------------- 1. universo
def universo():
    miembros, nombres, errores = {}, {}, {}
    for y in ANIOS:
        # la flotante se declara a mitad del ejercicio: las empresas con ejercicio no natural (Apple, Microsoft…) la fechan en otro mes.
        # Para la cesta del año y vale la última declarada entre el 1-jul-(y-1) y el 30-jun-y (ya presentada el 1-abr-(y+1)).
        ult = {}
        for yy, q in ((y - 1, 3), (y - 1, 4), (y, 1), (y, 2)):
            j = json.loads(sec(f"https://data.sec.gov/api/xbrl/frames/dei/EntityPublicFloat/USD/CY{yy}Q{q}I.json"))
            for x in j["data"]:
                if x.get("val", 0) > 0 and (x["cik"] not in ult or x["end"] > ult[x["cik"]]["end"]):
                    ult[x["cik"]] = x
        # cifras imposibles (errores de escala en el XBRL: flotantes de cientos de miles de millones en empresas diminutas):
        # fuera si la flotante supera 100 veces los activos totales o 5 billones de $
        act = {}
        for yy, q in ((y - 1, 4), (y, 1), (y, 2)):
            try:
                for x in json.loads(sec(f"https://data.sec.gov/api/xbrl/frames/us-gaap/Assets/USD/CY{yy}Q{q}I.json"))["data"]:
                    act[x["cik"]] = max(act.get(x["cik"], 0), x["val"])
            except Exception as e:  # noqa: BLE001
                log("  activos", yy, q, str(e)[:80])
        def plausible(v, a):
            return v <= 5e12 and (not a or v <= 100 * a)
        malas, corregidas = [], 0
        for x in list(ult.values()):
            a = act.get(x["cik"])
            if plausible(x["val"], a):
                continue
            # error de escala típico: la cifra va en miles o millones de $ aunque la unidad diga $
            for f in (1e3, 1e6):
                if a and plausible(x["val"] / f, a) and x["val"] / f >= 0.01 * a:
                    x["val"] = x["val"] / f
                    corregidas += 1
                    break
            else:
                malas.append(x)
                ult.pop(x["cik"], None)
        errores.setdefault(y, [(x["cik"], x["entityName"], x["val"], act.get(x["cik"])) for x in sorted(malas, key=lambda x: -x["val"])])
        d = sorted(ult.values(), key=lambda x: -x["val"])
        top = d[:TOP]
        miembros[y] = [(x["cik"], x["val"]) for x in top]
        for x in top:
            nombres.setdefault(x["cik"], x["entityName"])
        log(f"Flotante {y}: {len(d)} empresas declaran; corte del puesto {TOP}: {top[-1]['val'] / 1e9:.2f} mil M$ · escala corregida: {corregidas} · descartadas por cifra imposible: {len(malas)} "
            + ", ".join(f"{n[:22]} {v / 1e9:.0f}" for _, n, v, _ in errores[y][:4]))
    ciks = set(nombres)
    tx = json.loads(sec("https://www.sec.gov/files/company_tickers_exchange.json"))
    f = tx["fields"]
    activos = {}
    for row in tx["data"]:
        r = dict(zip(f, row))
        if r.get("exchange") in ("NYSE", "Nasdaq", "NYSE American", "CBOE", "OTC") or r.get("exchange") is None:
            activos.setdefault(r["cik"], r["ticker"])
    # Tiingo: nombre de todos los tickers (activos e inactivos) y fechas de cotización
    try:   # la lista de Tiingo cambia poco: si el límite horario la bloquea, se usa la guardada
        meta = json.loads(get(f"https://api.tiingo.com/tiingo/fundamentals/meta?token={TK}", {"Content-Type": "application/json"}, 180, 1))
        guardar("tiingo_meta.pkl.gz", [{k: m.get(k) for k in ("ticker", "name", "isActive", "isADR")} for m in meta])
    except Exception as e:  # noqa: BLE001
        meta = cargar("tiingo_meta.pkl.gz")
        if not meta:
            raise
        log("Tiingo meta: se usa la copia guardada (", str(e)[:60], ")")
    z = zipfile.ZipFile(io.BytesIO(get("https://apimedia.tiingo.com/docs/tiingo/daily/supported_tickers.zip", {"User-Agent": UA_WEB}, 180)))
    fechas = {}
    for r in csv.DictReader(io.TextIOWrapper(z.open(z.namelist()[0]), "utf-8")):
        if r.get("assetType") == "Stock" and r.get("startDate") and r.get("endDate"):
            fechas[r["ticker"].lower()] = (r["startDate"], r["endDate"], r.get("exchange"))
    por_nombre = {}
    for m in meta:
        t = (m.get("ticker") or "").lower()
        if t in fechas and not m.get("isADR"):
            por_nombre.setdefault(norm(m.get("name")), []).append((t, m.get("isActive")))
    anios_de = {}
    for y, lst in miembros.items():
        for c, _ in lst:
            anios_de.setdefault(c, []).append(y)
    mapa, sin = {}, {"sin_cruce": 0, "ambiguo": 0}
    for c in ciks:
        if c in activos:
            mapa[c] = {"ticker": activos[c], "fuente": "yahoo", "metodo": "SEC"}
            continue
        cand = por_nombre.get(norm(nombres[c]), [])
        y0, y1 = min(anios_de[c]), max(anios_de[c])
        ini = f"{y0 + 1}-04-01"
        ok = [(t, a) for t, a in cand if fechas[t][0] <= f"{y0}-06-30" and fechas[t][1] >= ini]
        if len(ok) == 1:
            t = ok[0][0]
            mapa[c] = {"ticker": t.upper(), "fuente": "tiingo", "metodo": "nombre", "fin": fechas[t][1]}
        elif not ok:
            sin["sin_cruce"] += 1
        else:
            # varias clases de la misma empresa: la que más tiempo cotizó
            ok.sort(key=lambda ta: (fechas[ta[0]][0], fechas[ta[0]][1]))
            dur = sorted(ok, key=lambda ta: -(datetime.fromisoformat(fechas[ta[0]][1]) - datetime.fromisoformat(fechas[ta[0]][0])).days)
            if len(dur) > 1 and fechas[dur[0][0]][:2] == fechas[dur[1][0]][:2]:
                sin["ambiguo"] += 1
            else:
                t = dur[0][0]
                mapa[c] = {"ticker": t.upper(), "fuente": "tiingo", "metodo": "nombre (varias clases)", "fin": fechas[t][1]}
    U = {"generado": NOW.isoformat(timespec="seconds"), "miembros": miembros, "nombres": nombres, "mapa": mapa, "sin": sin, "errores_flotante": errores,
         "reglas": "claude/examen-f2-reglas.md"}
    guardar("universo.pkl.gz", U)
    n_t = sum(1 for v in mapa.values() if v["fuente"] == "tiingo")
    log(f"Universo: {len(ciks)} empresas distintas en {len(miembros)} años · con ticker de la SEC (cotizan): {len(ciks) - n_t - sin['sin_cruce'] - sin['ambiguo']}"
        f" · desaparecidas con ticker por nombre: {n_t} · sin cruce: {sin['sin_cruce']} · ambiguas: {sin['ambiguo']}")
    for y in ANIOS:
        con = sum(1 for c, _ in miembros[y] if c in mapa)
        log(f"  {y}: {con} de {TOP} con ticker")


# ---------------------------------------------------------------- 2. precios
def yahoo_semanal(tickers):
    import yfinance as yf
    out = {}
    for i in range(0, len(tickers), 150):
        part = tickers[i:i + 150]
        try:
            df = yf.download(part, start=INICIO, interval="1wk", auto_adjust=True, group_by="ticker", threads=True, progress=False)
        except Exception as e:  # noqa: BLE001
            log("  Yahoo lote falla:", str(e)[:120])
            continue
        for t in part:
            try:
                sub = df[t] if len(part) > 1 else df
                c, v = sub["Close"], sub["Volume"]
                s = [(viernes(d.date()), float(cv), float(vv or 0) * float(cv) / 5) for d, cv, vv in zip(c.index, c.values, v.values) if cv == cv and cv > 0]
                if len(s) >= 26:
                    out[t] = s
            except Exception:  # noqa: BLE001
                pass
        log(f"  Yahoo: {min(i + 150, len(tickers))}/{len(tickers)} · {len(out)} con datos")
    return out


def tiingo_semanal(t):
    b = get(f"https://api.tiingo.com/tiingo/daily/{t.lower()}/prices?startDate={INICIO}&resampleFreq=weekly&token={TK}", {"Content-Type": "application/json"}, 60, 1)
    j = json.loads(b)
    return [(viernes(date.fromisoformat(x["date"][:10])), float(x["adjClose"]), float(x.get("volume") or 0) * float(x.get("close") or 0) / 5)
            for x in j if x.get("adjClose")]


def precios():
    U = cargar("universo.pkl.gz")
    P = cargar("precios.pkl.gz", {"series": {}, "fallos": {}, "actualizado": {}})
    yahoo = sorted({v["ticker"] for v in U["mapa"].values() if v["fuente"] == "yahoo"})
    if os.environ.get("YAHOO", "1") == "1":
        Y = yahoo_semanal(yahoo)
        P["series"].update(Y)
        for t in yahoo:
            if t not in Y:
                P["fallos"][t] = "Yahoo sin datos"
        P["actualizado"]["yahoo"] = NOW.isoformat(timespec="seconds")
    pend = sorted({v["ticker"] for v in U["mapa"].values() if v["fuente"] == "tiingo"} - set(P["series"]) - {t for t, m in P["fallos"].items() if m.startswith("Tiingo 404")})
    log(f"Tiingo: {len(pend)} desaparecidas pendientes; este lote: {min(len(pend), TIINGO_LOTE)}")
    hechas = 0
    for t in pend[:TIINGO_LOTE]:
        try:
            s = tiingo_semanal(t)
            if s:
                P["series"][t] = s
                P["fallos"].pop(t, None)
            else:
                P["fallos"][t] = "Tiingo sin filas"
            hechas += 1
        except urllib.error.HTTPError as e:
            P["fallos"][t] = f"Tiingo {e.code}"
            if e.code == 429:
                log("  Tiingo: límite alcanzado (429); se sigue en la próxima ejecución")
                break
        except Exception as e:  # noqa: BLE001
            P["fallos"][t] = "Tiingo " + str(e)[:60]
        time.sleep(1)
    P["actualizado"]["tiingo"] = NOW.isoformat(timespec="seconds")
    guardar("precios.pkl.gz", P)
    resto = len(pend) - hechas
    log(f"Precios: {len(P['series'])} series · Tiingo leídas en esta ejecución: {hechas} · pendientes: {resto}")
    with open(os.path.join(HIST, "PENDIENTES"), "w") as f:
        f.write(str(resto))


# ---------------------------------------------------------------- 3. fundamentales
def fundamentales():
    U = cargar("universo.pkl.gz")
    F = cargar("fund.pkl.gz", {"hechos": {}, "sic": {}, "fallos": {}})
    if F.get("version") != VERSION_FUND:
        F = {"hechos": {}, "sic": F.get("sic", {}), "fallos": {}, "version": VERSION_FUND}
    ciks = sorted(U["nombres"])
    pend = [c for c in ciks if c not in F["hechos"]]
    log(f"Fundamentales: {len(pend)} empresas pendientes de {len(ciks)}")
    t0 = time.time()
    for i, c in enumerate(pend):
        if time.time() - t0 > float(os.environ.get("FUND_SEG", "3000")):
            log("  tope de tiempo; sigue en la próxima ejecución")
            break
        try:
            j = json.loads(sec(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{c:010d}.json"))
            F["hechos"][c] = extraer(j)
            s = json.loads(sec(f"https://data.sec.gov/submissions/CIK{c:010d}.json"))
            F["sic"][c] = (s.get("sic") or "", s.get("sicDescription") or "")
            F["fallos"].pop(c, None)
        except Exception as e:  # noqa: BLE001
            F["fallos"][c] = str(e)[:80]
        if i % 200 == 199:
            guardar("fund.pkl.gz", F)
            log(f"  {i + 1}/{len(pend)}")
    guardar("fund.pkl.gz", F)
    log(f"Fundamentales: {len(F['hechos'])} empresas con datos · fallos: {len(F['fallos'])}")


def extraer(j):
    """Por concepto: lista de (fin_periodo, meses, valor, presentado, forma) con la PRIMERA presentación de cada periodo."""
    out = {}
    facts = j.get("facts", {})
    for tax, mapa in (("us-gaap", CONCEPTOS), ("dei", DEI)):
        for k, corto in mapa.items():
            u = facts.get(tax, {}).get(k, {}).get("units", {})
            vals = u.get("USD") or u.get("USD/shares") or u.get("shares") or []
            for v in vals:
                if not v.get("filed") or v.get("form") not in ("10-K", "10-Q", "10-K/A", "10-Q/A", "10-KT"):
                    continue
                m = 0
                if v.get("start"):
                    m = round((date.fromisoformat(v["end"]) - date.fromisoformat(v["start"])).days / 30.4)
                # acciones: todas las versiones (cada informe recalcula el año anterior tras un split; se compara dentro del mismo informe)
                key = (v["end"], m, v["filed"]) if corto in TODAS_VERSIONES else (v["end"], m)
                lst = out.setdefault(corto, {})
                if key not in lst or v["filed"] < lst[key][1]:
                    lst[key] = (v["val"], v["filed"], v["form"])
    return {c: sorted((k[0], k[1], val, fl, fo) for k, (val, fl, fo) in d.items()) for c, d in out.items()}


def a_fecha(hechos, concepto, fecha, meses=None):
    """Último valor de un concepto PRESENTADO antes de `fecha` (ISO). meses: 3, 12 o 0 (saldo). Devuelve (fin, valor) o None."""
    best = None
    for e, m, val, fl, fo in hechos.get(concepto, ()):
        if fl < fecha and (meses is None or m == meses):
            if best is None or e > best[0] or (e == best[0] and fl > best[2]):
                best = (e, val, fl)
    return (best[0], best[1]) if best else None


# ---------------------------------------------------------------- 3b. compras de directivos (Form 4, conjuntos trimestrales de la SEC)
def _fecha(x):
    x = (x or "").strip()
    for f in ("%d-%b-%Y", "%Y-%m-%d", "%m/%d/%Y"):
        try:
            return datetime.strptime(x.title() if "-" in x and x[3:6].isalpha() else x, f).date().isoformat()
        except ValueError:
            pass
    return ""


def insiders():
    U = cargar("universo.pkl.gz")
    ciks = set(U["nombres"])
    I = cargar("insiders.pkl.gz", {"compras": [], "trimestres": []})
    hechos = set(I["trimestres"])
    for y in range(2012, NOW.year + 1):
        for q in (1, 2, 3, 4):
            k = f"{y}q{q}"
            if k in hechos or (y, q) > (NOW.year, (NOW.month - 1) // 3 + 1):
                continue
            try:
                b = sec(f"https://www.sec.gov/files/structureddata/data/insider-transactions-data-sets/{k}_form345.zip")
            except Exception as e:  # noqa: BLE001
                log(f"  {k}: no disponible ({str(e)[:60]})")
                continue
            z = zipfile.ZipFile(io.BytesIO(b))
            nombres = {n.split("/")[-1].upper(): n for n in z.namelist()}

            def tabla(n):
                return csv.DictReader(io.TextIOWrapper(z.open(nombres[n]), "utf-8", errors="replace"), delimiter="\t")
            sub = {}
            for r in tabla("SUBMISSION.TSV"):
                try:
                    c = int(r.get("ISSUERCIK") or 0)
                except ValueError:
                    continue
                if c in ciks and (r.get("DOCUMENT_TYPE") or "").startswith("4"):
                    sub[r["ACCESSION_NUMBER"]] = (c, _fecha(r.get("FILING_DATE")))
            own = {}
            for r in tabla("REPORTINGOWNER.TSV"):
                if r["ACCESSION_NUMBER"] in sub:
                    own.setdefault(r["ACCESSION_NUMBER"], r.get("RPTOWNERCIK"))
            n = 0
            for r in tabla("NONDERIV_TRANS.TSV"):
                a = r["ACCESSION_NUMBER"]
                if a in sub and (r.get("TRANS_CODE") or "").strip() == "P":
                    c, fl = sub[a]
                    try:
                        val = float(r.get("TRANS_SHARES") or 0) * float(r.get("TRANS_PRICEPERSHARE") or 0)
                    except ValueError:
                        val = 0.0
                    I["compras"].append((c, own.get(a) or "", fl, _fecha(r.get("TRANS_DATE")), val))
                    n += 1
            I["trimestres"].append(k)
            log(f"  {k}: {len(sub)} Form 4 de empresas del universo · {n} compras en mercado abierto")
            guardar("insiders.pkl.gz", I)
    log(f"Directivos: {len(I['compras'])} compras en {len(I['trimestres'])} trimestres")


# ---------------------------------------------------------------- 4. calidad
def calidad():
    U, P, F = cargar("universo.pkl.gz"), cargar("precios.pkl.gz", {"series": {}}), cargar("fund.pkl.gz", {"hechos": {}})
    res = {"anios": {}, "generado": NOW.isoformat(timespec="seconds")}
    for y in ANIOS:
        ini = date(y + 1, 4, 1)
        fin = min(date(y + 2, 3, 31), NOW.date())
        if ini > NOW.date():
            continue
        n = ok = desap = desap_ok = fund = 0
        for c, _ in U["miembros"][y]:
            n += 1
            m = U["mapa"].get(c)
            s = P["series"].get(m["ticker"]) if m else None
            if c in F["hechos"]:
                fund += 1
            if m and m["fuente"] == "tiingo":
                desap += 1
            if not s:
                continue
            sem = [d for d, *_ in s if ini <= d <= fin]
            esperadas = max(1, (min(fin, date.fromisoformat(m["fin"]) if m.get("fin") else fin) - ini).days // 7)
            if len(sem) / esperadas >= 0.8:
                ok += 1
                if m["fuente"] == "tiingo":
                    desap_ok += 1
        res["anios"][y + 1] = {"miembros": n, "con_precio_80": ok, "desaparecidas": desap, "desaparecidas_con_precio": desap_ok, "con_fundamentales": fund}
        log(f"Cesta vigente desde abr-{y + 1}: {n} · con precio (≥80 % semanas): {ok} · desaparecidas con ticker: {desap} (con precio {desap_ok}) · con fundamentales: {fund}")
    # saltos semanales > 80 % (posible error de datos o split no ajustado)
    saltos = {}
    for t, ser in P["series"].items():
        n = sum(1 for (d0, p0, _), (d1, p1, _) in zip(ser, ser[1:]) if p0 > 0 and abs(p1 / p0 - 1) > 0.8)
        if n:
            saltos[t] = n
    res["saltos_80"] = {"series_con_saltos": len(saltos), "saltos": sum(saltos.values()), "ejemplos": sorted(saltos.items(), key=lambda x: -x[1])[:10]}
    log("Calidad:", json.dumps({k: res[k] for k in ("saltos_80",) if k in res}, ensure_ascii=False, default=str)[:600])
    res["sin"] = U["sin"]
    with open(os.path.join(HIST, "calidad.json"), "w") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    pasos = sys.argv[1:] or ["universo", "precios", "fundamentales", "calidad"]
    for p in pasos:
        log(f"== {p}")
        globals()[p]()
