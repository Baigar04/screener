#!/usr/bin/env python3
"""Universo de acciones, precios, técnico, fundamentales, estadísticas sectoriales y rotación (RRG).

Salidas (en data/):
  universe.json  · una fila por valor con múltiplos, crecimiento, calidad, momentum, técnico y comparación con su sector
  sectors.json   · medianas por sector e industria (Todos / EE. UU. / Europa) y rotación sectorial
  t/<SYM>.json   · ficha: precio diario 1 año con MM50/MM200, semanal 2 años y fundamentales anuales
  fund_cache.json· caché de fundamentales (se refresca 1/5 del universo cada día)

Fuentes: Wikipedia (composición S&P 500 y Nasdaq-100), Yahoo Finance vía yfinance (precios y fundamentales).
Nunca se inventan datos: si falta un campo queda null y la web muestra «sin datos».
"""
import html as html_lib
import io
import json
import re
import math
import os
import sys
import time
import urllib.error
import urllib.request
import zipfile
from datetime import date, datetime, timedelta, timezone

import numpy as np
import pandas as pd
import yfinance as yf

import murphy

ROOT = os.path.join(os.path.dirname(__file__), "..")
DATA = os.path.join(ROOT, "data")
SITE = os.environ.get("SITE_URL", "https://baigar04.github.io/screener/")
NOW = datetime.now(timezone.utc)
UA = {"User-Agent": "Mozilla/5.0 (screener personal; github.com/Baigar04)"}
ERRORS = []
REFRESH_SHARE = 5  # cada valor se refresca una vez por semana laborable
MAX_NEW = 400      # valores nuevos sin fundamentales que se descargan por ejecución (el resto, en las siguientes)

IBEX = ["ACS", "ACX", "AENA", "AMS", "ANA", "ANE", "BBVA", "BKT", "CABK", "CLNX", "COL", "ELE", "ENG", "FDR", "FER",
        "GRF", "IAG", "IBE", "IDR", "ITX", "LOG", "MAP", "MRL", "MTS", "NTGY", "PUIG", "RED", "REP", "ROVI", "SAB",
        "SAN", "SCYR", "SLR", "TEF", "UNI"]
STOXX50 = ["ADS.DE", "ADYEN.AS", "AD.AS", "AI.PA", "AIR.PA", "ALV.DE", "ABI.BR", "ARGX.BR", "ASML.AS", "CS.PA",
           "BAS.DE", "BAYN.DE", "BBVA.MC", "SAN.MC", "BMW.DE", "BNP.PA", "BN.PA", "DB1.DE", "DHL.DE", "DTE.DE",
           "ENEL.MI", "ENI.MI", "EL.PA", "RACE.MI", "RMS.PA", "IBE.MC", "ITX.MC", "IFX.DE", "INGA.AS", "ISP.MI",
           "OR.PA", "MC.PA", "MBG.DE", "MUV2.DE", "NDA-FI.HE", "PRX.AS", "SAF.PA", "SAN.PA", "SAP.DE", "SU.PA",
           "SIE.DE", "STLAM.MI", "TTE.PA", "DG.PA", "UCG.MI", "VOW3.DE", "WKL.AS", "ENR.DE", "RHM.DE", "SGO.PA"]

# ampliación del universo (22-nov-2026): ADR de Latinoamérica que cotizan en EE. UU. y Mercado Continuo español fuera del IBEX
LATAM = ["MELI", "NU", "ITUB", "BBD", "PBR", "PBR-A", "VALE", "ABEV", "SBS", "CIG", "EBR", "BSBR", "ERJ", "GGB", "SID", "UGP", "XP",
         "STNE", "PAGS", "SUZ", "TIMB", "VIV", "GGAL", "YPF", "PAM", "TGS", "CEPU", "LOMA", "CRESY", "SUPV", "BMA", "TEO", "EDN", "IRS",
         "BBAR", "VIST", "CX", "AMX", "FMX", "KOF", "TV", "OMAB", "PAC", "ASR", "BSAC", "SQM", "BCH", "LTM", "ENIC", "EC", "CIB", "AVAL",
         "CPA", "CCU", "BAP", "IFS", "BVN", "SCCO", "DESP", "GLOB", "ARCO", "VTEX", "CAAP", "TX"]
# sector GICS de Wikipedia → nombre de sector de Yahoo (mientras un valor nuevo no tiene fundamentales)
GICS_YAHOO = {"Information Technology": "Technology", "Health Care": "Healthcare", "Financials": "Financial Services",
              "Consumer Discretionary": "Consumer Cyclical", "Consumer Staples": "Consumer Defensive", "Materials": "Basic Materials",
              "Industrials": "Industrials", "Energy": "Energy", "Utilities": "Utilities", "Real Estate": "Real Estate",
              "Communication Services": "Communication Services"}
ASIA_PAISES = {"Japan", "Taiwan", "South Korea", "Korea", "Hong Kong", "China"}
LATAM_PAISES = {"Brazil", "Mexico", "Argentina", "Chile", "Colombia", "Peru", "Panama", "Uruguay"}
CONTINUO = ["CIE", "VIS", "EBRO", "FAE", "ENC", "PHM", "CAF", "TRE", "TLGO", "MEL", "ALM", "A3M", "DIA", "ECR", "FCC", "GRE", "LDA",
            "OHLA", "PSG", "PRS", "TUB", "TRG", "VID", "AZK", "CBAV", "DOM", "EDR", "GSJ", "HOME", "MVC", "R4", "ATRY", "CASH", "GCO",
            "MDF", "LGT", "ADZ", "BKY", "ENO", "IZE", "ORY", "AMP", "PVA", "NEA", "GEST", "CLNX"]


def log(*a):
    print(*a, flush=True)


def get(url, timeout=60):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def jnum(v, nd=4):
    """Número JSON seguro (sin NaN/inf)."""
    try:
        if v is None:
            return None
        f = float(v)
        if math.isnan(f) or math.isinf(f):
            return None
        return round(f, nd)
    except (TypeError, ValueError):
        return None


# ------------------------------------------------------------------ universo
LISTING_SFX = [("london", ".L"), ("italiana", ".MI"), ("milan", ".MI"), ("stockholm", ".ST"), ("copenhagen", ".CO"), ("helsinki", ".HE"),
               ("swiss", ".SW"), ("six", ".SW"), ("madrid", ".MC"), ("bme", ".MC"), ("xetra", ".DE"), ("frankfurt", ".DE"), ("deutsche", ".DE"),
               ("wiener", ".VI"), ("vienna", ".VI"), ("oslo", ".OL"), ("warsaw", ".WA"), ("athens", ".AT"), ("dublin", ".IR"), ("lisbon", ".LS"),
               ("amsterdam", ".AS"), ("paris", ".PA"), ("brussels", ".BR")]
COUNTRY_SFX = {"Netherlands": ".AS", "Belgium": ".BR", "France": ".PA", "Portugal": ".LS", "Ireland": ".IR", "Norway": ".OL", "Italy": ".MI",
               "Germany": ".DE", "Austria": ".VI", "Switzerland": ".SW", "Sweden": ".ST", "Denmark": ".CO", "Finland": ".HE", "United Kingdom": ".L",
               "Spain": ".MC", "Poland": ".WA", "Greece": ".AT", "Luxembourg": ".AS", "Jersey": ".L", "Guernsey": ".L", "Isle of Man": ".L"}


# ampliación del universo (fase 4, 27-nov-2026). Fuentes comprobadas desde GitHub Actions con scripts/probe_fuentes.py:
# Nikkei (lista oficial), KOSPI 200 (Wikipedia), Taiwán y pequeñas de EE. UU. (buscador de Yahoo) y carteras de ETF temáticos
# de SPDR (xlsx diario). Los CSV de iShares (IWM) devuelven la página web en vez del fichero desde GitHub: el Russell 2000 se
# aproxima con las ~2.000 mayores empresas de EE. UU. entre 200 M$ y 8.000 M$ de capitalización.
TEMATICOS = [("XAR", "Aeroespacial y defensa"), ("XSD", "Semiconductores"), ("XBI", "Biotecnología"), ("XSW", "Software"),
             ("CNRG", "Energía limpia"), ("KOMP", "Innovación")]
PEQUENAS = "Pequeñas EE. UU. (≈ Russell 2000)"
TAIWAN = "Taiwán 100 (mayores, Yahoo)"
NUEVOS = {"Nikkei 225", "KOSPI 200", TAIWAN, PEQUENAS}   # grupos cuyas noticias se refrescan por rotación (una vez por semana)
ASIA_SUFFIX = (".T", ".TW", ".TWO", ".KS", ".KQ", ".HK")
TICKER_OK = re.compile(r"^[A-Z][A-Z0-9-]{0,6}$")


def xlsx_rows(b):
    """Filas de la primera hoja de un .xlsx sin dependencias (zip + XML)."""
    z = zipfile.ZipFile(io.BytesIO(b))
    ss = []
    if "xl/sharedStrings.xml" in z.namelist():
        x = z.read("xl/sharedStrings.xml").decode("utf-8")
        ss = [html_lib.unescape(re.sub(r"<[^>]+>", "", m)) for m in re.findall(r"<si>(.*?)</si>", x, re.S)]
    sh = z.read("xl/worksheets/sheet1.xml").decode("utf-8")
    out = []
    for row in re.findall(r"<row[^>]*>(.*?)</row>", sh, re.S):
        cells = []
        for attrs, inner in re.findall(r"<c([^>]*?)(?:/>|>(.*?)</c>)", row, re.S):
            v = re.search(r"<v>(.*?)</v>", inner or "", re.S)
            t = re.search(r't="(\w+)"', attrs)
            val = v.group(1) if v else re.sub(r"<[^>]+>", "", inner or "")
            if t and t.group(1) == "s" and v:
                val = ss[int(val)]
            cells.append(html_lib.unescape(val))
        out.append(cells)
    return out


def spdr_holdings(tk):
    """Tickers de EE. UU. de la cartera diaria de un ETF de SPDR."""
    R = xlsx_rows(get(f"https://www.ssga.com/us/en/intermediary/library-content/products/fund-data/etfs/us/holdings-daily-us-en-{tk.lower()}.xlsx"))
    h = next(i for i, r in enumerate(R) if "Ticker" in r)
    it, ic = R[h].index("Ticker"), (R[h].index("Local Currency") if "Local Currency" in R[h] else None)
    out = []
    for r in R[h + 1:]:
        if len(r) <= it:
            continue
        t = (r[it] or "").strip().upper().replace(".", "-").replace("/", "-")
        if TICKER_OK.match(t) and (ic is None or len(r) <= ic or r[ic] in ("USD", "")):
            out.append(t)
    return out


