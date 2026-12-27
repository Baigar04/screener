"""Escenarios a largo plazo (R3) en Python, idénticos a SCRTesis.escenarios de assets/tesis.js.

Los usa top10.py para ordenar la lista larga en todo el universo. tests/test_escenarios.py comprueba que este motor y el de
la web dan las mismas cifras con los mismos datos (si hay Node disponible). Cualquier cambio de reglas va en los dos a la vez.
"""
import math
import re
from datetime import date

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
    """Ventas y flujo de caja libre por ejercicio. Fase 20: con cuentas de la SEC, flujo = operativo − inversión − pagos en
    acciones (si el ejercicio los da); «s» guarda los pagos en acciones (None si no hay dato); «i» y «deuda», intereses y deuda."""
    fy = (d or {}).get("sec", {}) or {}
    fy = fy.get("fy") if isinstance(fy, dict) else None
    out = []
    if isinstance(fy, list) and len(fy) >= 4:
        for x in sorted(fy, key=lambda z: str(z[0]))[-8:]:
            if len(x) > 8 and _ok(x[2]) and x[2] > 0 and _ok(x[7]) and _ok(x[8]):
                sbc = x[15] if len(x) > 15 and _ok(x[15]) and x[15] >= 0 else None
                out.append({"y": str(x[0])[:4], "v": x[2], "f": x[7] - x[8] - (sbc or 0), "s": sbc,
                            "i": x[16] if len(x) > 16 and _ok(x[16]) and x[16] > 0 else None, "deuda": x[6] if _ok(x[6]) else None})
        if len(out) >= 4:
            return out, "SEC 10-K"
        out = []
    an = (d or {}).get("anual") or {}
    for y in sorted(an):
        a = an[y] or {}
        if _ok(a.get("ventas")) and a["ventas"] > 0 and _ok(a.get("fcf")):
            out.append({"y": y, "v": a["ventas"], "f": a["fcf"], "s": None, "i": None, "deuda": None})
    return out, "Yahoo Finance"


MK_CADUCA = 10   # días: igual que la web (datos del mercado más viejos no se usan)


def _dias(a, b):
    return (date.fromisoformat(str(b)[:10]) - date.fromisoformat(str(a)[:10])).days


def ttm_sec(d, fe):
    """Fase 24: últimos 12 meses con los trimestres de la SEC, si son posteriores al último ejercicio (cierre fe).
    Ventas = suma de los 4 últimos trimestres seguidos; flujo operativo = acumulado del año + ejercicio anterior − acumulado
    del mismo trimestre del año anterior. Devuelve dict o None."""
    q = ((d or {}).get("sec") or {}).get("q") or []
    q = sorted([x for x in q if len(x) > 11 and _ok(x[2]) and x[2] > 0], key=lambda x: str(x[0]))
    if len(q) < 4 or str(q[-1][0]) <= str(fe):
        return None
    u = q[-4:]
    if any(not (75 <= _dias(u[i - 1][0], u[i][0]) <= 105) for i in range(1, 4)):
        return None
    out = {"v": sum(x[2] for x in u), "fin": str(q[-1][0])[:10], "cfo": None}
    last = q[-1]
    prev = next((x for x in q if abs(_dias(x[0], last[0]) - 365) <= 20), None)
    fy = ((d or {}).get("sec") or {}).get("fy") or []
    f0 = next((x for x in fy if str(x[0])[:10] == str(fe)[:10]), None)
    if prev is not None and f0 is not None and _ok(last[11]) and _ok(prev[11]) and len(f0) > 7 and _ok(f0[7]):
        out["cfo"] = last[11] + f0[7] - prev[11]
    return out


def consenso_ok(m, cf, v_ult, hoy):
    """Fase 24: ventas del año en curso y del siguiente según el consenso, solo si la lectura vale (reglas 1 y 2)."""
    if not m or not m.get("f") or _dias(m["f"], hoy) > MK_CADUCA or _dias(m["f"], hoy) < 0:
        return None
    if str(m.get("mon_bpa") or m.get("mon") or "").upper()[:3] != cf:
        return None
    V = m.get("ventas") or {}
    a, b = V.get("0y") or [], V.get("+1y") or []
    v0 = a[0] if len(a) > 3 and _ok(a[0]) and a[0] > 0 and (a[3] or 0) >= 3 else None
    if v0 is None or not (0.5 <= v0 / v_ult <= 3):
        return None
    v1 = b[0] if len(b) > 3 and _ok(b[0]) and b[0] > 0 and (b[3] or 0) >= 3 else None
    return {"v0": v0, "n0": a[3], "g1": (v1 / v0 - 1) * 100 if v1 else None, "n1": b[3] if v1 else None, "f": m["f"]}


