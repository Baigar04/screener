"""Fase 6 · el termómetro validado (3 meses) medido como estrategia frente a comprar y mantener.
Reglas fijadas antes de calcular: «claude/riesgo-f6-reglas.md». Escribe data/estrategia.json."""
import json, math, os, sys
from datetime import datetime, timezone

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
DATA = os.path.join(ROOT, "data")
MERC = {"sx5e": ("Euro Stoxx 50", "EXW1.DE"), "ibex": ("IBEX 35", "BBVAI.MC"), "mib": ("FTSE MIB", "IMIB.MI")}
EXPO = {"Normal": 1.0, "Tensión": 0.5, "Alerta": 0.0}
COSTE = 0.001
INICIO = "2016-01"


def regimen(p, u):
    return "Alerta" if p >= u["alerta"] else "Tensión" if p >= u["tension"] else "Normal"


def mensual_yahoo(t):
    import yfinance as yf
    df = yf.download(t, start="2015-11-01", interval="1mo", auto_adjust=True, progress=False)
    c = df["Close"]
    if hasattr(c, "columns"):
        c = c.iloc[:, 0]
    c = c.dropna()
    return {d.strftime("%Y-%m"): float(v) for d, v in c.items()}


def medidas(r):
    n = len(r)
    eq, pk, dd = 1.0, 1.0, 0.0
    for x in r:
        eq *= 1 + x
        pk = max(pk, eq)
        dd = min(dd, eq / pk - 1)
    m = sum(r) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in r) / (n - 1)) if n > 1 else 0
    return {"anual": eq ** (12 / n) - 1, "vol": sd * math.sqrt(12), "caida_max": dd, "sharpe": (m * 12) / (sd * math.sqrt(12)) if sd else None, "final": eq}


def estrategia(hist, precios, u):
    """hist: [[mes, p, ...]]; precios: {mes: cierre}. Devuelve filas [mes, ret_bh, ret_est, expo]."""
    P = {h[0]: h[1] for h in hist if h[1] is not None}
    meses = sorted(m for m in precios if m >= INICIO)
    filas, prev = [], None
    for i in range(1, len(meses)):
        m0, m1 = meses[i - 1], meses[i]
        if m0 not in P:
            continue
        e = EXPO[regimen(P[m0], u)]
        rb = precios[m1] / precios[m0] - 1
        coste = COSTE * abs(e - (prev if prev is not None else 1.0))
        filas.append([m1, rb, e * rb - coste, e])
        prev = e
    return filas


def main():
    risk = json.load(open(os.path.join(DATA, "risk.json")))
    out = {"generado": datetime.now(timezone.utc).isoformat(timespec="seconds"), "reglas": "claude/riesgo-f6-reglas.md", "mercados": {}}
    for k, (nombre, etf) in MERC.items():
        h3 = risk["mercados"].get(k, {}).get("h3")
        if not h3 or not h3.get("actual", {}).get("validado"):
            out["mercados"][k] = {"nombre": nombre, "na": "termómetro no validado en esta actualización"}
            continue
        try:
            px = mensual_yahoo(etf)
        except Exception as e:  # noqa: BLE001
            out["mercados"][k] = {"nombre": nombre, "na": f"sin precios de {etf}: {str(e)[:80]}"}
            continue
        f = estrategia(h3["hist"], px, h3["umbrales"])
        if len(f) < 60:
            out["mercados"][k] = {"nombre": nombre, "na": f"solo {len(f)} meses"}
            continue
        bh, es = medidas([x[1] for x in f]), medidas([x[2] for x in f])
        cambios = sum(1 for a, b in zip(f, f[1:]) if a[3] != b[3])
        menos_caida = 1 - es["caida_max"] / bh["caida_max"] if bh["caida_max"] < 0 else 0
        crit = {"caída máxima ≥ 25 % menor": menos_caida >= 0.25, "rentabilidad anual ≥ comprar y mantener − 1 punto": es["anual"] >= bh["anual"] - 0.01}
        eq_b = eq_e = 1.0
        serie = []
        for m, rb, re, e in f:
            eq_b *= 1 + rb
            eq_e *= 1 + re
            serie.append([m, round(eq_b, 4), round(eq_e, 4), e])
        out["mercados"][k] = {"nombre": nombre, "etf": etf, "desde": f[0][0], "hasta": f[-1][0], "meses": len(f), "bh": bh, "est": es,
                              "exposicion_media": sum(x[3] for x in f) / len(f), "cambios": cambios, "menos_caida": menos_caida,
                              "criterios": crit, "aprueba": all(crit.values()), "serie": serie}
        print(f"{nombre}: {len(f)} meses · comprar y mantener {bh['anual'] * 100:+.1f} %/año, caída máx {bh['caida_max'] * 100:.0f} % · "
              f"estrategia {es['anual'] * 100:+.1f} %/año, caída máx {es['caida_max'] * 100:.0f} %, exposición media {out['mercados'][k]['exposicion_media'] * 100:.0f} %, "
              f"{cambios} cambios → {'APRUEBA' if all(crit.values()) else 'no mejora'}", flush=True)
    json.dump(out, open(os.path.join(DATA, "estrategia.json"), "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