def nikkei225():
    b = get("https://indexes.nikkei.co.jp/en/nkave/index/component?idx=nk225").decode("utf-8", "replace")
    return sorted({c + ".T" for c in re.findall(r"<td[^>]*>\s*(\d{3}[0-9A-Z])\s*</td>", b)})


def kospi200():
    b = get("https://en.wikipedia.org/wiki/KOSPI_200").decode("utf-8", "replace")
    return sorted({c + ".KS" for c in re.findall(r">\s*(\d{6})\s*<", b)})


def yahoo_screen(query, n, page=250):
    out = []
    for off in range(0, n, page):
        r = yf.screen(query, offset=off, size=min(page, n - off), sortField="intradaymarketcap", sortAsc=False)
        q = [x for x in (r.get("quotes") or []) if x.get("quoteType") in (None, "EQUITY")]
        out += [x["symbol"] for x in q if x.get("symbol")]
        if len(r.get("quotes") or []) < min(page, n - off):
            break
    return list(dict.fromkeys(out))


def taiwan100():
    from yfinance import EquityQuery as Q
    return [s for s in yahoo_screen(Q("eq", ["region", "tw"]), 100) if s.endswith((".TW", ".TWO"))]


def pequenas_usa(n=2000):
    from yfinance import EquityQuery as Q
    q = Q("and", [Q("eq", ["region", "us"]), Q("btwn", ["intradaymarketcap", 2e8, 8e9]),
                  Q("is-in", ["exchange", "NMS", "NYQ", "NGM", "NCM", "ASE"])])
    return [s.replace(".", "-") for s in yahoo_screen(q, n) if TICKER_OK.match(s.replace(".", "-"))]


def ampliacion(rows):
    """Fase 4: añade Nikkei 225, KOSPI 200, Taiwán, pequeñas de EE. UU. y la etiqueta de ETF temáticos."""
    for nombre, fn in (("Nikkei 225", nikkei225), ("KOSPI 200", kospi200), (TAIWAN, taiwan100), (PEQUENAS, pequenas_usa)):
        try:
            L = fn()
            if len(L) < 50:
                raise ValueError(f"solo {len(L)} valores")
            for t in L:
                rows.setdefault(t, {"indices": []})["indices"].append(nombre)
            log(f"{nombre}: {len(L)}")
        except Exception as e:  # noqa: BLE001
            ERRORS.append({"fuente": "universo", "serie": nombre, "motivo": str(e)[:200]})
    for tk, tema in TEMATICOS:
        try:
            L = spdr_holdings(tk)
            for t in L:
                rows.setdefault(t, {"indices": []})["indices"].append(f"Temático: {tema} ({tk})")
            log(f"Temático {tema} ({tk}): {len(L)}")
        except Exception as e:  # noqa: BLE001
            ERRORS.append({"fuente": "SPDR", "serie": tk, "motivo": str(e)[:200]})


def stoxx_symbol(tk, listing, country):
    """Ticker de Wikipedia (STOXX Europe 600) → ticker de Yahoo Finance según la bolsa principal y el país."""
    tk = str(tk or "").strip()
    if not tk or tk.lower() == "nan":
        return None
    lst = str(listing or "").lower()
    sfx = next((x for k, x in LISTING_SFX if k in lst), None) if "euronext" not in lst or any(k in lst for k in ("paris", "amsterdam", "brussels", "lisbon", "dublin", "milan", "oslo")) else None
    sfx = sfx or COUNTRY_SFX.get(str(country or "").strip())
    if not sfx:
        return None
    tk = tk.rstrip(".").replace(" ", "-").replace("/", "-")
    if sfx in (".L", ".ST", ".CO", ".HE", ".OL"):
        tk = tk.replace(".", "-")
    return tk.upper() + sfx
def universe():
    rows = {}
    try:
        html = get("https://en.wikipedia.org/wiki/List_of_S%26P_500_companies").decode()
        df = pd.read_html(io.StringIO(html), attrs={"id": "constituents"})[0]
        for _, r in df.iterrows():
            s = str(r["Symbol"]).replace(".", "-")
            rows[s] = {"indices": ["S&P 500"], "gics_sector": r.get("GICS Sector"), "gics_industry": r.get("GICS Sub-Industry")}
    except Exception as e:  # noqa: BLE001
        ERRORS.append({"fuente": "Wikipedia", "serie": "S&P 500", "motivo": str(e)[:200]})
    # 30-dic-2026: Wikipedia sacó la tabla de componentes de «Nasdaq-100» a «List of NASDAQ-100 companies» y el universo se quedó
    # sin el Nasdaq-100 sin avisar (no había excepción: simplemente no encontraba tabla). Se prueba la página nueva y la antigua.
    n0 = 0
    for url in ("https://en.wikipedia.org/wiki/List_of_NASDAQ-100_companies", "https://en.wikipedia.org/wiki/Nasdaq-100"):
        try:
            html = get(url).decode()
        except Exception as e:  # noqa: BLE001
            log("Nasdaq-100:", url, str(e)[:80])
            continue
        for t in pd.read_html(io.StringIO(html)):
            tc = next((c for c in map(str, t.columns) if c.lower() in ("ticker", "symbol")), None)
            if tc and len(t) > 80:
                for x in t[tc].astype(str):
                    x = x.strip().replace(".", "-")
                    if TICKER_OK.match(x):
                        rows.setdefault(x, {"indices": []})["indices"].append("Nasdaq-100")
                        n0 += 1
                break
        if n0:
            log("Nasdaq-100:", n0, "de", url)
            break
    try:
        html = get("https://en.wikipedia.org/wiki/List_of_S%26P_400_companies").decode()
        df = pd.read_html(io.StringIO(html), attrs={"id": "constituents"})[0] if 'id="constituents"' in html else \
            next(t for t in pd.read_html(io.StringIO(html)) if "Symbol" in t.columns and len(t) > 300)
        for _, r in df.iterrows():
            s = str(r["Symbol"]).replace(".", "-")
            d = rows.setdefault(s, {"indices": [], "gics_sector": r.get("GICS Sector"), "gics_industry": r.get("GICS Sub-Industry")})
            d["indices"].append("S&P 400")
    except Exception as e:  # noqa: BLE001
        ERRORS.append({"fuente": "Wikipedia", "serie": "S&P 400", "motivo": str(e)[:200]})
    try:
        html = get("https://en.wikipedia.org/wiki/List_of_S%26P_600_companies").decode()
        df = pd.read_html(io.StringIO(html), attrs={"id": "constituents"})[0] if 'id="constituents"' in html else \
            next(t for t in pd.read_html(io.StringIO(html)) if "Symbol" in t.columns and len(t) > 400)
        for _, r in df.iterrows():
            s = str(r["Symbol"]).replace(".", "-")
            d = rows.setdefault(s, {"indices": [], "gics_sector": r.get("GICS Sector"), "gics_industry": r.get("GICS Sub-Industry")})
            d["indices"].append("S&P 600")
        log("S&P 600:", len(df))
    except Exception as e:  # noqa: BLE001
        ERRORS.append({"fuente": "Wikipedia", "serie": "S&P 600", "motivo": str(e)[:200]})
    for s in LATAM:
        rows.setdefault(s, {"indices": []})["indices"].append("ADR Latinoamérica")
    try:
        html = get("https://en.wikipedia.org/wiki/FTSE_250_Index").decode()
        n0 = 0
        for t in pd.read_html(io.StringIO(html)):
            tc = next((c for c in map(str, t.columns) if c.strip().lower() in ("ticker", "epic", "symbol", "ticker symbol")), None)
            if tc and len(t) > 150:
                for tk in t[tc].astype(str):
                    tk = tk.strip().rstrip(".").replace(".", "-").replace(" ", "")
                    if tk and tk.lower() != "nan" and len(tk) <= 6:
                        rows.setdefault(tk.upper() + ".L", {"indices": []})["indices"].append("FTSE 250")
                        n0 += 1
                break
        log("FTSE 250:", n0)
        if not n0:
            ERRORS.append({"fuente": "Wikipedia", "serie": "FTSE 250", "motivo": "tabla de componentes no encontrada"})
    except Exception as e:  # noqa: BLE001
        ERRORS.append({"fuente": "Wikipedia", "serie": "FTSE 250", "motivo": str(e)[:200]})
    try:
        html = get("https://en.wikipedia.org/wiki/STOXX_Europe_600").decode()
        df = next(t for t in pd.read_html(io.StringIO(html)) if "Ticker" in t.columns and len(t) > 500)
        n0 = 0
        for _, r in df.iterrows():
            y = stoxx_symbol(r.get("Ticker"), r.get("Main listing"), r.get("Country"))
            if y:
                rows.setdefault(y, {"indices": []})["indices"].append("STOXX 600")
                n0 += 1
        log("STOXX 600: tickers traducidos", n0, "de", len(df))
    except Exception as e:  # noqa: BLE001
        ERRORS.append({"fuente": "Wikipedia", "serie": "STOXX Europe 600", "motivo": str(e)[:200]})
    for s in STOXX50:
        rows.setdefault(s, {"indices": []})["indices"].append("Euro Stoxx 50")
    for s in IBEX:
        rows.setdefault(s + ".MC", {"indices": []})["indices"].append("IBEX 35")
    for s in CONTINUO:
        if s not in IBEX:
            rows.setdefault(s + ".MC", {"indices": []})["indices"].append("Mercado Continuo")
    ampliacion(rows)
    # Valores añadidos a mano: un ticker de Yahoo Finance por línea en universo_extra.txt (# para comentarios)
    extra = os.path.join(ROOT, "universo_extra.txt")
    if os.path.exists(extra):
        for line in open(extra, encoding="utf-8"):
            t = line.split("#")[0].strip().upper()
            if t:
                rows.setdefault(t, {"indices": []})["indices"].append("Mi lista")
    minimos_indices(rows)
    return rows


MINIMOS = {"S&P 500": 480, "Nasdaq-100": 95, "S&P 400": 380, "S&P 600": 570, "FTSE 250": 230, "STOXX 600": 500}


