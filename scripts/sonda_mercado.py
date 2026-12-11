"""Fase 17 · sonda: qué devuelve yfinance (versión fijada) sobre consenso, revisiones, objetivos y cambios de analistas,
y cuánto tarda por valor. Solo imprime; no escribe datos."""
import sys, time, traceback
import yfinance as yf
import pandas as pd

pd.set_option("display.width", 220); pd.set_option("display.max_columns", 20)
SYMS = sys.argv[1:] or ["AVGO", "JPM", "AAPL", "SAN.MC", "ASML.AS", "MC.PA", "7203.T", "005930.KS", "BARC.L", "PETR4.SA"]
ATTR = ["earnings_estimate", "revenue_estimate", "eps_trend", "eps_revisions", "growth_estimates", "analyst_price_targets",
        "upgrades_downgrades", "recommendations_summary", "earnings_history"]
print("yfinance", yf.__version__)
for s in SYMS:
    t = yf.Ticker(s); t0 = time.time(); print("=" * 30, s)
    for a in ATTR:
        a0 = time.time()
        try:
            v = getattr(t, a)
            if isinstance(v, pd.DataFrame):
                print(f"-- {a} ({time.time()-a0:.1f}s) filas={len(v)} cols={list(v.columns)[:12]} idx={list(v.index)[:6]}")
                print(v.head(6 if a != "upgrades_downgrades" else 8).to_string()[:1800])
            else:
                print(f"-- {a} ({time.time()-a0:.1f}s): {str(v)[:600]}")
        except Exception as e:  # noqa: BLE001
            print(f"-- {a}: ERROR {type(e).__name__}: {str(e)[:200]}")
    try:
        info = t.info
        print("-- info:", {k: info.get(k) for k in ("targetMeanPrice", "targetMedianPrice", "targetLowPrice", "targetHighPrice", "numberOfAnalystOpinions",
                                                   "recommendationKey", "recommendationMean", "forwardEps", "trailingEps", "epsCurrentYear", "currentPrice", "financialCurrency", "currency")})
    except Exception as e:  # noqa: BLE001
        print("-- info: ERROR", e)
    print(f"TOTAL {s}: {time.time()-t0:.1f}s")
