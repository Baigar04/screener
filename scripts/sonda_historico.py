"""Fase 2 · sonda: ¿qué fuentes gratuitas dan precios de empresas de EE. UU. que dejaron de cotizar?
No genera datos publicados: imprime lo que responde cada fuente para decidir el diseño del universo histórico."""
import io, json, os, sys, time, zipfile, csv, urllib.request, urllib.error

UA_WEB = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36"}
SEC_UA = {"User-Agent": os.environ.get("SEC_UA", "screener research contact@example.com")}
TK = os.environ.get("TIINGO_KEY", "").strip()


def get(url, h, timeout=60):
    req = urllib.request.Request(url, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read(), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read()[:300], dict(e.headers or {})
    except Exception as e:  # noqa: BLE001
        return -1, str(e).encode()[:300], {}


def main():
    if os.environ.get("SONDA2"):
        return sonda2()
    # 1) Tiingo: lista de todos los tickers con fecha de inicio y fin (incluye los que dejaron de cotizar)
    st, body, _ = get("https://apimedia.tiingo.com/docs/tiingo/daily/supported_tickers.zip", UA_WEB, 120)
    print("Tiingo supported_tickers:", st, len(body))
    desl = []
    if st == 200:
        z = zipfile.ZipFile(io.BytesIO(body))
        rows = list(csv.DictReader(io.TextIOWrapper(z.open(z.namelist()[0]), "utf-8")))
        us = [r for r in rows if r.get("assetType") == "Stock" and r.get("exchange") in ("NYSE", "NASDAQ", "NYSE MKT", "AMEX", "NYSE ARCA")]
        vivos = [r for r in us if (r.get("endDate") or "") >= "2026-11-01"]
        desl = [r for r in us if "2016-01-01" <= (r.get("endDate") or "") < "2026-06-01" and (r.get("startDate") or "9") <= "2015-12-31"]
        print(f"  acciones EE. UU.: {len(us)} · vivas: {len(vivos)} · cotizaban en 2015 y dejaron de cotizar 2016-2026: {len(desl)}")
        print("  ejemplos:", [(r["ticker"], r["startDate"], r["endDate"]) for r in desl[:8]])
    # tickers conocidos que desaparecieron (compradas o quebradas) para probar las fuentes
    prueba = ["TWTR", "CELG", "XLNX", "ATVI", "MON", "FRC", "SIVB", "BBBY", "LNKD", "RAI"]
    for t in prueba:
        res = []
        if TK:
            st, b, h = get(f"https://api.tiingo.com/tiingo/daily/{t.lower()}/prices?startDate=2016-01-01&resampleFreq=weekly&token={TK}", {"Content-Type": "application/json"})
            n = len(json.loads(b)) if st == 200 else 0
            res.append(f"Tiingo {st} {n} semanas")
        st, b, _ = get(f"https://stooq.com/q/d/l/?s={t.lower()}.us&i=w", UA_WEB)
        lines = b.decode("utf-8", "replace").strip().splitlines() if st == 200 else []
        res.append(f"Stooq {st} {max(0, len(lines) - 1)} filas" + (f" ({lines[1][:10]}→{lines[-1][:10]})" if len(lines) > 2 else f" «{lines[0][:40] if lines else ''}»"))
        st, b, _ = get(f"https://query1.finance.yahoo.com/v8/finance/chart/{t}?period1=1451606400&period2=1764547200&interval=1wk", UA_WEB)
        try:
            ts = json.loads(b)["chart"]["result"][0].get("timestamp") or []
        except Exception:  # noqa: BLE001
            ts = []
        res.append(f"Yahoo {st} {len(ts)} semanas")
        print(t, "·", " · ".join(res))
        time.sleep(1.5)
    # 2) SEC: índice trimestral de presentaciones (todas las empresas, también las desaparecidas)
    st, b, _ = get("https://www.sec.gov/Archives/edgar/full-index/2016/QTR1/form.idx", SEC_UA, 120)
    n10k = sum(1 for l in b.decode("latin-1").splitlines() if l.startswith("10-K ")) if st == 200 else 0
    print("SEC form.idx 2016T1:", st, "10-K:", n10k)
    st, b, _ = get("https://data.sec.gov/api/xbrl/frames/dei/EntityCommonStockSharesOutstanding/shares/CY2016Q1I.json", SEC_UA)
    print("SEC frames acciones 2016T1:", st, len(json.loads(b).get("data", [])) if st == 200 else b[:120])
    st, b, _ = get("https://data.sec.gov/api/xbrl/frames/us-gaap/Revenues/USD/CY2016.json", SEC_UA)
    print("SEC frames ventas 2016:", st, len(json.loads(b).get("data", [])) if st == 200 else b[:120])
    # Twitter (CIK 1418091): ¿la SEC conserva sus datos y su ticker histórico?
    st, b, _ = get("https://data.sec.gov/submissions/CIK0001418091.json", SEC_UA)
    if st == 200:
        j = json.loads(b)
        print("SEC submissions TWTR:", j.get("name"), j.get("tickers"), j.get("formerNames", [])[:2])


def sonda2():
    """¿Hay una tabla gratuita que una CIK (SEC) con ticker para empresas desaparecidas?"""
    st, b, _ = get(f"https://api.tiingo.com/tiingo/fundamentals/meta?token={TK}", {"Content-Type": "application/json"}, 120)
    print("Tiingo fundamentals/meta:", st, len(b))
    if st == 200:
        j = json.loads(b)
        print("  filas:", len(j), "· claves:", sorted(j[0].keys()) if j else None)
        print("  ejemplos:", [{k: x.get(k) for k in ("ticker", "name", "isActive", "secFilingWebsite", "sicCode")} for x in j if x.get("ticker") in ("twtr", "celg", "xlnx", "aapl")])
        act = [x for x in j if not x.get("isActive")]
        con = sum(1 for x in j if "cik" in (x.get("secFilingWebsite") or "").lower() or "CIK" in (x.get("secFilingWebsite") or ""))
        print("  con enlace a la SEC:", con, "de", len(j), "· inactivas con enlace:", sum(1 for x in act if x.get("secFilingWebsite")))
        print("  inactivas:", len(act))
    st, b, _ = get("https://www.sec.gov/files/company_tickers_exchange.json", SEC_UA)
    print("SEC company_tickers_exchange:", st, len(json.loads(b).get("data", [])) if st == 200 else "")
    st, b, _ = get("https://data.sec.gov/api/xbrl/frames/dei/EntityPublicFloat/USD/CY2016Q2I.json", SEC_UA)
    if st == 200:
        d = json.loads(b)["data"]
        d.sort(key=lambda x: -x["val"])
        print("SEC frames public float 2016T2:", len(d), "· ejemplo 1000.º:", d[999]["entityName"], round(d[999]["val"] / 1e9, 2), "mil M$")
    else:
        print("SEC frames public float:", st, b[:200])


if __name__ == "__main__":
    main()