def minimos_indices(rows, publicado=None):
    """Una fuente de índice que devuelve menos miembros de los que tiene el índice ha cambiado de formato (Nasdaq-100, 30-dic).
    En vez de perder esos valores en silencio: alarma en el registro y en los errores, y se conservan los miembros de ese índice
    del último universo publicado."""
    n = {k: sum(k in (d.get("indices") or []) for d in rows.values()) for k in MINIMOS}
    faltan = [k for k, m in MINIMOS.items() if n[k] < m]
    log("Miembros por índice:", n)
    if not faltan:
        return []
    if publicado is None:
        try:
            publicado = json.loads(get(SITE + "data/universe.json", 60)).get("filas") or []
        except Exception as e:  # noqa: BLE001
            publicado = []
            log("Sin universo publicado para conservar índices:", str(e)[:80])
    for k in faltan:
        prev = [r["sym"] for r in publicado if k in (r.get("indices") or [])]
        for s in prev:
            d = rows.setdefault(s, {"indices": []})
            if k not in d["indices"]:
                d["indices"].append(k)
        ERRORS.append({"fuente": "Wikipedia", "serie": k, "motivo": f"solo {n[k]} miembros (mínimo {MINIMOS[k]}); se conservan los {len(prev)} del universo publicado"})
        log(f"ALARMA índice {k}: {n[k]} miembros (mínimo {MINIMOS[k]}); se conservan {len(prev)} del universo publicado")
    return faltan


# ------------------------------------------------------------------ precios y técnico
EU_SUFFIX = (".MC", ".DE", ".PA", ".AS", ".MI", ".BR", ".HE", ".LS", ".IR", ".SW", ".L", ".ST", ".CO", ".OL", ".VI", ".WA", ".AT")


def drop_open_session(sym, df):
    """Quita la vela de hoy si su mercado aún no ha cerrado: una sesión a medias falsea volumen, técnico y Konkorde."""
    if df.empty or df.index[-1].date() != NOW.date():
        return df
    close_utc = (16, 45) if sym.endswith(EU_SUFFIX) else (6, 45) if sym.endswith(ASIA_SUFFIX) else (21, 15)
    if (NOW.hour, NOW.minute) < close_utc:
        return df.iloc[:-1]
    return df


# ------------------------------------------------------------------ respaldo de precios: Tiingo
# Plan gratuito: 50 peticiones/hora, 1.000/día, 500 símbolos distintos/mes; solo bolsas de EE. UU.
TIINGO_KEY = os.environ.get("TIINGO_KEY", "").strip()
TIINGO_USED = set()
TIINGO_MAX = int(os.environ.get("TIINGO_MAX", "40"))   # peticiones por ejecución (deja margen al límite horario)
# Prueba: YAHOO_FALLO_SIMULADO=1 (todos) o lista de tickers separados por comas → Yahoo «falla» para ellos
_SIM = os.environ.get("YAHOO_FALLO_SIMULADO", "").strip()


def yahoo_fails(sym):
    return bool(_SIM) and (_SIM == "1" or sym in {x.strip() for x in _SIM.split(",")})


def tiingo_symbol(sym):
    """Ticker de Yahoo → ticker de Tiingo (None si no es de EE. UU.: el plan gratuito no cubre Europa)."""
    if sym.startswith("^") or "." in sym:
        return None
    return sym.lower()