def wacc(rf, beta, rows, r, cf, fxm, shares, precio):
    """Fase 20: WACC = E/(D+E)·ke + D/(D+E)·kd·(1−t), acotado 6-14 %. ke = bono + beta × 5 %; kd = intereses / deuda (SEC),
    entre el bono y el bono + 6 puntos, o bono + 2 sin dato; t = 21 % en USD, 25 % en el resto; pesos a valor de mercado."""
    ke = rf + beta * ERP
    last = rows[-1]
    if last.get("i") and last.get("deuda") and last["deuda"] > 0:
        kd, kd_src = _clamp(100 * last["i"] / last["deuda"], rf, rf + 6), "intereses / deuda (SEC)"
    else:
        kd, kd_src = rf + 2, "bono + 2 puntos (sin dato de intereses)"
    t = 21.0 if cf == "USD" else 25.0
    E = precio * shares / fxm
    D = r["deuda"] if _ok(r.get("deuda")) and r["deuda"] > 0 else 0.0
    wE = E / (E + D) if E + D > 0 else 1.0
    w = _clamp(wE * ke + (1 - wE) * kd * (1 - t / 100), 6, 14)
    return {"ke": ke, "kd": kd, "kd_src": kd_src, "t": t, "wE": wE, "wD": 1 - wE, "rf": rf, "beta": beta, "wacc": w}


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


