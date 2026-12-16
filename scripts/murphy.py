"""Fase 21 · lectura técnica según Murphy (Análisis técnico de los mercados financieros, ed. española).

Reglas y páginas en claude/murphy-f21-reglas.md. Todo con precios sin ajustar por dividendos (los del gráfico).
Ninguna regla ha demostrado ventaja en nuestro examen: la web lo dice siempre. No es asesoramiento.
"""
import math

import numpy as np
import pandas as pd

PIV = 20          # pivote: máximo o mínimo de ±20 sesiones, el de una corrección intermedia (cap. 4, pp. 79-82)
PIV_MIN = 3       # un extremo reciente vale con 3 sesiones después si nada lo ha superado desde entonces
ANIO = 252        # niveles del último año
FILTRO = 0.03     # ruptura significativa: cierre un 3 % más allá (cap. 4, pp. 90 y 97-98) o dos cierres seguidos
PLANA = 1.0       # media «plana»: menos de ±1 % en 20 sesiones (mercado lateral, cap. 9, p. 240)
RR_MIN = 3.0      # recompensa/riesgo mínimo (cap. 16, p. 419)


_ND = [3]   # decimales de los precios: 3 (5 en valores de menos de 1): con 2, un nivel y el precio de un valor de céntimos salían iguales


def _f(x, nd=None):
    nd = _ND[0] if nd is None else nd
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(x) or math.isinf(x) else round(x, nd)