def tiingo_prices(sym, years=5):
    """OHLCV diario de Tiingo. Devuelve (sin ajustar, ajustado) como Yahoo: el primero con dividendos."""
    t = tiingo_symbol(sym)
    if not t or not TIINGO_KEY:
        return None
    start = (NOW - pd.Timedelta(days=int(365.25 * years))).strftime("%Y-%m-%d")
    req = urllib.request.Request(f"https://api.tiingo.com/tiingo/daily/{t}/prices?startDate={start}",
                                 headers={**UA, "Authorization": "Token " + TIINGO_KEY, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            data = json.loads(r.read())
    except urllib.error.HTTPError as e:
        if e.code == 429:
            raise RuntimeError("Tiingo: límite de peticiones alcanzado") from None
        if e.code in (401, 403):
            raise RuntimeError(f"Tiingo: clave rechazada ({e.code})") from None
        return None
    if not isinstance(data, list) or len(data) < 30:
        return None
    df = pd.DataFrame(data)
    df.index = pd.to_datetime(df["date"].str[:10])
    raw = df[["open", "high", "low", "close", "volume", "divCash"]].astype(float)
    raw.columns = ["Open", "High", "Low", "Close", "Volume", "Dividends"]
    adj = df[["adjOpen", "adjHigh", "adjLow", "adjClose", "adjVolume"]].astype(float)
    adj.columns = ["Open", "High", "Low", "Close", "Volume"]
    return raw.sort_index(), adj.sort_index()


def tiingo_fallback(missing, frames, raw):
    """Rellena con Tiingo los valores sin precios de Yahoo. Devuelve cuántos ha recuperado."""
    if not TIINGO_KEY:
        log("Respaldo Tiingo: falta el secreto TIINGO_KEY; no se usa.")
        return 0
    got, tried = 0, 0
    for s in missing:
        if not tiingo_symbol(s):
            continue
        if tried >= TIINGO_MAX:
            log("Tiingo: máximo de peticiones por ejecución alcanzado")
            break
        tried += 1
        try:
            res = tiingo_prices(s)
        except RuntimeError as e:
            log(str(e))
            break
        except Exception as e:  # noqa: BLE001
            if tried <= 3:
                log("tiingo", s, str(e)[:120])
            continue
        if res is None:
            continue
        r_, a_ = res
        raw[s] = drop_open_session(s, r_)
        frames[s] = drop_open_session(s, a_)
        TIINGO_USED.add(s)
        got += 1
    return got


SPLITS = {}   # símbolo → [(fecha, proporción)] de Yahoo (5 años)


def split_adjust(q, splits):
    """BPA y acciones de los trimestres SEC en la base de acciones actual. Un trimestre presentado antes de un split
    está en acciones antiguas (las empresas reexpresan solo en documentos posteriores): BPA / proporción y acciones ×
    proporción. Columna 15 = factor aplicado (None si ninguno). El BPA original de la SEC no se pierde: es BPA × factor."""
    out = []
    for r in q:
        r = list(r) + [None] * max(0, 16 - len(r))
        f = 1.0
        for d, n in splits:
            if r[1] and r[1] < d and n > 0:
                f *= n
        if f != 1.0:
            if r[8] is not None:
                r[8] = round(r[8] / f, 4)
            if r[14] is not None:
                r[14] = r[14] * f
            r[15] = f
        out.append(r)
    # 4.º trimestre deducido (10-K) presentado tras un split cuyos tres trimestres anteriores se presentaron antes:
    # la SEC lo dedujo restando BPA de acciones antiguas al BPA anual en acciones nuevas. Se corrige con los ajustados.
    for i, r in enumerate(out):
        if i < 3 or r[10] != "10-K" or r[15] is not None or r[8] is None:
            continue
        prior = out[i - 3:i]
        if any(p[8] is None for p in prior) or not any(p[15] for p in prior):
            continue
        r[8] = round(r[8] + sum(p[8] * p[15] - p[8] for p in prior if p[15]), 4)
    return out


def total_return(close, div):
    """Índice de rentabilidad total a partir de cierres sin ajustar y dividendos en su fecha ex: el día ex se suma el
    dividendo al cierre antes de calcular la variación (dividendo reinvertido). Empieza en 100."""
    out, lv, prev = [], 100.0, None
    for c, d in zip(close, div):
        if c is None or c != c or c <= 0:
            out.append(None)
            continue
        if prev:
            d = d if d and d == d else 0.0
            lv *= (c + d) / prev
        out.append(lv)
        prev = c
    return out


def split_adjust_fy(fy, splits):
    """Acciones de los ejercicios (portada, col. 9, y diluidas medias, col. 20) en la base de acciones actual."""
    out = []
    for r in fy:
        r = list(r)
        f = 1.0
        for d, n in splits:
            if r[1] and r[1] < d and n > 0:
                f *= n
        if f != 1.0:
            for i in (9, 20):
                if len(r) > i and r[i] is not None:
                    r[i] = r[i] * f
        out.append(r)
    return out


def prices(symbols):
    frames, raw = {}, {}
    for i in range(0, len(symbols), 150):
        chunk = symbols[i:i + 150]
        for attempt in range(3):
            try:
                df = yf.download(chunk, period="5y", interval="1d", group_by="ticker", auto_adjust=False,
                                 actions=True, threads=True, progress=False)
                for s in chunk:
                    if yahoo_fails(s):
                        continue
                    try:
                        sub = df[s].dropna(subset=["Close"]) if isinstance(df.columns, pd.MultiIndex) else df.dropna(subset=["Close"])
                        sub = drop_open_session(s, sub)
                        if "Stock Splits" in sub:
                            sp = sub["Stock Splits"].fillna(0)
                            SPLITS[s] = [(d.strftime("%Y-%m-%d"), float(v)) for d, v in sp[sp > 0].items() if v != 1]
                        if len(sub) > 30:
                            raw[s] = sub[[c for c in ("Open", "High", "Low", "Close", "Volume", "Dividends") if c in sub]]
                            adj = sub.copy()
                            if "Adj Close" in sub:
                                ratio = (sub["Adj Close"] / sub["Close"]).fillna(1.0)
                                for col in ("Open", "High", "Low"):
                                    adj[col] = sub[col] * ratio
                                adj["Close"] = sub["Adj Close"]
                            frames[s] = adj[["Open", "High", "Low", "Close", "Volume"]]
                    except KeyError:
                        pass
                break
            except Exception as e:  # noqa: BLE001
                log("download error", e)
                time.sleep(10 * (attempt + 1))
    missing = [s for s in symbols if s not in frames]
    if missing:
        n = tiingo_fallback(missing, frames, raw)
        log(f"Respaldo Tiingo: {n} de {len(missing)} valores sin precios de Yahoo recuperados (solo EE. UU.)")
    return frames, raw


def rsi(c, n=14):
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn)


from velas import FACTORES_SPLIT, desplit  # noqa: E402,F401  (fase 21: compartido con la validación)


def technical(df):
    df = desplit(df)
    c, h, l, v = df["Close"], df["High"], df["Low"], df["Volume"]
    sma50, sma200 = c.rolling(50).mean(), c.rolling(200).mean()
    ema12, ema26 = c.ewm(span=12, adjust=False).mean(), c.ewm(span=26, adjust=False).mean()
    macd = ema12 - ema26
    sig = macd.ewm(span=9, adjust=False).mean()
    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    atr = tr.rolling(14).mean()
    last = c.iloc[-1]
    s50, s200 = sma50.iloc[-1], sma200.iloc[-1]
    hist = (macd - sig).iloc[-1]
    r = rsi(c).iloc[-1]
    lo20, hi20 = l.tail(20).min(), h.tail(20).max()
    lo60, hi60 = l.tail(60).min(), h.tail(60).max()
    relvol = v.tail(5).mean() / v.tail(60).mean() if v.tail(60).mean() else None

    def ret(days):
        return (last / c.iloc[-days - 1] - 1) * 100 if len(c) > days else None

    def ret_1a():
        # 15a (9-dic-2026): un año natural, cierre a cierre (el último cierre en o antes de la misma fecha del año anterior),
        # como Yahoo y TradingView; antes eran 252 sesiones sobre precios ajustados por dividendos (AVGO −19,4 % frente a −22,2 %)
        ref = c.index[-1] - pd.Timedelta(days=365)
        prev = c[c.index <= ref]
        return (last / prev.iloc[-1] - 1) * 100 if len(prev) and c.index[0] <= ref else None
    vol3m = c.pct_change().tail(63).std() * math.sqrt(252) * 100
    has200 = not math.isnan(s200) if s200 is not None else False
    if has200 and last > s50 > s200 and hist > 0:
        verdict, inval = "Alcista", max(s50, lo20)
        why = "precio sobre MM50 y MM200, medias ordenadas al alza y MACD positivo"
    elif has200 and last < s50 < s200 and hist < 0:
        verdict, inval = "Bajista", min(s50, hi20)
        why = "precio bajo MM50 y MM200, medias ordenadas a la baja y MACD negativo"
    else:
        verdict, inval = "Neutral", None
        parts = []
        if has200:
            parts.append("sobre" if last > s200 else "bajo")
            parts[-1] = f"precio {parts[-1]} MM200"
        parts.append("MACD " + ("positivo" if hist > 0 else "negativo"))
        why = "señales mixtas: " + ", ".join(parts)
    if r > 70:
        why += "; RSI en sobrecompra"
    elif r < 30:
        why += "; RSI en sobreventa"
    return {
        "precio": jnum(last, 2), "r1d": jnum(ret(1), 2), "r1m": jnum(ret(21), 2), "r3m": jnum(ret(63), 2),
        "r6m": jnum(ret(126), 2), "r1a": jnum(ret_1a(), 2), "vol3m": jnum(vol3m, 1),
        "sma50": jnum(s50, 2), "sma200": jnum(s200, 2), "sobre_mm200": bool(has200 and last > s200) if has200 else None,
        "rsi": jnum(r, 1), "macd_hist": jnum(hist, 3), "atr_pct": jnum(atr.iloc[-1] / last * 100, 2),
        "vol_rel": jnum(relvol, 2), "soporte": jnum(lo60, 2), "resistencia": jnum(hi60, 2),
        "soporte_corto": jnum(lo20, 2), "resistencia_corta": jnum(hi20, 2),
        "veredicto": verdict, "invalidacion": jnum(inval, 2), "motivo_tec": why, "horizonte_tec": "1-3 meses",
        "fecha_precio": c.index[-1].strftime("%Y-%m-%d"),
    }, sma50, sma200


# ------------------------------------------------------------------ fundamentales (con caché rotativa)
def load_cache():
    try:
        return json.loads(get(SITE + "data/fund_cache.json", 30))
    except Exception:  # noqa: BLE001
        p = os.path.join(DATA, "fund_cache.json")
        return json.load(open(p)) if os.path.exists(p) else {}


def _row(df, names):
    for n in names:
        if df is not None and n in df.index:
            return df.loc[n]
    return None


def yahoo_quarters(sym):
    """Respaldo (fase 9) para empresas de EE. UU. sin trimestres recientes en la API de la SEC: ventas, beneficio neto
    y BPA diluido trimestrales de Yahoo. Sin fecha de presentación: la ficha los marca como «Yahoo»."""
    t = yf.Ticker(sym)
    inc = t.quarterly_income_stmt
    if inc is None or inc.empty:
        return []
    v, b, e = _row(inc, ["Total Revenue", "Operating Revenue"]), _row(inc, ["Net Income", "Net Income Common Stockholders"]), _row(inc, ["Diluted EPS", "Basic EPS"])
    out = []
    for d in sorted(inc.columns):
        g = lambda s_: None if s_ is None else jnum(s_.get(d), 4)  # noqa: E731
        if g(v) is None and g(b) is None:
            continue
        out.append([pd.Timestamp(d).strftime("%Y-%m-%d"), g(v), g(b), g(e)])
    return out[-8:]


MURPHY = {}        # fase 21: recuento de la lectura de Murphy en el universo
MOMENTOS = {}      # fase 18: resultados por momento de publicación (a, c, s, ?, sin campo = aún sin refrescar)
MAX_EVENTO = 400   # empresas con resultados recientes que se refrescan fuera de su turno


def fechas_resultados(f, hoy):
    """Fechas de resultados ya publicados (con BPA real o con la fecha de resultados ya pasada)."""
    out = {e[0] for e in (f.get("ern") or []) if e and e[0] <= hoy.isoformat() and e[2] is not None}
    r = f.get("resultados")
    if r and r <= hoy.isoformat():
        out.add(r)
    return sorted(out)


def resultados_pendientes(f, hoy):
    """R0: hay que volver a pedir las cuentas si la empresa ha publicado después de la última petición (al día siguiente)
    y otra vez a los 4 días (Yahoo tarda en incorporar los estados financieros). Solo resultados de los últimos 10 días."""
    ff = f.get("fecha_fund")
    if not ff:
        return False
    for d in fechas_resultados(f, hoy):
        dd = date.fromisoformat(d)
        if (hoy - dd).days > 10:
            continue
        if ff <= d or (ff < (dd + timedelta(days=4)).isoformat() <= hoy.isoformat()):
            return True
    return False


MULT_PRECIO = ("per", "per_fwd", "ps", "pb", "mcap")
AJUSTE_MULT = {"ajustados": 0, "sin precio de referencia": 0, "fuera de rango": 0}


def ajusta_multiplos(r, f):
    """Fase 28: los múltiplos de Yahoo (PER, PER previsto, precio/ventas, precio/valor contable, capitalización) se calculan al
    precio del día en que se pidió la ficha, que en la caché puede tener hasta 5 días; el informe usa el cierre publicado (TER,
    27-dic: PER 27,3 y 19,6 con el precio de días antes frente a 25,3 y 18,1 al cierre). Se llevan al mismo precio: múltiplo ×
    precio / precio de referencia. Referencia: el precio guardado con la ficha o, si es antigua, capitalización / acciones. Si
    la relación sale de 0,6-1,6 (moneda o clase de acción distinta) no se toca."""
    px = r.get("precio")
    ref = f.get("px_fund") or (f["mcap"] / f["acciones"] if f.get("mcap") and f.get("acciones") else None)
    if not px or not ref:
        AJUSTE_MULT["sin precio de referencia"] += 1
        return
    k = px / ref
    if not 0.6 <= k <= 1.6:
        AJUSTE_MULT["fuera de rango"] += 1
        return
    for c in MULT_PRECIO:
        if isinstance(r.get(c), (int, float)):
            r[c] = jnum(r[c] * k, 0 if c == "mcap" else 2)
    AJUSTE_MULT["ajustados"] += 1


def fundamentals(sym):
    t = yf.Ticker(sym)
    info = t.info or {}
    if not info.get("longName") and not info.get("shortName"):
        raise RuntimeError("sin ficha en Yahoo")
    annual = {}
    try:
        inc, cf, bs = t.income_stmt, t.cashflow, t.balance_sheet
        series = {
            "ventas": _row(inc, ["Total Revenue", "Operating Revenue"]),
            "ebitda": _row(inc, ["EBITDA", "Normalized EBITDA"]),
            "beneficio_neto": _row(inc, ["Net Income", "Net Income Common Stockholders"]),
            "bpa": _row(inc, ["Diluted EPS", "Basic EPS"]),
            "fcf": _row(cf, ["Free Cash Flow"]),
            "deuda_total": _row(bs, ["Total Debt"]),
            "patrimonio": _row(bs, ["Stockholders Equity", "Common Stock Equity"]),
        }
        for k, s in series.items():
            if s is not None:
                for d, v in s.items():
                    y = str(pd.Timestamp(d).year)
                    if jnum(v) is not None:
                        annual.setdefault(y, {})[k] = jnum(v, 2)
    except Exception as e:  # noqa: BLE001
        log("financials", sym, e)
    dy = info.get("trailingAnnualDividendYield")
    dy = dy * 100 if dy is not None else info.get("dividendYield")
    ts = info.get("earningsTimestampStart") or info.get("earningsTimestamp")
    nd = None
    if info.get("totalDebt") is not None and info.get("totalCash") is not None and info.get("ebitda"):
        nd = (info["totalDebt"] - info["totalCash"]) / info["ebitda"]
    exd = info.get("exDividendDate")
    desc = (info.get("longBusinessSummary") or "").strip()
    if len(desc) > 700:   # primeras frases: lo que hace la empresa (la ficha no necesita el texto entero)
        cut = desc[:700].rfind(". ")
        desc = desc[: cut + 1] if cut > 200 else desc[:700] + "…"
    return {
        "nombre": info.get("longName") or info.get("shortName"), "pais": info.get("country"), "web": info.get("website"),
        "bolsa": info.get("fullExchangeName") or info.get("exchange"), "desc": desc or None,
        "exdiv": datetime.fromtimestamp(exd, timezone.utc).strftime("%Y-%m-%d") if isinstance(exd, (int, float)) and exd > 0 else None,
        "margen_bruto": jnum(_pct(info.get("grossMargins")), 1), "empleados": info.get("fullTimeEmployees"),
        "sector": info.get("sector"), "industria": info.get("industry"), "moneda": info.get("currency"),
        "mcap": jnum(info.get("marketCap"), 0), "per": jnum(info.get("trailingPE"), 2),
        "per_fwd": jnum(info.get("forwardPE"), 2), "ev_ebitda": jnum(info.get("enterpriseToEbitda"), 2),
        "pb": jnum(info.get("priceToBook"), 2), "ps": jnum(info.get("priceToSalesTrailing12Months"), 2),
        "div": jnum(dy, 2), "payout": jnum(_pct(info.get("payoutRatio")), 1),
        "roe": jnum(_pct(info.get("returnOnEquity")), 1), "roa": jnum(_pct(info.get("returnOnAssets")), 1),
        "margen_op": jnum(_pct(info.get("operatingMargins")), 1), "margen_neto": jnum(_pct(info.get("profitMargins")), 1),
        "crec_ventas": jnum(_pct(info.get("revenueGrowth")), 1), "crec_bpa": jnum(_pct(info.get("earningsGrowth")), 1),
        "deuda_patrimonio": jnum(info.get("debtToEquity") / 100 if info.get("debtToEquity") is not None else None, 2),
        "deuda_neta_ebitda": jnum(nd, 2), "beta": jnum(info.get("beta"), 2),
        "precio_objetivo": jnum(info.get("targetMeanPrice"), 2), "n_analistas": info.get("numberOfAnalystOpinions"),
        "resultados": fecha_momento(pd.Timestamp(ts, unit="s"), info.get("exchangeTimezoneName"))[0] if ts else None,
        "anual": dict(sorted(annual.items())[-5:]),
        "ern": earnings_hist(t, info.get("exchangeTimezoneName")),
        "fecha_fund": NOW.strftime("%Y-%m-%d"),
        "px_fund": jnum(info.get("currentPrice") or info.get("regularMarketPrice"), 4),   # fase 28: precio al que Yahoo calculó los múltiplos
        # para el DCF inverso de la ficha de tesis
        "moneda_fin": info.get("financialCurrency"), "acciones": jnum(info.get("sharesOutstanding"), 0),
        "caja": jnum(info.get("totalCash"), 0), "deuda": jnum(info.get("totalDebt"), 0), "fcf_ttm": jnum(info.get("freeCashflow"), 0),
    }


# Fase 18 · momento de la publicación de resultados, para medir bien la reacción del precio (reglas en
# claude/opciones-f18-reglas.md). «a» antes de la apertura, «c» tras el cierre, «s» en sesión, «?» sin hora fiable.
# Comprobado con la sonda del 11-dic (run 48735498970): en EE. UU. Yahoo da la hora real (16:00 tras el cierre de AVGO
# y ORCL; 06:00-08:30 antes de la apertura de JPM y BAC); fuera de EE. UU. la hora no es fiable (Santander sale a la
# 01:00, las 08:00 o las 12:00 según el trimestre, y siempre publica antes de abrir), así que allí se marca «?».
# Una hora 00:00 UTC exacta es una fecha sin hora: también «?».
HORARIO_EEUU = (9 * 60 + 30, 16 * 60)


def fecha_momento(ts, tz=None):
    """Fecha local de la bolsa (AAAA-MM-DD) y momento de la publicación (a, c, s, ?)."""
    ts = pd.Timestamp(ts)
    ts = ts.tz_localize("UTC") if ts.tzinfo is None else ts.tz_convert("UTC")
    if ts.hour == 0 and ts.minute == 0:
        return ts.strftime("%Y-%m-%d"), "?"
    tz = tz or "America/New_York"
    try:
        loc = ts.tz_convert(tz)
    except Exception:  # noqa: BLE001
        return ts.strftime("%Y-%m-%d"), "?"
    if tz != "America/New_York":
        return loc.strftime("%Y-%m-%d"), "?"
    m = loc.hour * 60 + loc.minute
    return loc.strftime("%Y-%m-%d"), ("a" if m < HORARIO_EEUU[0] else "c" if m >= HORARIO_EEUU[1] else "s")


def earnings_hist(t, tz=None):
    """Fechas de resultados (últimas 8 y la próxima) con BPA estimado, real, sorpresa (%) y momento de la publicación."""
    try:
        ed = t.get_earnings_dates(limit=12)
        out = []
        for d, row in ed.iterrows():
            f, mo = fecha_momento(d, tz)
            out.append([f, jnum(row.get("EPS Estimate"), 3), jnum(row.get("Reported EPS"), 3), jnum(row.get("Surprise(%)"), 2), mo])
        return sorted(out)[-9:]
    except Exception:  # noqa: BLE001
        return []


NEWS_CAT = [
    ("legal", r"lawsuit|\bsues?\b|\bsued\b|litigation|probe|investigat|antitrust|\bfined?\b|settle|court|regulator|class action|subpoena|recall|demanda|juicio|multa|sanci[oó]n|tribunal|investigaci[oó]n|cnmv|competencia abre"),
    ("expansion", r"acqui|merger|\bmerge|buyout|takeover|expan|new (plant|factory|facility|store)|opens|partnership|joint venture|\bdeal\b|contract|agreement|stake|adquiere|adquisici[oó]n|fusi[oó]n|\bopa\b|expansi[oó]n|alianza|acuerdo|contrato|participaci[oó]n|abre (una|un|su)"),
    ("producto", r"launch|unveil|introduc|new product|\brelease[sd]?\b|fda|approval|approves|patent|breakthrough|lanza (un|una|su) nuev|presenta (un|una|su) nuev|nuevo producto|aprobaci[oó]n|patente"),
    ("resultados", r"earnings|results|guidance|outlook|forecast|revenue|profit|quarter|beats|misses|beneficio|resultados|ingresos|facturaci[oó]n|trimestre"),
    ("analistas", r"upgrade|downgrade|price target|\brating\b|initiat|recomienda|eleva|rebaja|precio objetivo"),
    ("directivos", r"\bceo\b|\bcfo\b|chairman|resign|appoint|steps down|succession|layoff|job cuts|consejero delegado|presidente|dimite|nombra|despidos|\bere\b"),
]


def _rss(url):
    import email.utils
    b = get(url, 30).decode("utf-8", "replace")
    out = []
    for it in re.findall(r"<item>(.*?)</item>", b, re.S):
        g = lambda tag: (re.search(rf"<{tag}[^>]*>(.*?)</{tag}>", it, re.S) or [None, ""])[1].strip()
        title = re.sub(r"<!\[CDATA\[|\]\]>", "", g("title"))
        title = title.replace("&amp;", "&").replace("&#39;", "'").replace("&quot;", '"')
        src = re.sub(r"<!\[CDATA\[|\]\]>", "", g("source"))
        if src and title.endswith(" - " + src):
            title = title[: -len(src) - 3]
        try:
            d = email.utils.parsedate_to_datetime(g("pubDate")).strftime("%Y-%m-%d")
        except Exception:  # noqa: BLE001
            continue
        desc = html_lib.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"<!\[CDATA\[|\]\]>", "", g("description"))))
        desc = re.sub(r"\s+", " ", desc).strip()
        if not desc or desc.lower().startswith(title.lower()[:40]) or len(desc) < 40:
            desc = ""
        elif len(desc) > 320:
            desc = desc[:320].rsplit(" ", 1)[0] + "…"
        out.append((d, title, g("link"), src or None, desc))
    return out


