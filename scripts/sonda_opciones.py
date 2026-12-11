"""Fase 18 · sonda: qué devuelve yfinance (versión fijada) sobre la cadena de opciones y la hora de publicación de resultados.
Solo imprime; no escribe datos."""
import sys, time
import pandas as pd
import yfinance as yf

pd.set_option("display.width", 220); pd.set_option("display.max_columns", 20)
SYMS = sys.argv[1:] or ["AVGO", "JPM", "ORCL", "AAPL", "BAC", "SAN.MC"]
INFO = ("earningsTimestamp", "earningsTimestampStart", "earningsTimestampEnd", "earningsCallTimestampStart",
        "earningsCallTimestampEnd", "isEarningsDateEstimate", "currentPrice", "regularMarketPrice", "exchangeTimezoneName")
print("yfinance", yf.__version__)


def momento(ts, tz):
    """Antes de la apertura / tras el cierre según la hora local de la bolsa (solo para leer la sonda)."""
    try:
        h = ts.tz_convert(tz)
    except Exception:  # noqa: BLE001
        return "?"
    m = h.hour * 60 + h.minute
    return "antes apertura" if m < 9 * 60 + 30 else ("tras cierre" if m >= 16 * 60 else "en sesión")


for s in SYMS:
    t = yf.Ticker(s); t0 = time.time(); print("=" * 30, s)
    tz = "America/New_York"
    try:
        info = t.info; tz = info.get("exchangeTimezoneName") or tz
        print("-- info:", {k: info.get(k) for k in INFO})
        for k in ("earningsTimestamp", "earningsTimestampStart", "earningsCallTimestampStart"):
            if info.get(k):
                ts = pd.Timestamp(info[k], unit="s", tz="UTC")
                print(f"   {k}: {ts} → {ts.tz_convert(tz)} ({momento(ts, tz)})")
    except Exception as e:  # noqa: BLE001
        print("-- info: ERROR", type(e).__name__, str(e)[:200])
    try:
        print("-- calendar:", str(t.calendar)[:500])
    except Exception as e:  # noqa: BLE001
        print("-- calendar: ERROR", type(e).__name__, str(e)[:200])
    a0 = time.time()
    try:
        ed = t.get_earnings_dates(limit=12)
        print(f"-- earnings_dates ({time.time()-a0:.1f}s) filas={0 if ed is None else len(ed)}")
        if ed is not None and len(ed):
            ed = ed.copy(); ed["hora_local"] = [i.tz_convert(tz).strftime("%H:%M") for i in ed.index]
            ed["momento"] = [momento(i, tz) for i in ed.index]
            print(ed.to_string()[:2500])
    except Exception as e:  # noqa: BLE001
        print("-- earnings_dates: ERROR", type(e).__name__, str(e)[:200])
    a0 = time.time()
    try:
        exps = t.options
        print(f"-- options ({time.time()-a0:.1f}s): {len(exps)} vencimientos: {list(exps)[:10]}")
    except Exception as e:  # noqa: BLE001
        exps = (); print("-- options: ERROR", type(e).__name__, str(e)[:200])
    for e in list(exps)[:2]:
        a0 = time.time()
        try:
            ch = t.option_chain(e)
            und = getattr(ch, "underlying", None) or {}
            px = und.get("regularMarketPrice") if isinstance(und, dict) else None
            print(f"-- option_chain {e} ({time.time()-a0:.1f}s) calls={len(ch.calls)} puts={len(ch.puts)} cols={list(ch.calls.columns)}")
            print("   underlying:", {k: und.get(k) for k in ("regularMarketPrice", "regularMarketTime", "bid", "ask")} if isinstance(und, dict) else und)
            if px:
                for nom, df in (("calls", ch.calls), ("puts", ch.puts)):
                    d = df.iloc[(df["strike"] - px).abs().argsort()[:5]].sort_values("strike")
                    print(f"   {nom} cerca de {px}:")
                    print(d[["contractSymbol", "strike", "lastTradeDate", "lastPrice", "bid", "ask", "volume", "openInterest", "impliedVolatility"]].to_string())
        except Exception as ex:  # noqa: BLE001
            print(f"-- option_chain {e}: ERROR", type(ex).__name__, str(ex)[:200])
    print(f"TOTAL {s}: {time.time()-t0:.1f}s")