def escenarios(r, d, tipos10=None, fx=None, us10y=None, ez10y=None, hoy=None):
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
    hoy = hoy or date.today().isoformat()
    ms = [x["f"] / x["v"] for x in rows[-5:]]
    ms = [m for m in ms if math.isfinite(m)]
    m_med = _med(ms)
    nd = r["deuda"] - r["caja"] if _ok(r.get("deuda")) and _ok(r.get("caja")) else None
    gs = [(rows[i]["v"] / rows[i - 1]["v"] - 1) * 100 for i in range(1, len(rows))]
    n = len(rows) - 1
    cg = ((rows[n]["v"] / rows[0]["v"]) ** (1 / n) - 1) * 100
    last = (rows[n]["v"] / rows[n - 1]["v"] - 1) * 100
    parts = [x for x in (cg, last) if math.isfinite(x)]
    g_base = _clamp(sum(parts) / len(parts), -5, 25)
    mu = sum(gs) / len(gs)
    sd = math.sqrt(sum((g - mu) ** 2 for g in gs) / (len(gs) - 1)) if len(gs) >= 2 else 5
    sig = _clamp(sd, 3, 10)
    # fase 24 · año base, margen actual y consenso (claude/valoracion2-f24-reglas.md)
    L = rows[n]
    m_ult = L["f"] / L["v"]
    m_ult2 = rows[n - 1]["f"] / rows[n - 1]["v"]
    fe = next((str(x[0])[:10] for x in (((d or {}).get("sec") or {}).get("fy") or []) if str(x[0])[:4] == L["y"]), None) if src == "SEC 10-K" else None
    T = ttm_sec(d, fe) if fe else None
    cons = consenso_ok((d or {}).get("m"), cf, L["v"], hoy)
    if cons:
        v0, base = cons["v0"], {"v": cons["v0"], "src": "año en curso (consenso)", "n": cons["n0"]}
    elif T:
        v0, base = T["v"], {"v": T["v"], "src": "últimos 12 meses (SEC)", "fin": T["fin"]}
    else:
        v0, base = L["v"], {"v": L["v"], "src": f"último ejercicio ({L['y']})"}
    if T and T["cfo"] is not None:
        fy_l = next(x for x in (((d or {}).get("sec") or {}).get("fy") or []) if str(x[0])[:10] == fe)
        capex_s = fy_l[8] / fy_l[2] if _ok(fy_l[8]) else 0.0
        m_act, m_act_src = T["cfo"] / T["v"] - capex_s - ((L["s"] or 0) / L["v"]), "últimos 12 meses (SEC)"
    else:
        m_act, m_act_src = m_ult, f"último ejercicio ({L['y']})"
    trio = [m_act, m_ult, m_ult2]
    mm = sum(trio) / 3
    estable = mm > 0 and all(abs(x - mm) <= 0.25 * abs(mm) for x in trio)
    m_base = m_act if estable else (m_act + m_med) / 2
    if not m_base > 0:
        return {"na": "fcf negativo", "neg": True}
    pool = ms + [m_act]
    m_bear, m_bull = max(min(pool), m_base / 2), min(max(pool), m_base * 1.5)
    ciclico = bool(gs) and min(gs) <= -10 and max(gs) >= 15
    g1 = cons["g1"] if cons and cons["g1"] is not None else None
    def camino(desp):
        if g1 is None:
            return [g_base + desp] * 5
        return [g1 + (g_base - g1) * (i / 4) + desp for i in range(5)]
    rf = tipo10(cf, tipos10, us10y, ez10y)
    beta = _clamp(r["beta"], 0.8, 2) if _ok(r.get("beta")) else 1
    fxm = fxr * (100 if pence else 1)
    W = wacc(rf, beta, rows, r, cf, fxm, shares, precio)
    k = W["wacc"] / 100
    gt = min(2.5, k * 100 - 3) / 100

    def valuep(path, m, V0=None):
        V, pvs, F = (v0 if V0 is None else V0), 0.0, 0.0
        g5 = path[4] / 100
        for t in range(1, 11):
            gg = path[t - 1] / 100 if t <= 5 else g5 + (gt - g5) * ((t - 5) / 5)
            V *= 1 + gg
            F = V * m
            pvs += F / (1 + k) ** t
        ev = pvs + (F * (1 + gt)) / (k - gt) / (1 + k) ** 10
        return ((ev - (nd or 0)) / shares) * fxm

    def value(g, m):
        return valuep([g] * 5, m)

    S = []
    for t, desp, m in (("Bajista", -sig, m_bear), ("Base", 0.0, m_base), ("Alcista", sig, m_bull)):
        path = [min(35, x) if desp > 0 else x for x in camino(desp)]
        px = valuep(path, m)
        S.append({"t": t, "g": path[0], "m": m * 100, "px": px, "up": (px / precio - 1) * 100 if px > 0 else None})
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
    # puente: del método anterior (último ejercicio, mediana de 5 años, sin consenso) al de hoy
    p0 = valuep([g_base] * 5, m_med, L["v"])
    p1 = valuep([g_base] * 5, m_med)
    p2 = valuep([g_base] * 5, m_base)
    p3 = S[1]["px"]
    puente = {"anterior": p0, "base": p1 - p0, "margen": p2 - p1, "consenso": p3 - p2, "hoy": p3}
    con_s = [x for x in rows[-5:] if x["s"] is not None]
    sbc = None
    if con_s:
        m_sin = m_base + _med([x["s"] / x["v"] for x in con_s])
        sbc = {"pct": _med([x["s"] / x["v"] for x in con_s]) * 100, "n": len(con_s), "px_sin": valuep(camino(0.0), m_sin)}
    adq = [rows[i]["y"] for i in range(1, len(rows)) if rows[i]["v"] / rows[i - 1]["v"] - 1 > 0.40]
    m_base_old = m_med
    return {"S": S, "gi": gi, "cg": cg, "n": n, "last": last, "sig": sig, "mBase": m_base * 100, "k": k * 100, "gt": gt * 100,
            "nd": nd, "src": src, "desde": rows[0]["y"], "hasta": rows[n]["y"], "wacc": W, "sbc": sbc, "adq": adq, "gBase": g_base,
            "base": base, "mAct": m_act * 100, "mActSrc": m_act_src, "mUlt": m_ult * 100, "mMed": m_base_old * 100, "estable": estable,
            "ciclico": ciclico, "cons": cons, "camino": camino(0.0), "puente": puente}