NEWS_GENERICAS = {"inc", "corp", "corporation", "company", "co", "ltd", "limited", "plc", "group", "holdings", "holding", "the", "and",
                  "sa", "s.a.", "nv", "n.v.", "ag", "se", "spa", "s.p.a.", "asa", "ab", "oyj", "class", "technologies", "international",
                  "industries", "systems", "global", "financial", "banco", "bank", "energy", "american", "national", "first"}


def de_la_empresa(item, sym, name):
    """Fase 23: fuera los titulares de OTRA empresa. El RSS de Yahoo por ticker mezcla noticias de otras (TER, 16-dic: «Universal
    Display (OLED) …»). Regla prudente: se queda si nombra a la empresa (nombre distintivo) o su ticker; si no, solo se quita
    cuando nombra expresamente el ticker de otra empresa («(OLED)», «NASDAQ: OLED»). Así no se pierden titulares que usan la
    marca y no el nombre legal (Google por Alphabet, Inditex por Industria de Diseño Textil)."""
    titulo = str(item[2])
    texto = " ".join(str(x) for x in (item[2], item[5] if len(item) > 5 else ""))
    base = sym.split(".")[0].upper()
    if len(base) >= 2 and re.search(rf"(?<![A-Za-z]){re.escape(base)}(?![A-Za-z])", texto):
        return True
    palabras = [w.strip(".") for w in re.findall(r"[a-záéíóúüñ0-9&'.-]+", (name or "").lower()) if w.strip(".") not in NEWS_GENERICAS and len(w.strip(".")) >= 4]
    if any(re.search(rf"(?<![a-z]){re.escape(w)}", texto.lower()) for w in palabras[:2]):
        return True
    otros = {m.group(1) for m in re.finditer(r"\(([A-Z]{1,5})\)", titulo)} | {m.group(2) for m in re.finditer(r"\b(NYSE|NASDAQ|Nasdaq|AMEX)\s*:\s*([A-Z]{1,5})\b", titulo)}
    return not (otros - {base})


def news_items(sym, name=None):
    """Titulares recientes (Yahoo Finance RSS; si hay pocos, Google Noticias por nombre), clasificados por palabras clave."""
    import urllib.parse
    items = []
    try:
        items = [(d, t, l, p or "Yahoo Finance", ds) for d, t, l, p, ds in _rss(f"https://feeds.finance.yahoo.com/rss/2.0/headline?s={urllib.parse.quote(sym)}&region=US&lang=en-US")]
    except Exception:  # noqa: BLE001
        items = []
    if len(items) < 3 and name:
        es = sym.endswith(".MC")
        q = urllib.parse.quote(f'"{re.sub(r",? (Inc|Corp|Corporation|S\.A\.|SA|N\.V\.|AG|SE|plc|Ltd)\.?$", "", name)}" when:30d')
        try:
            items += _rss(f"https://news.google.com/rss/search?q={q}&hl={'es' if es else 'en-US'}&gl={'ES' if es else 'US'}&ceid={'ES:es' if es else 'US:en'}")[:20]
        except Exception:  # noqa: BLE001
            pass
    out = []
    for d, title, link, prov, desc in items[:25]:
        low = title.lower()
        cat = next((k for k, rx in NEWS_CAT if re.search(rx, low)), "otras")
        out.append([d, cat, title[:220], link, prov] + ([desc] if desc else []))   # resumen que publica la propia fuente en su RSS
    return [x for x in out if de_la_empresa(x, sym, name)]


def _pct(v):
    return v * 100 if v is not None else None


# ------------------------------------------------------------------ estadísticas sectoriales
MED_FIELDS = ["per", "per_fwd", "ev_ebitda", "pb", "ps", "div", "roe", "margen_op", "crec_ventas", "crec_bpa",
              "r1m", "r3m", "r6m", "r1a", "vol3m", "deuda_neta_ebitda"]


def med(vals, positive=False):
    v = [x for x in vals if x is not None and (x > 0 if positive else True)]
    return round(float(np.median(v)), 2) if v else None


