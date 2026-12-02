"""Fase 2 · motor de examen de señales (protocolo fijado en «claude/examen-f2-reglas.md», antes de examinar ninguna señal).

Entrada:
  R      DataFrame semanal (índice = viernes, columnas = empresas) de rentabilidades simples ya ajustadas, con la de salida de bolsa incluida.
  elig   función fecha → conjunto de empresas elegibles ese día (universo + liquidez + calidad), sin mirar el futuro.
  sector función empresa → sector (división SIC).
  señal  función fecha → dict empresa → valor, calculada SOLO con lo publicado hasta esa fecha (más alto = mejor).
Salida: diferencial neto quintil mejor − peor por trimestre y las estadísticas de la regla de aprobado.
"""
import math
import numpy as np
import pandas as pd

COSTE = 0.002          # por lado
Q = 5
NW_LAGS = 4
BOOT_N = 2000
BOOT_BLOQUE = 4        # trimestres
SEMILLA = 7


def fechas_rebalanceo(idx, inicio="2016-04-01"):
    """Primer viernes de enero, abril, julio y octubre desde `inicio` (fechas del índice semanal)."""
    out, vistos = [], set()
    for d in idx:
        if d < pd.Timestamp(inicio) or d.month not in (1, 4, 7, 10):
            continue
        k = (d.year, d.month)
        if k not in vistos:
            vistos.add(k)
            out.append(d)
    return out


def quintiles(vals, sectores):
    """Quintil 1-5 dentro de cada sector (5 = señal más alta). Sectores con menos de 10 empresas: rango global."""
    s = pd.Series(vals, dtype=float).dropna()
    sec = pd.Series({k: sectores(k) for k in s.index})
    q = pd.Series(index=s.index, dtype=float)
    cnt = sec.value_counts()
    peque = set(cnt[cnt < 10].index)
    for g, idx in sec.groupby(sec).groups.items():
        if g in peque:
            continue
        r = s[idx].rank(method="first", pct=True)
        q[idx] = np.ceil(r * Q).clip(1, Q)
    resto = [k for k in s.index if sec[k] in peque]
    if resto:
        r = s[resto].rank(method="first", pct=True)
        q[resto] = np.ceil(r * Q).clip(1, Q)
    return q.astype(int)


def examinar(R, elig, sector, señal, inicio="2016-04-01"):
    idx = R.index
    reb = fechas_rebalanceo(idx, inicio)
    filas, pesos_prev = [], {1: {}, Q: {}}
    for i, d0 in enumerate(reb):
        pos0 = idx.get_loc(d0)
        if pos0 + 1 >= len(idx):
            break
        compra = pos0 + 1                                   # se compra al cierre del viernes siguiente
        venta = idx.get_loc(reb[i + 1]) + 1 if i + 1 < len(reb) and idx.get_loc(reb[i + 1]) + 1 < len(idx) else len(idx) - 1
        if venta <= compra:
            break
        e = elig(d0)
        v = {k: x for k, x in señal(d0).items() if k in e and x is not None and np.isfinite(x)}
        if len(v) < 50:
            continue
        q = quintiles(v, sector)
        tramo = R.iloc[compra + 1: venta + 1]               # rentabilidades de las semanas mantenidas
        ret = {}
        for k in (1, Q):
            miembros = list(q[q == k].index)
            sub = tramo[miembros].fillna(0.0)               # sin precio en una semana = 0 (la salida de bolsa ya va en R)
            ret[k] = float((1 + sub).prod().mean() - 1)
            w = {m: 1 / len(miembros) for m in miembros}
            prev = pesos_prev[k]
            rot = sum(abs(w.get(m, 0) - prev.get(m, 0)) for m in set(w) | set(prev))
            ret[k] -= COSTE * rot
            pesos_prev[k] = w
        todos = tramo[list(v)].fillna(0.0)
        filas.append({"fecha": d0.date().isoformat(), "mejor": ret[Q], "peor": ret[1], "dif": ret[Q] - ret[1],
                      "universo": float((1 + todos).prod().mean() - 1), "n": len(v)})
    return pd.DataFrame(filas)


def newey_west_t(x, lags=NW_LAGS):
    x = np.asarray(x, float)
    n = len(x)
    if n < 8:
        return float("nan")
    m = x.mean()
    e = x - m
    s = (e @ e) / n
    for l in range(1, lags + 1):
        w = 1 - l / (lags + 1)
        s += 2 * w * (e[l:] @ e[:-l]) / n
    return float(m / math.sqrt(s / n)) if s > 0 else float("nan")