def rsi(c, n=14):
    d = c.diff()
    up = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    dn = (-d.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    return 100 - 100 / (1 + up / dn)


def pendiente(m, k=20):
    """Cambio de la media en k sesiones, en %."""
    if len(m.dropna()) <= k or not m.iloc[-1 - k] or m.iloc[-1 - k] != m.iloc[-1 - k]:
        return None
    return (m.iloc[-1] / m.iloc[-1 - k] - 1) * 100


def _dir(p):
    return None if p is None else "sube" if p > PLANA else "baja" if p < -PLANA else "plana"


def tendencias(c):
    """Diaria (precio frente a medias de 50 y 200 y su dirección, cap. 9, pp. 228-229) y semanal (media de 40 semanas, p. 240)."""
    P = c.iloc[-1]
    m50, m200 = c.rolling(50).mean(), c.rolling(200).mean()
    p50, p200 = pendiente(m50), pendiente(m200)
    out = {"m50_dir": _dir(p50), "m200_dir": _dir(p200)}
    if m200.iloc[-1] == m200.iloc[-1]:
        if P > m200.iloc[-1] and P > m50.iloc[-1] and (p200 or 0) >= -PLANA:
            out["diaria"] = "alcista"
        elif P < m200.iloc[-1] and P < m50.iloc[-1] and (p200 or 0) <= PLANA:
            out["diaria"] = "bajista"
        else:
            out["diaria"] = "mixta"
    w = c.resample("W-FRI").last().dropna()
    m40 = w.rolling(40).mean()
    if len(m40.dropna()) > 4:
        pw = (m40.iloc[-1] / m40.iloc[-5] - 1) * 100
        out["m40s"] = _f(m40.iloc[-1])
        out["m40s_dir"] = "sube" if pw > 0.5 else "baja" if pw < -0.5 else "plana"
        wc = w.iloc[-1]
        out["semanal"] = ("alcista" if wc > m40.iloc[-1] and pw >= -0.5 else
                          "bajista" if wc < m40.iloc[-1] and pw <= 0.5 else "mixta")
    if p50 is not None and p200 is not None and abs(p50) < PLANA and abs(p200) < PLANA:
        x = (c.iloc[-40:] > m50.iloc[-40:]).astype(int).diff().abs().sum()
        out["lateral"] = bool(x >= 3)   # medias planas y el precio las cruza: las medias fallan (p. 240)
    else:
        out["lateral"] = False
    out["fuerte"] = out.get("diaria") in ("alcista", "bajista") and out.get("diaria") == out.get("semanal")
    return out


def pivotes(h, l, c, k=PIV, desde=0):
    """Máximos y mínimos de reacción confirmados: extremo de k sesiones a cada lado; un extremo reciente vale con
    PIV_MIN sesiones después si nada lo ha superado desde entonces."""
    n, out = len(c), []
    H, L, C = h.values, l.values, c.values
    for i in range(max(k, desde), n - PIV_MIN):
        a, b = i - k, min(n, i + k + 1)
        wh, wl = H[a:b], L[a:b]
        if H[i] == H[i] and H[i] >= np.nanmax(wh):
            out.append({"i": i, "t": "max", "p": float(H[i]), "cierre": float(C[i])})
        if L[i] == L[i] and L[i] <= np.nanmin(wl):
            out.append({"i": i, "t": "min", "p": float(L[i]), "cierre": float(C[i])})
    ult = {}
    for x in out:   # niveles repetidos (techos o suelos planos): se queda el más reciente
        ult[(x["t"], x["p"])] = x
    return sorted(ult.values(), key=lambda x: x["i"])


def niveles(df):
    """Soporte y resistencia más cercanos (cap. 4, pp. 81-82); un nivel roto cambia de papel (pp. 87-89)."""
    h, l, c = df["High"], df["Low"], df["Close"]
    n, P = len(c), float(c.iloc[-1])
    pv = pivotes(h, l, c, desde=max(0, n - ANIO))
    cand = list(pv)
    fecha = lambda i: df.index[i].strftime("%Y-%m-%d")  # noqa: E731

    def nivel(x, lado):
        papel = "máximo" if x["t"] == "max" else "mínimo"
        cambio = (lado == "soporte" and x["t"] == "max") or (lado == "resistencia" and x["t"] == "min")
        return {"p": _f(x["p"]), "cierre": _f(x["cierre"]), "fecha": fecha(x["i"]), "origen": papel, "cambio_papel": cambio,
                "dist": _f((x["p"] / P - 1) * 100, 1),
                "rompe": _f(x["p"] * (1 + FILTRO) if lado == "resistencia" else x["p"] * (1 - FILTRO))}
    arriba = [x for x in cand if x["p"] > P]
    abajo = [x for x in cand if x["p"] < P]
    res = nivel(min(arriba, key=lambda x: x["p"]), "resistencia") if arriba else None
    sop = nivel(max(abajo, key=lambda x: x["p"]), "soporte") if abajo else None
    # último mínimo (máximo) de reacción confirmado por debajo (encima) del precio: romperlo es el primer aviso (pp. 83-84)
    mins = [x for x in pv if x["t"] == "min" and x["p"] < P]
    maxs = [x for x in pv if x["t"] == "max" and x["p"] > P]
    ult_min = max(mins, key=lambda x: x["i"]) if mins else None
    ult_max = max(maxs, key=lambda x: x["i"]) if maxs else None
    # ruptura reciente (últimas 10 sesiones) de un nivel anterior, con la regla del 3 % o de dos cierres (pp. 97-98)
    old = [x for x in pv if x["i"] <= n - 11]
    rc = c.iloc[-10:].values
    rup = None
    ref_h = max((x["p"] for x in old if x["t"] == "max"), default=None)
    ref_l = min((x["p"] for x in old if x["t"] == "min"), default=None)
    antes = float(c.iloc[-11]) if n > 11 else None   # la ruptura es reciente si hace 11 sesiones aún no estaba más allá
    if ref_h and antes is not None and antes <= ref_h and _valida(rc, ref_h, +1):
        rup = {"lado": "alcista", "nivel": _f(ref_h)}
    elif ref_l and antes is not None and antes >= ref_l and _valida(rc, ref_l, -1):
        rup = {"lado": "bajista", "nivel": _f(ref_l)}
    return {"soporte": sop, "resistencia": res, "ruptura": rup,
            "ult_min": {"p": _f(ult_min["p"]), "fecha": fecha(ult_min["i"])} if ult_min else None,
            "ult_max": {"p": _f(ult_max["p"]), "fecha": fecha(ult_max["i"])} if ult_max else None}


def _valida(closes, lvl, sgn):
    """Ruptura válida: un cierre un 3 % más allá o dos cierres seguidos más allá (cap. 4, pp. 97-98)."""
    beyond = [(x - lvl) * sgn > 0 for x in closes]
    if any((x - lvl) * sgn >= abs(lvl) * FILTRO for x in closes):
        return True
    return any(a and b for a, b in zip(beyond, beyond[1:]))


def zigzag(h, l, th):
    """Pivotes con un filtro porcentual th (0,05 = 5 %); el último es provisional."""
    H, L = h.values, l.values
    n = len(H)
    if n < 3:
        return []
    imax, imin = 0, 0
    piv, d, ext = [], 0, None
    for i in range(1, n):
        if d == 0:
            if H[i] > H[imax]:
                imax = i
            if L[i] < L[imin]:
                imin = i
            if H[i] >= L[imin] * (1 + th):
                piv, d, ext = [[imin, float(L[imin]), "min"]], 1, [i, float(H[i]), "max"]
            elif L[i] <= H[imax] * (1 - th):
                piv, d, ext = [[imax, float(H[imax]), "max"]], -1, [i, float(L[i]), "min"]
            continue
        if d == 1:
            if H[i] >= ext[1]:
                ext = [i, float(H[i]), "max"]
            elif L[i] <= ext[1] * (1 - th):
                piv.append(ext)
                d, ext = -1, [i, float(L[i]), "min"]
        else:
            if L[i] <= ext[1]:
                ext = [i, float(L[i]), "min"]
            elif H[i] >= ext[1] * (1 + th):
                piv.append(ext)
                d, ext = 1, [i, float(H[i]), "max"]
    return piv + [ext] if d else []


def retroceso(df, atr_pct):
    """Parte devuelta del último tramo (cap. 4, p. 112). Filtro del tramo: 4 veces la volatilidad diaria, entre 5 % y 20 %."""
    c = df["Close"].iloc[-504:]
    # una vela con el máximo por debajo del cierre (o sin máximo) es un error de la fuente: el cierre también cuenta como extremo
    h = pd.concat([df["High"].iloc[-504:], c], axis=1).max(axis=1)
    l = pd.concat([df["Low"].iloc[-504:], c], axis=1).min(axis=1)
    th = min(0.20, max(0.05, 4 * (atr_pct or 2) / 100))
    pv = zigzag(h, l, th)
    if len(pv) < 3:
        return None
    P = float(c.iloc[-1])
    a, b, e = pv[-3], pv[-2], pv[-1]
    # si el tramo en curso (b→e) es menor que el anterior (a→b), es la corrección de a→b; si no, el tramo es b→e
    if abs(e[1] - b[1]) < abs(b[1] - a[1]):
        ini, fin = a, b
    else:
        ini, fin = b, e
    leg = fin[1] - ini[1]
    if not leg:
        return None
    r = max(0.0, (fin[1] - P) / leg * 100)
    zona = ("sin retroceso" if r < 5 else "menos de un tercio" if r < 33 else "33-50 %" if r <= 50 else
            "50-66 %" if r <= 66 else "más de dos tercios" if r <= 100 else "tramo anulado")
    f = lambda x: df.index[len(df) - len(c) + x[0]].strftime("%Y-%m-%d")  # noqa: E731
    return {"pct": _f(r, 0), "zona": zona, "sube": leg > 0, "filtro": _f(th * 100, 0),
            "desde": [f(ini), _f(ini[1])], "hasta": [f(fin), _f(fin[1])],
            "n33": _f(fin[1] - leg / 3), "n50": _f(fin[1] - leg / 2), "n66": _f(fin[1] - leg * 2 / 3)}


def lectura_rsi(df, fuerte, tend):
    """RSI (14) con umbral 70/30, o 80/20 en tendencia fuerte (cap. 10, p. 266); divergencias = oscilaciones fallidas (pp. 266-269)."""
    c, h, l = df["Close"], df["High"], df["Low"]
    r = rsi(c)
    v = float(r.iloc[-1])
    alto, bajo = (80, 20) if fuerte else (70, 30)
    out = {"v": _f(v, 1), "alto": alto, "bajo": bajo,
           "estado": "sobrecompra" if v > alto else "sobreventa" if v < bajo else "neutral", "div": None}
    n = len(c)
    k, ini = 3, max(0, n - 60)
    R, H, L = r.values, h.values, l.values
    ph = [i for i in range(ini + k, n - k) if H[i] >= H[i - k:i + k + 1].max()]
    pl = [i for i in range(ini + k, n - k) if L[i] <= L[i - k:i + k + 1].min()]
    if len(ph) >= 2:
        p1, p2 = ph[-2], ph[-1]
        if H[p2] > H[p1] and R[p2] < R[p1] and R[p1] > 70:
            valle = R[p1:p2 + 1].min()
            out["div"] = {"tipo": "bajista", "f1": df.index[p1].strftime("%Y-%m-%d"), "f2": df.index[p2].strftime("%Y-%m-%d"),
                          "r1": _f(R[p1], 0), "r2": _f(R[p2], 0), "valle": _f(valle, 0), "confirmada": bool(R[p2:].min() < valle)}
    if out["div"] is None and len(pl) >= 2:
        p1, p2 = pl[-2], pl[-1]
        if L[p2] < L[p1] and R[p2] > R[p1] and R[p1] < 30:
            pico = R[p1:p2 + 1].max()
            out["div"] = {"tipo": "alcista", "f1": df.index[p1].strftime("%Y-%m-%d"), "f2": df.index[p2].strftime("%Y-%m-%d"),
                          "r1": _f(R[p1], 0), "r2": _f(R[p2], 0), "valle": _f(pico, 0), "confirmada": bool(R[p2:].max() > pico)}
    return out


def fuerza(c, ref):
    """Fuerza relativa: cociente precio / referencia, sobre o bajo su media de 50 sesiones y cambio en 3 meses (cap. 17, pp. 446-447)."""
    if ref is None or c is None:
        return None
    x = pd.concat([c, ref], axis=1, join="inner").dropna()
    if len(x) < 70:
        return None
    q = x.iloc[:, 0] / x.iloc[:, 1]
    m = q.rolling(50).mean()
    return {"sube": bool(q.iloc[-1] > m.iloc[-1]), "c3m": _f((q.iloc[-1] / q.iloc[-64] - 1) * 100, 1)}


def plan(P, niv, atr):
    """Recompensa/riesgo para una compra al precio: protección bajo el soporte menos 1 ATR, objetivo la resistencia (cap. 16, pp. 417-419)."""
    s, r = niv.get("soporte"), niv.get("resistencia")
    if not s or not r or not atr:
        return None
    stop = s["p"] - atr
    riesgo, premio = P - stop, r["p"] - P
    if riesgo <= 0:
        return None
    rr = premio / riesgo
    return {"stop": _f(stop), "objetivo": r["p"], "riesgo_pct": _f(riesgo / P * 100, 1), "premio_pct": _f(premio / P * 100, 1),
            "rr": _f(rr, 1), "ok": bool(rr >= RR_MIN)}


def lectura(df, idx=None, sector=None, cadj=None):
    """df: velas diarias sin ajustar y sin splits pendientes (desplit). idx: cierre del índice de su bolsa.
    sector: nivel equiponderado de su sector; cadj: cierres ajustados del valor (para compararlos con el sector)."""
    df = df.dropna(subset=["Close"])
    if len(df) < 210:
        return None
    c, h, l = df["Close"], df["High"], df["Low"]
    tr = pd.concat([h - l, (h - c.shift()).abs(), (l - c.shift()).abs()], axis=1).max(axis=1)
    atr = float(tr.rolling(14).mean().iloc[-1])
    P = float(c.iloc[-1])
    _ND[0] = 3 if P >= 1 else 5
    t = tendencias(c)
    niv = niveles(df)
    out = {"v": 1, "fecha": df.index[-1].strftime("%Y-%m-%d"), "precio": _f(P), "atr": _f(atr), **t, **niv,
           "retro": retroceso(df, atr / P * 100 if P else None),
           "rsi": lectura_rsi(df, t["fuerte"], t.get("diaria")),
           "fr_indice": fuerza(c, idx), "fr_sector": fuerza(cadj if cadj is not None else c, sector),
           "plan": plan(P, niv, atr)}
    return out


def invalidacion(m, veredicto):
    """Nivel cuyo cierre más allá invalida el técnico: el último mínimo (máximo) de reacción (cap. 4, pp. 83-84)."""
    if not m:
        return None
    if veredicto == "Alcista" and m.get("ult_min"):
        return m["ult_min"]["p"]
    if veredicto == "Bajista" and m.get("ult_max"):
        return m["ult_max"]["p"]
    return None