def group_stats(rows, key):
    g = {}
    for r in rows:
        k = r.get(key)
        if k:
            g.setdefault(k, []).append(r)
    out = {}
    for k, rs in g.items():
        d = {"n": len(rs)}
        for f in MED_FIELDS:
            d[f] = med([r.get(f) for r in rs], positive=f in ("per", "per_fwd", "ev_ebitda", "pb", "ps"))
        above = [r["sobre_mm200"] for r in rs if r.get("sobre_mm200") is not None]
        d["pct_sobre_mm200"] = round(100 * sum(above) / len(above)) if above else None
        d["vol_rel"] = med([r.get("vol_rel") for r in rs])
        d["moda"] = round(d["r1m"] * 3 - d["r6m"] / 2, 2) if d["r1m"] is not None and d["r6m"] is not None else None
        if key == "industria":
            d["sector"] = rs[0].get("sector")
        out[k] = d
    return out


RRG_H = {  # horizonte: (ventana de la fuerza relativa en semanas, retardo del impulso en semanas); la cola siempre es de 8 semanas
    "corto": (10, 4),
    "medio": (26, 8),
    "largo": (52, 13),
}
RRG_COLA = 8


def breadth(frames, rows, days=260):
    """Amplitud del mercado por región con los cierres ajustados: % de valores sobre su media de 50 y 200 sesiones,
    avances/descensos, línea avance-descenso acumulada y nuevos máximos/mínimos de 52 semanas. Solo cuenta un valor
    en una fecha si tiene historia suficiente para esa medida."""
    out = {}
    reg = {r["sym"]: r.get("region") for r in rows}
    for name in ("EE. UU.", "Europa"):
        cols = {s: f["Close"] for s, f in frames.items() if reg.get(s) == name and "Close" in f and len(f) > 260}
        if len(cols) < 30:
            continue
        C = pd.DataFrame(cols).sort_index().ffill(limit=3)
        C = C[C.index >= C.index[-1] - pd.Timedelta(days=int(days * 1.6) + 400)]
        s50, s200 = C.rolling(50).mean(), C.rolling(200).mean()
        hi, lo = C.rolling(252, min_periods=252).max(), C.rolling(252, min_periods=252).min()
        ret = C.pct_change(fill_method=None)
        a50 = (C > s50).where(s50.notna()).mean(axis=1) * 100
        a200 = (C > s200).where(s200.notna()).mean(axis=1) * 100
        adv, dec = (ret > 0).sum(axis=1), (ret < 0).sum(axis=1)
        nh = ((C >= hi) & hi.notna()).sum(axis=1)
        nl = ((C <= lo) & lo.notna()).sum(axis=1)
        n = C.notna().sum(axis=1)
        idx = C.index[-days:]
        adl = (adv - dec).loc[idx].cumsum()
        rd = lambda x: None if pd.isna(x) else round(float(x), 1)  # noqa: E731
        last = idx[-1]
        out[name] = {
            "fecha": last.strftime("%Y-%m-%d"), "n": int(n.loc[last]),
            "sobre_sma50": rd(a50.loc[last]), "sobre_sma200": rd(a200.loc[last]),
            "avances": int(adv.loc[last]), "descensos": int(dec.loc[last]),
            "max52": int(nh.loc[last]), "min52": int(nl.loc[last]),
            "sobre_sma50_1m": rd(a50.loc[idx[-22]]) if len(idx) > 22 else None,
            "sobre_sma200_1m": rd(a200.loc[idx[-22]]) if len(idx) > 22 else None,
            "hist": [[d.strftime("%Y-%m-%d"), rd(a50.loc[d]), rd(a200.loc[d]), int(nh.loc[d]) - int(nl.loc[d]), int(adl.loc[d])] for d in idx],
        }
    return out


def _quad(x, y):
    return "Liderando" if x >= 100 and y >= 100 else "Debilitándose" if x >= 100 else "Rezagado" if y < 100 else "Mejorando"


def rrg_series(idx, bench, win, lag):
    """Fuerza relativa normalizada como en el RRG original (aproximación propia): RS-Ratio y RS-Momentum como
    puntuaciones tipificadas en torno a 100 sobre la ventana elegida, con datos semanales."""
    rs = 100 * idx / bench
    raw = rs / rs.rolling(win).mean()
    ratio = 100 + (raw - raw.rolling(win).mean()) / raw.rolling(win).std()
    roc = ratio.diff(lag)
    mom = 100 + (roc - roc.rolling(win).mean()) / roc.rolling(win).std()
    return ratio, mom


def rrg(frames, rows):
    """Rotación sectorial por región (EE. UU. y Europa por separado, cada una contra su universo equiponderado),
    semanal, en tres ventanas; cola fija de 8 semanas, semanas en el cuadrante y cuadrante de hace 4 semanas."""
    reg = {r["sym"]: r.get("region") or ("Europa" if "." in r["sym"] else "EE. UU.") for r in rows}
    sect = {r["sym"]: r.get("sector") for r in rows}
    out = {}
    for region in ("EE. UU.", "Europa"):
        syms = [s for s in frames if reg.get(s) == region and sect.get(s)]
        if len(syms) < 20:
            continue
        rets = pd.DataFrame({s: frames[s]["Close"].pct_change() for s in syms}).sort_index()
        rets = rets[rets.notna().sum(axis=1) > len(syms) * 0.5]
        lvl = lambda cols: (1 + rets[cols].mean(axis=1).fillna(0)).cumprod().resample("W-FRI").last()  # noqa: E731
        bench = lvl(syms)
        groups = {}
        for s in syms:
            groups.setdefault(sect[s], []).append(s)
        out[region] = {h: {} for h in RRG_H}
        for sector, ss in groups.items():
            if len(ss) < 3:
                continue
            idx = lvl(ss)
            for h, (win, lag) in RRG_H.items():
                ratio, mom = rrg_series(idx, bench, win, lag)
                df = pd.DataFrame({"x": ratio, "y": mom}).dropna()
                if len(df) < RRG_COLA + 4:
                    continue
                qs = [_quad(x, y) for x, y in zip(df["x"], df["y"])]
                cur = qs[-1]
                weeks = 0
                for q in reversed(qs):
                    if q != cur:
                        break
                    weeks += 1
                tail = df.iloc[-RRG_COLA:]
                pts = [[d.strftime("%Y-%m-%d"), round(float(x), 2), round(float(y), 2)] for d, x, y in zip(tail.index, tail["x"], tail["y"])]
                dx = round(float(df["x"].iloc[-1] - df["x"].iloc[-3]), 2)
                dy = round(float(df["y"].iloc[-1] - df["y"].iloc[-3]), 2)
                out[region][h][sector] = {"cola": pts, "cuadrante": cur, "n": len(ss), "semanas": weeks,
                                          "antes": qs[-5] if len(qs) >= 5 else None, "dx": dx, "dy": dy}
    return out




# ------------------------------------------------------------------ main
def val_hist(c, anual, mcap):
    """Múltiplos mensuales a 5 años: cada ejercicio se usa desde el 1 de abril del año siguiente; la capitalización
    pasada se reconstruye con el precio ajustado (acciones constantes)."""
    if not anual or not mcap or c.empty:
        return None
    m = c.groupby([c.index.year, c.index.month]).tail(1)
    last = float(c.iloc[-1])
    out = {"t": [], "per": [], "pvc": [], "ps": [], "fcfy": []}
    for d, px in m.items():
        ys = [int(y) for y in anual if y.isdigit() and pd.Timestamp(int(y) + 1, 4, 1) <= d]
        if not ys or not (px == px):
            continue
        a = anual[str(max(ys))]
        mc = mcap * float(px) / last
        bn, eq, ve, fc = (a.get(k) for k in ("beneficio_neto", "patrimonio", "ventas", "fcf"))
        out["t"].append(d.strftime("%Y-%m"))
        out["per"].append(jnum(mc / bn, 1) if bn and bn > 0 else None)
        out["pvc"].append(jnum(mc / eq, 2) if eq and eq > 0 else None)
        out["ps"].append(jnum(mc / ve, 2) if ve and ve > 0 else None)
        out["fcfy"].append(jnum(fc / mc * 100, 2) if fc is not None and mc else None)
    return out if len(out["t"]) >= 6 else None


NVH = [0]


def grupo_murphy(s):
    return "US" if "." not in s else "Asia" if s.endswith(ASIA_SUFFIX) else "EU"


def referencias_murphy(frames, cache, U):
    """Fase 21: cierre del S&P 500 y del Euro Stoxx 50 y nivel equiponderado de cada sector (por bolsa) para la fuerza relativa."""
    idx = {}
    for k, y in (("SP", "^GSPC"), ("SX", "^STOXX50E")):
        try:
            d = yf.download(y, period="5y", interval="1d", auto_adjust=False, progress=False)
            if isinstance(d.columns, pd.MultiIndex):
                d.columns = d.columns.get_level_values(0)
            idx[k] = d["Close"].dropna()
        except Exception as e:  # noqa: BLE001
            log("Murphy: sin índice", y, e)
    grupos = {}
    for s in frames:
        sec = (cache.get(s) or {}).get("sector") or GICS_YAHOO.get(U.get(s, {}).get("gics_sector"), U.get(s, {}).get("gics_sector"))
        if sec:
            grupos.setdefault((grupo_murphy(s), sec), []).append(s)
    secl = {}
    for key, ss in grupos.items():
        if len(ss) < 5:
            continue
        rets = pd.DataFrame({s: frames[s]["Close"].pct_change() for s in ss}).sort_index()
        rets = rets[rets.notna().sum(axis=1) > len(ss) * 0.5]
        secl[key] = (1 + rets.mean(axis=1).fillna(0)).cumprod()
    log(f"Murphy: índices {sorted(idx)} · {len(secl)} sectores por bolsa")
    return idx, secl