def bootstrap_ic(x, n=BOOT_N, bloque=BOOT_BLOQUE, semilla=SEMILLA):
    x = np.asarray(x, float)
    rng = np.random.default_rng(semilla)
    k = math.ceil(len(x) / bloque)
    medias = []
    for _ in range(n):
        ini = rng.integers(0, len(x) - bloque + 1, size=k)
        muestra = np.concatenate([x[i:i + bloque] for i in ini])[:len(x)]
        medias.append(muestra.mean())
    return float(np.percentile(medias, 5)), float(np.percentile(medias, 95))


def p_unilateral(t):
    return 0.5 * math.erfc(t / math.sqrt(2)) if t == t else 1.0


def holm(ps, alfa=0.05):
    """Devuelve los p ajustados por Holm (en el orden de entrada)."""
    orden = sorted(range(len(ps)), key=lambda i: ps[i])
    m, adj, prev = len(ps), [0.0] * len(ps), 0.0
    for r, i in enumerate(orden):
        prev = max(prev, min(1.0, (m - r) * ps[i]))
        adj[i] = prev
    return adj


def resumen(df, n_hipotesis=8, p_ajustado=None):
    x = df["dif"].values
    t = newey_west_t(x)
    p = p_unilateral(t)
    lo, hi = bootstrap_ic(x) if len(x) >= 8 else (float("nan"), float("nan"))
    anios = df.assign(a=df["fecha"].str[:4]).groupby("a")["dif"].apply(lambda s: (1 + s).prod() - 1)
    mitad1 = df[df["fecha"] < "2021-01-01"]["dif"].mean()
    mitad2 = df[df["fecha"] >= "2021-01-01"]["dif"].mean()
    eq = (1 + df["mejor"]).cumprod()
    dd = float((eq / eq.cummax() - 1).min()) if len(eq) else float("nan")
    padj = p_ajustado if p_ajustado is not None else min(1.0, p * n_hipotesis)
    crit = {
        "diferencial > 0": bool(x.mean() > 0),
        "p de Holm < 0,05": bool(padj < 0.05),
        "IC 90 % > 0": bool(lo > 0),
        "≥ 60 % de años positivos": bool((anios > 0).mean() >= 0.6),
        "mismo signo en las dos mitades": bool(np.sign(mitad1) == np.sign(mitad2) == np.sign(x.mean()) and mitad1 != 0),
    }
    return {
        "trimestres": int(len(x)), "dif_medio": float(x.mean()), "dif_anual": float((1 + x.mean()) ** 4 - 1), "t_nw": t, "p": p, "p_holm": padj,
        "ic90": [lo, hi], "anios_pos": float((anios > 0).mean()), "mitades": [float(mitad1), float(mitad2)],
        "sharpe_dif": float(x.mean() / x.std(ddof=1) * 2) if len(x) > 1 and x.std() > 0 else float("nan"),
        "caida_max_mejor": dd, "mejor_vs_universo": float((df["mejor"] - df["universo"]).mean()),
        "criterios": crit, "aprueba": all(crit.values()),
    }


def examinar_cartera(R, elig, cartera, inicio="2016-04-01", minimo=10, hasta=None):
    """Variante fijada para señales discretas (señal 8): cartera con mismo peso frente a todo el universo elegible.
    `cartera(d, elegibles)` → conjunto. `hasta`: última fecha de rebalanceo con datos completos de la señal."""
    idx = R.index
    reb = [d for d in fechas_rebalanceo(idx, inicio) if hasta is None or d <= pd.Timestamp(hasta)]
    filas, prev = [], {}
    for i, d0 in enumerate(reb):
        pos0 = idx.get_loc(d0)
        compra = pos0 + 1
        sig = fechas_rebalanceo(idx, inicio)
        j = sig.index(d0)
        venta = idx.get_loc(sig[j + 1]) + 1 if j + 1 < len(sig) and idx.get_loc(sig[j + 1]) + 1 < len(idx) else len(idx) - 1
        if venta <= compra:
            break
        e = elig(d0)
        c = sorted(cartera(d0, e) & e)
        tramo = R.iloc[compra + 1: venta + 1]
        uni = float((1 + tramo[list(e)].fillna(0.0)).prod().mean() - 1)
        if len(c) < minimo:
            prev = {}
            continue
        w = {m: 1 / len(c) for m in c}
        rot = sum(abs(w.get(m, 0) - prev.get(m, 0)) for m in set(w) | set(prev))
        prev = w
        rc = float((1 + tramo[c].fillna(0.0)).prod().mean() - 1) - COSTE * rot
        filas.append({"fecha": d0.date().isoformat(), "mejor": rc, "peor": uni, "dif": rc - uni, "universo": uni, "n": len(c)})
    return pd.DataFrame(filas)
