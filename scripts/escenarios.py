"""Escenarios a largo plazo (R3) en Python, idénticos a SCRTesis.escenarios de assets/tesis.js.

Los usa top10.py para ordenar la lista larga en todo el universo. tests/test_escenarios.py comprueba que este motor y el de
la web dan las mismas cifras con los mismos datos (si hay Node disponible). Cualquier cambio de reglas va en los dos a la vez.
"""
import math
import re

ERP = 5.0
FIN = re.compile(r"bank|insurance|capital markets|credit services|asset management|mortgage|financial conglomerates", re.I)
CAPINT = re.compile(r"utilities|real estate|telecom", re.I)


def _clamp(x, a, b):
    return max(a, min(b, x))


def _med(a):
    s = sorted(a)
    n = len(s)
    return s[(n - 1) // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2


def _ok(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def hist_caja(d):
    fy = (d or {}).get("sec", {}) or {}
    fy = fy.get("fy") if isinstance(fy, dict) else None
    out = []
    if isinstance(fy, list) and len(fy) >= 4:
        for x in sorted(fy, key=lambda z: str(z[0]))[-8:]:
            if len(x) > 8 and _ok(x[2]) and x[2] > 0 and _ok(x[7]) and _ok(x[8]):
                out.append({"y": str(x[0])[:4], "v": x[2], "f": x[7] - x[8]})
        if len(out) >= 4:
            return out, "SEC 10-K"
        out = []
    an = (d or {}).get("anual") or {}
    for y in sorted(an):
        a = an[y] or {}
        if _ok(a.get("ventas")) and a["ventas"] > 0 and _ok(a.get("fcf")):
            out.append({"y": y, "v": a["ventas"], "f": a["fcf"]})
    return out, "Yahoo Finance"


def tipo10(moneda, tipos10, us10y=None, ez10y=None):
    c = str(moneda or "").upper()
    c = "GBP" if c[:3] == "GBP" else c
    if c in (tipos10 or {}):
        return tipos10[c]["valor"]
    if c == "EUR" and ez10y is not None:
        return ez10y
    return us10y if us10y is not None else 4.2


def eur_por(c, fx):
    if c == "EUR":
        return 1.0
    x = (fx or {}).get(c) or {}
    s = x.get("serie") or []
    return s[-1][1] if s and _ok(s[-1][1]) and s[-1][1] > 0 else None


def escenarios(r, d, tipos10=None, fx=None, us10y=None, ez10y=None):
    """Devuelve dict con 'na' (motivo) o con S (bajista, base, alcista), gi (crecimiento que descuenta el precio), etc."""
    if FIN.search(r.get("industria") or ""):
        return {"na": "financiera"}
    mp = str(r.get("moneda") or "")
    mf = str(r.get("moneda_fin") or mp)
    pence = mp in ("GBp", "GBX")
    cf, cp = mf.upper()[:3], ("GBP" if pence else mp.upper()[:3])
    fxr = 1.0
    if cf != cp:
        a, b = eur_por(cf, fx), eur_por(cp, fx)
        if not a or not b:
            return {"na": "divisa"}
        fxr = a / b
    rows, src = hist_caja(d)
    if len(rows) < 3:
        return {"na": "historia"}
    shares, precio = r.get("acciones"), r.get("precio")
    if not (_ok(shares) and shares > 0 and _ok(precio) and precio > 0):
        return {"na": "acciones"}
    ms = [x["f"] / x["v"] for x in rows[-5:]]
    ms = [m for m in ms if math.isfinite(m)]
    m_base = _med(ms)
    nd = r["deuda"] - r["caja"] if _ok(r.get("deuda")) and _ok(r.get("caja")) else None
    if not m_base > 0:
        return {"na": "fcf negativo", "neg": True}
    m_bear, m_bull = max(min(ms), m_base / 2), min(max(ms), m_base * 1.5)
    gs = [(rows[i]["v"] / rows[i - 1]["v"] - 1) * 100 for i in range(1, len(rows))]
    n = len(rows) - 1
    cg = ((rows[n]["v"] / rows[0]["v"]) ** (1 / n) - 1) * 100
    last = (rows[n]["v"] / rows[n - 1]["v"] - 1) * 100
    parts = [x for x in (cg, last) if math.isfinite(x)]
    g_base = _clamp(sum(parts) / len(parts), -5, 25)
    mu = sum(gs) / len(gs)
    sd = math.sqrt(sum((g - mu) ** 2 for g in gs) / (len(gs) - 1)) if len(gs) >= 2 else 5
    sig = _clamp(sd, 3, 10)
    g_bear, g_bull = g_base - sig, min(35, g_base + sig)
    rf = tipo10(cf, tipos10, us10y, ez10y)
    beta = _clamp(r["beta"], 0.8, 2) if _ok(r.get("beta")) else 1
    k = _clamp(rf + beta * ERP, 6, 14) / 100
    gt = min(2.5, k * 100 - 3) / 100
    v0, fxm = rows[n]["v"], fxr * (100 if pence else 1)

    def value(g, m):
        V, pvs, F = v0, 0.0, 0.0
        for t in range(1, 11):
            gg = g / 100 if t <= 5 else g / 100 + (gt - g / 100) * ((t - 5) / 5)
            V *= 1 + gg
            F = V * m
            pvs += F / (1 + k) ** t
        ev = pvs + (F * (1 + gt)) / (k - gt) / (1 + k) ** 10
        return ((ev - (nd or 0)) / shares) * fxm

    S = []
    for t, g, m in (("Bajista", g_bear, m_bear), ("Base", g_base, m_base), ("Alcista", g_bull, m_bull)):
        px = value(g, m)
        S.append({"t": t, "g": g, "m": m * 100, "px": px, "up": (px / precio - 1) * 100 if px > 0 else None})
    lo, hi = -30.0, 60.0
    if value(hi, m_base) < precio:
        gi = {"above": True}
    elif value(lo, m_base) > precio:
        gi = {"below": True}
    else:
        for _ in range(70):
            mid = (lo + hi) / 2
            if value(mid, m_base) > precio:
                hi = mid
            else:
                lo = mid
        gi = {"g": (lo + hi) / 2}
    return {"S": S, "gi": gi, "cg": cg, "n": n, "last": last, "sig": sig, "mBase": m_base * 100, "k": k * 100, "gt": gt * 100,
            "nd": nd, "src": src, "desde": rows[0]["y"], "hasta": rows[n]["y"]}