def main():
    os.makedirs(os.path.join(DATA, "t"), exist_ok=True)
    os.makedirs(os.path.join(DATA, "p"), exist_ok=True)
    U = universe()
    syms = sorted(U)
    log("Universo:", len(syms))
    frames, raw = prices(syms)
    log("Precios:", len(frames))
    for s in syms:
        if s not in frames:
            ERRORS.append({"fuente": "Yahoo Finance", "serie": s, "motivo": "sin precios"})

    cache = load_cache()
    try:
        ncache = json.loads(get(SITE + "data/news_cache.json", 30))
    except Exception:  # noqa: BLE001
        ncache = {}
    ncut = (NOW - pd.Timedelta(days=60)).strftime("%Y-%m-%d")
    day0 = NOW.toordinal()
    for k, sym_ in enumerate(syms):
        if set(U[sym_].get("indices") or []) <= NUEVOS and U[sym_].get("indices") and k % REFRESH_SHARE != day0 % REFRESH_SHARE:
            continue   # grupos nuevos: titulares una vez por semana (la ejecución diaria no puede con 4.000 valores al día)
        try:
            got = news_items(sym_, (cache.get(sym_) or {}).get("nombre"))
            old = {x[2]: x for x in ncache.get(sym_, [])}
            for x in got:
                old[x[2]] = x
            ncache[sym_] = sorted([x for x in old.values() if x[0] >= ncut], key=lambda x: x[0], reverse=True)[:40]
        except Exception as e:  # noqa: BLE001
            if k < 3:
                log("noticias", sym_, e)
        time.sleep(0.08)
    quitadas = 0   # 23: también la caché: fuera los titulares de otras empresas que ya estaban guardados
    for sym_ in list(ncache):
        antes = len(ncache[sym_])
        ncache[sym_] = [x for x in ncache[sym_] if de_la_empresa(x, sym_, (cache.get(sym_) or {}).get("nombre"))]
        quitadas += antes - len(ncache[sym_])
    log("Noticias: valores con titulares", sum(1 for v in ncache.values() if v), "· titulares de otras empresas quitados:", quitadas)
    day = NOW.toordinal()
    new = [s for s in syms if s not in cache]
    ev = [s for s in syms if s in cache and resultados_pendientes(cache[s], NOW.date())]   # R0: refresco por evento
    todo = list(dict.fromkeys(ev[:MAX_EVENTO] + new[:MAX_NEW] + [s for i, s in enumerate(syms) if s in cache and i % REFRESH_SHARE == day % REFRESH_SHARE]))
    log(f"Refresco por evento: {len(ev)} empresas con resultados recientes{f' (se piden {MAX_EVENTO})' if len(ev) > MAX_EVENTO else ''}")
    if len(new) > MAX_NEW:
        log("Fundamentales nuevos pendientes para próximas ejecuciones:", len(new) - MAX_NEW)
    log("Fundamentales a refrescar:", len(todo), "· en caché:", len(cache))
    for n, s in enumerate(todo):
        try:
            cache[s] = fundamentals(s)
        except Exception as e:  # noqa: BLE001
            if s not in cache:
                ERRORS.append({"fuente": "Yahoo Finance", "serie": s, "motivo": "fundamentales: " + str(e)[:150]})
        if n % 50 == 0:
            log("  fund", n, "/", len(todo))
        time.sleep(0.4)

    try:
        SECD = json.load(open(os.path.join(DATA, "sec_cache.json"))).get("sim", {})
    except Exception as e:  # noqa: BLE001
        SECD = {}
        log("Ficha: sin cuentas SEC", e)
    # respaldo de Yahoo para las empresas de EE. UU. cuyo último trimestre SEC tiene más de 135 días (o sin SEC)
    YQ = {}
    lim = (NOW - pd.Timedelta(days=135)).strftime("%Y-%m-%d")
    stale_q = [s for s in syms if "." not in s and not s.startswith("IDX_")
               and max((r[0] for r in (SECD.get(s, {}).get("q") or []) if r[2] is not None or r[3] is not None), default="") < lim]
    for s in stale_q[:200]:
        try:
            YQ[s] = yahoo_quarters(s)
        except Exception as e:  # noqa: BLE001
            log("trimestres Yahoo", s, str(e)[:80])
        time.sleep(0.3)
    log(f"Trimestres de respaldo (Yahoo): {sum(1 for v in YQ.values() if v)} de {len(stale_q)} empresas sin trimestres SEC recientes")
    IDXC, SECL = referencias_murphy(frames, cache, U)
    rows = []
    for s in syms:
        f = cache.get(s, {})
        if s not in frames and not f:
            continue
        r = {"sym": s, "indices": U[s].get("indices", [])}
        r.update({k: v for k, v in f.items() if k not in ("anual", "ern", "web", "desc")})
        rec = [d for d in fechas_resultados(f, NOW.date()) if (NOW.date() - date.fromisoformat(d)).days <= 10] if f else []
        if rec and f.get("fecha_fund", "") > rec[-1]:
            r["cuentas_tras"] = rec[-1]   # R0: cuentas ya pedidas después de sus últimos resultados
        if not r.get("sector") and U[s].get("gics_sector"):
            r["sector"] = GICS_YAHOO.get(U[s]["gics_sector"], U[s]["gics_sector"])
        r["region"] = ("Latinoamérica" if ("ADR Latinoamérica" in r["indices"] or r.get("pais") in LATAM_PAISES)
                       else "Asia" if (s.endswith(ASIA_SUFFIX) or r.get("pais") in ASIA_PAISES)
                       else "EE. UU." if (r.get("pais") == "United States" or "." not in s) else "Europa")
        detail = {"sym": s, "anual": f.get("anual", {}), "desc": f.get("desc"), "web": f.get("web")}
        if s in SECD:   # cuentas de la SEC para la ficha (EE. UU.): 24 trimestres (6 años, para la historia de múltiplos de la fase 9) y 6 ejercicios
            e = SECD[s]
            detail["sec"] = {"cik": e.get("cik"), "act": e.get("act"), "v": e.get("v"), "nq": len(e.get("q") or []), "nfy": len(e.get("fy") or []),
                             "q": split_adjust((e.get("q") or [])[-24:], SPLITS.get(s, [])), "fy": split_adjust_fy((e.get("fy") or [])[-6:], SPLITS.get(s, [])),
                             "splits": SPLITS.get(s, [])}
        if YQ.get(s):
            detail["yq"] = YQ[s]
        if s in frames:
            # 15a (9-dic-2026): el técnico (medias, RSI, niveles, rentabilidades) se calcula con los precios sin ajustar por
            # dividendos, los mismos del gráfico y de TradingView; antes salía de los ajustados (AVGO: media de 200 366,21 frente a 367,01)
            fr_t = raw.get(s, frames[s])
            tec, s50, s200 = technical(fr_t)
            r.update(tec)
            ajusta_multiplos(r, f)
            # fase 21: lectura de Murphy (niveles por pivotes, retrocesos, RSI con su umbral, divergencias, fuerza relativa)
            try:
                ref = IDXC.get("SP") if "." not in s else IDXC.get("SX") if r["region"] == "Europa" else None
                m = murphy.lectura(desplit(fr_t), idx=ref, sector=SECL.get((grupo_murphy(s), r.get("sector"))), cadj=frames[s]["Close"])
            except Exception as e:  # noqa: BLE001
                m = None
                log("Murphy", s, str(e)[:120])
            if m:
                detail["murphy"] = m
                inv = murphy.invalidacion(m, r.get("veredicto"))
                if inv is not None:
                    r["invalidacion"] = inv
                r["soporte"] = m["soporte"]["p"] if m.get("soporte") else None
                r["resistencia"] = m["resistencia"]["p"] if m.get("resistencia") else None
                for k, ok in (("con lectura", True), ("soporte", m.get("soporte")), ("resistencia", m.get("resistencia")), ("retroceso", m.get("retro")),
                              ("divergencia", (m.get("rsi") or {}).get("div")), ("fuerza frente al índice", m.get("fr_indice")),
                              ("fuerza frente al sector", m.get("fr_sector")), ("tendencia fuerte", m.get("fuerte")),
                              ("plan 3 a 1", (m.get("plan") or {}).get("ok"))):
                    MURPHY[k] = MURPHY.get(k, 0) + bool(ok)
            r["fuente_precio"] = "Tiingo" if s in TIINGO_USED else "Yahoo"
            c = frames[s]["Close"]
            tail = desplit(fr_t)["Close"].iloc[-252:]
            try:
                detail["val_hist"] = val_hist(c, f.get("anual") or {}, f.get("mcap"))
            except Exception as e:  # noqa: BLE001
                log("val_hist", s, e)
            detail["diario"] = [[d.strftime("%Y-%m-%d"), jnum(v, 2), jnum(a, 2), jnum(b, 2)]
                                for d, v, a, b in zip(tail.index, tail, s50.iloc[-252:], s200.iloc[-252:])]
            fr = raw.get(s, frames[s])
            divs = [[d.strftime("%Y-%m-%d"), jnum(v, 4)] for d, v in fr["Dividends"].items() if v and v == v and v > 0] if "Dividends" in fr else []
            ev = {"div": divs, "ern": f.get("ern", []), "news": ncache.get(s, [])}
            for e in ev["ern"]:   # fase 18: recuento del momento de publicación en todo el universo
                MOMENTOS[(e[4] if len(e) > 4 else "sin campo")] = MOMENTOS.get(e[4] if len(e) > 4 else "sin campo", 0) + 1
            ohlcv = {"t": [d.strftime("%Y-%m-%d") for d in fr.index],
                     "o": [jnum(x, 3) for x in fr["Open"]], "h": [jnum(x, 3) for x in fr["High"]],
                     "l": [jnum(x, 3) for x in fr["Low"]], "c": [jnum(x, 3) for x in fr["Close"]],
                     "v": [int(x) if x == x else None for x in fr["Volume"]]}
            fuente = "Tiingo (respaldo: Yahoo sin datos; precios sin ajustar)" if s in TIINGO_USED else "Yahoo Finance (precios sin ajustar, como TradingView)"
            with open(os.path.join(DATA, "p", s.replace("/", "_") + ".json"), "w") as fh:
                json.dump({"sym": s, "fuente": fuente, **ohlcv, "ev": ev}, fh, separators=(",", ":"))
        with open(os.path.join(DATA, "t", s.replace("/", "_") + ".json"), "w") as fh:
            json.dump(detail, fh, separators=(",", ":"))
        rows.append(r)
        if detail.get("val_hist"):
            NVH[0] += 1

    # factores académicos con las cuentas de la SEC (solo EE. UU.)
    try:
        import academic
        secd = SECD
        n_ac = 0
        for r in rows:
            e = secd.get(r["sym"])
            if not e:
                continue
            f = academic.current(e)
            pc = lambda x: None if x is None else round(100 * x, 2)  # noqa: E731
            r.update({"f_gp": pc(f["gp"]), "f_ag": pc(f["ag"]), "f_acr": pc(f["acr"]), "f_nsi": pc(f["nsi"]), "f_fs": f["fs"],
                      "f_sue": None if f["sue"] is None else round(f["sue"], 2), "f_fecha": f["fecha"]})
            n_ac += any(f[k] is not None for k in ("gp", "ag", "acr", "nsi", "fs", "sue"))
        log("Factores académicos (SEC):", n_ac, "valores")
    except Exception as e:  # noqa: BLE001
        log("Factores académicos: sin datos SEC", e)

    # capitalización en dólares para comparar valores de distintas monedas (filtros, orden y comparables)
    curs = sorted({(r.get("moneda") or "USD") for r in rows} - {"USD"})
    fx = {"USD": 1.0}
    for c in curs:
        base = "GBP" if c in ("GBp", "GBX") else "ZAR" if c == "ZAc" else "ILS" if c == "ILA" else c
        try:
            q = yf.download(f"{base}USD=X", period="5d", interval="1d", auto_adjust=False, progress=False)["Close"].dropna()
            v = float(q.iloc[-1].iloc[0] if hasattr(q.iloc[-1], "iloc") else q.iloc[-1])
            fx[c] = v / 100 if c in ("GBp", "GBX", "ZAc", "ILA") else v
            fx["_mc_" + c] = v  # la capitalización de Yahoo viene en la moneda principal (GBP, no peniques)
        except Exception as e:  # noqa: BLE001
            ERRORS.append({"fuente": "Yahoo Finance", "serie": f"{base}USD", "motivo": str(e)[:120]})
    for r in rows:
        c = r.get("moneda") or "USD"
        if r.get("acciones") and r.get("precio") and c in fx:
            r["mcap_usd"] = jnum(r["acciones"] * r["precio"] * fx[c], 0)
        elif r.get("mcap") and ("_mc_" + c in fx or c == "USD"):
            r["mcap_usd"] = jnum(r["mcap"] * fx.get("_mc_" + c, 1.0), 0)
    log(f"Fase 28 · múltiplos llevados al precio de cierre: {AJUSTE_MULT}")
    uk = next((r for r in rows if r.get("moneda") == "GBp" and r.get("acciones") and r.get("precio") and r.get("mcap")), None)
    if uk:
        log("  Control GBp", uk["sym"], "mcap Yahoo", uk["mcap"], "· acciones×precio/100", round(uk["acciones"] * uk["precio"] / 100))
    log("Monedas:", {c: round(v, 4) for c, v in fx.items() if not c.startswith("_")}, "· con mcap_usd:", sum(1 for r in rows if r.get("mcap_usd")))
    log("Historial de múltiplos (ficha de tesis):", NVH[0], "valores · con datos para DCF:", sum(1 for x in rows if x.get("acciones")))
    log("Lectura de Murphy (fase 21):", json.dumps(MURPHY, ensure_ascii=False))
    log("Resultados por momento de publicación (fase 18; a antes de abrir, c tras el cierre, s en sesión, ? sin hora fiable):", json.dumps(MOMENTOS, ensure_ascii=False))
    stats = {}
    for reg, sub in (("Todos", rows), ("EE. UU.", [r for r in rows if r["region"] == "EE. UU."]),
                     ("Europa", [r for r in rows if r["region"] == "Europa"]),
                     ("Latinoamérica", [r for r in rows if r["region"] == "Latinoamérica"]),
                     ("Asia", [r for r in rows if r["region"] == "Asia"])):
        stats[reg] = {"sector": group_stats(sub, "sector"), "industria": group_stats(sub, "industria"),
                      "mercado": {f: med([r.get(f) for r in sub], f in ("per", "per_fwd", "ev_ebitda", "pb", "ps")) for f in MED_FIELDS}}
    for r in rows:
        st = stats["Todos"]
        for f, lab in (("per", "per"), ("ev_ebitda", "ev_ebitda"), ("pb", "pb")):
            for grp in ("sector", "industria"):
                m = st[grp].get(r.get(grp) or "", {}).get(f)
                v = r.get(f)
                r[f"{lab}_vs_{grp}"] = round((v / m - 1) * 100, 1) if v and m and v > 0 else None
        r["med_per_sector"] = st["sector"].get(r.get("sector") or "", {}).get("per")
        r["med_per_industria"] = st["industria"].get(r.get("industria") or "", {}).get("per")

    # índices de referencia para carteras y comparaciones (no entran en el screener)
    # índices de rentabilidad total (con dividendos reinvertidos) para comparar el Diario, las Carteras y las señales:
    # se construyen con un ETF de reparto que replica el índice (SPY; iShares Core EURO STOXX 50 de reparto en Xetra)
    for ysym_, fname, nom in (("SPY", "IDX_SP500TR", "S&P 500 con dividendos (SPY)"), ("EXW1.DE", "IDX_STOXX50TR", "Euro Stoxx 50 con dividendos (EXW1)")):
        try:
            idf = yf.download(ysym_, period="5y", interval="1d", auto_adjust=False, actions=True, progress=False)
            if isinstance(idf.columns, pd.MultiIndex):
                idf.columns = idf.columns.get_level_values(0)
            idf = idf.dropna(subset=["Close"])
            tr = total_return(list(idf["Close"]), list(idf["Dividends"]) if "Dividends" in idf else [0] * len(idf))
            json.dump({"sym": fname, "fuente": f"Yahoo Finance · {nom}", "t": [d.strftime("%Y-%m-%d") for d in idf.index], "c": [jnum(x, 4) for x in tr]},
                      open(os.path.join(DATA, "p", fname + ".json"), "w"), separators=(",", ":"))
        except Exception as e:  # noqa: BLE001
            ERRORS.append({"fuente": "Yahoo Finance", "serie": ysym_, "motivo": str(e)[:150]})
    for ysym_, fname in (("^GSPC", "IDX_SP500"), ("^STOXX50E", "IDX_STOXX50"), ("^IBEX", "IDX_IBEX")):
        try:
            idf = yf.download(ysym_, period="5y", interval="1d", auto_adjust=False, progress=False)
            if isinstance(idf.columns, pd.MultiIndex):
                idf.columns = idf.columns.get_level_values(0)
            idf = drop_open_session(".MC" if ysym_ != "^GSPC" else "X", idf.dropna(subset=["Close"]))
            json.dump({"sym": fname, "fuente": "Yahoo Finance", "t": [d.strftime("%Y-%m-%d") for d in idf.index],
                       "o": [jnum(x, 2) for x in idf["Open"]], "h": [jnum(x, 2) for x in idf["High"]], "l": [jnum(x, 2) for x in idf["Low"]],
                       "c": [jnum(x, 2) for x in idf["Close"]], "v": [int(x) if x == x else None for x in idf["Volume"]]},
                      open(os.path.join(DATA, "p", fname + ".json"), "w"), separators=(",", ":"))
        except Exception as e:  # noqa: BLE001
            ERRORS.append({"fuente": "Yahoo Finance", "serie": ysym_, "motivo": str(e)[:150]})
    try:
        rot = rrg(frames, rows)
    except Exception as e:  # noqa: BLE001
        rot = {}
        ERRORS.append({"fuente": "Cálculo", "serie": "RRG", "motivo": str(e)[:200]})

    try:
        import lab
        from score import DEFAULT_W
        L = lab.run(frames, rows, cache, DEFAULT_W)
        log("Laboratorio:", L["meses"], "meses ·", {c["k"]: (c["ic"], c["ic_t"]) for c in L["categorias"]},
            "· compuesto", (L["compuesto"]["actual"] or {}).get("ic"), "→", (L["compuesto"]["sugerido"] or {}).get("ic"), "· pesos", L["pesos"]["sugerido"])
    except Exception as e:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        ERRORS.append({"fuente": "Cálculo", "serie": "Laboratorio", "motivo": str(e)[:200]})

    meta = {"generado": NOW.isoformat(timespec="seconds"), "n": len(rows), "errores": ERRORS[:200], "n_errores": len(ERRORS),
            "fuentes": ["Wikipedia (composición S&P 500, Nasdaq-100, S&P 400, S&P 600, FTSE 250, STOXX Europe 600 y KOSPI 200)",
                        "Nikkei Inc. (componentes del Nikkei 225)", "Buscador de Yahoo Finance (Taiwán: 100 mayores; pequeñas de EE. UU.: ≈ Russell 2000)",
                        "State Street SPDR (carteras diarias de ETF temáticos: XAR, XSD, XBI, XSW, CNRG, KOMP)", "Yahoo Finance vía yfinance (precios y fundamentales)", "Tiingo (respaldo de precios de EE. UU. si Yahoo falla)"],
            "n_respaldo": len(TIINGO_USED),
            "notas": "Fundamentales refrescados por rotación (cada valor, una vez por semana). Revisiones de beneficios: sin fuente pública fiable."}
    json.dump({**meta, "filas": rows}, open(os.path.join(DATA, "universe.json"), "w"), ensure_ascii=False, separators=(",", ":"))
    json.dump({**meta, "stats": stats, "rrg": rot}, open(os.path.join(DATA, "sectors.json"), "w"), ensure_ascii=False, separators=(",", ":"))
    try:
        amp = breadth(frames, rows)
        json.dump({"generado": meta["generado"], "regiones": amp,
                   "metodo": "Cierres ajustados del universo del screener. % sobre media = valores por encima de su media de 50/200 sesiones entre los que tienen historia suficiente; máximos/mínimos de 52 semanas con cierres."},
                  open(os.path.join(DATA, "amplitud.json"), "w"), ensure_ascii=False, separators=(",", ":"))
        log("Amplitud:", {k: (v["sobre_sma50"], v["sobre_sma200"], v["max52"], v["min52"]) for k, v in amp.items()})
    except Exception as e:  # noqa: BLE001
        log("Amplitud: error", e)
    json.dump(cache, open(os.path.join(DATA, "fund_cache.json"), "w"), ensure_ascii=False, separators=(",", ":"))
    json.dump(ncache, open(os.path.join(DATA, "news_cache.json"), "w"), ensure_ascii=False, separators=(",", ":"))
    log(f"Filas: {len(rows)} · errores: {len(ERRORS)}")
    for e in ERRORS[:20]:
        log("  ERROR", e)
    keys = ["nombre", "precio", "fecha_precio", "per", "mcap", "sector", "per_vs_sector", "veredicto", "resultados", "div"]
    by = {r["sym"]: r for r in rows}
    for t in ("AAPL", "MSFT", "NVDA", "SAN.MC", "ITX.MC", "ASML.AS"):
        log("  MUESTRA", t, {k: by.get(t, {}).get(k) for k in keys})
    log("  NULOS", {k: sum(1 for r in rows if r.get(k) is None) for k in ("sector", "per", "ev_ebitda", "roe", "crec_ventas", "precio", "resultados")})
    log("  SECTORES", {k: (v["n"], v["per"], v["r3m"]) for k, v in stats["Todos"]["sector"].items()})
    if len(rows) < 50:
        sys.exit(1)


if __name__ == "__main__":
    main()
