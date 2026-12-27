#!/usr/bin/env python3
"""Puntuación de oportunidad: seis factores de 0 a 100 por percentil dentro de su sector.

Entradas: data/universe.json, data/smart.json, data/macro.json.
Salidas: data/score.json (factores por valor) y data/score_hist.json (top 20 semanal y su resultado posterior).
La nota final se combina en la web con los pesos que elija el usuario; aquí se guarda también con los pesos por defecto.
"""
import bisect
import json
import time
import os
from datetime import datetime, timezone

DATA = os.path.join(os.path.dirname(__file__), "..", "data")
SITE = os.environ.get("SITE_URL", "https://baigar04.github.io/screener/")
NOW = datetime.now(timezone.utc)
DEFAULT_W = {"calidad": 20, "valor": 20, "crecimiento": 15, "momentum": 20, "smart": 15, "macro": 10}
HZ = {"1m": 21, "3m": 63, "6m": 126, "12m": 252}   # horizontes cerrados (sesiones) para evaluar señales y notas
DAILY_KEEP = 300                                    # fotos diarias de la nota que se conservan (≈ 14 meses de sesiones)
SPLITS = (2, 3, 4, 5, 8, 10, 15, 20, 25, 30, 40, 50)

# Comportamiento típico de cada sector según la fase del ciclo (0-100). Heurística de rotación sectorial, no estimación estadística.
CYCLE = {
    "Expansión": {"Technology": 80, "Industrials": 75, "Consumer Cyclical": 75, "Financial Services": 70, "Basic Materials": 70, "Energy": 60,
                  "Communication Services": 65, "Healthcare": 50, "Real Estate": 55, "Consumer Defensive": 40, "Utilities": 35},
    "Desaceleración": {"Healthcare": 75, "Consumer Defensive": 75, "Utilities": 70, "Technology": 55, "Energy": 60, "Financial Services": 45,
                       "Industrials": 45, "Consumer Cyclical": 40, "Basic Materials": 45, "Communication Services": 55, "Real Estate": 50},
    "Recesión": {"Utilities": 80, "Consumer Defensive": 80, "Healthcare": 75, "Communication Services": 50, "Technology": 40, "Real Estate": 45,
                 "Financial Services": 30, "Industrials": 30, "Consumer Cyclical": 30, "Basic Materials": 30, "Energy": 35},
    "Recuperación": {"Consumer Cyclical": 80, "Financial Services": 75, "Industrials": 75, "Basic Materials": 75, "Technology": 70, "Real Estate": 65,
                     "Energy": 55, "Communication Services": 60, "Healthcare": 45, "Consumer Defensive": 35, "Utilities": 35},
}


def load(name, required=True):
    p = os.path.join(DATA, name)
    if os.path.exists(p):
        return json.load(open(p))
    if required:
        raise SystemExit(f"Falta {name}")
    return None


def remote(name, intentos=3):
    """Último fichero publicado. Fase 28: hasta 3 intentos (60 s cada uno); un fallo puntual de red (27-dic) dejaba el histórico
    semanal en 1 semana y solo lo salvaba la validación."""
    import urllib.request
    for i in range(intentos):
        try:
            with urllib.request.urlopen(SITE + "data/" + name, timeout=60) as r:
                return json.loads(r.read())
        except Exception as e:  # noqa: BLE001
            print(f"  {name}: intento {i + 1} de {intentos} fallido ({str(e)[:80]})", flush=True)
            time.sleep(5 * (i + 1))
    return None


def pct_ranks(pairs):
    """pairs: [(clave, valor)] → {clave: percentil 0-100}, empates con rango medio."""
    vals = sorted((v, k) for k, v in pairs if v is not None)
    n = len(vals)
    out = {}
    if n == 0:
        return out
    i = 0
    while i < n:
        j = i
        while j + 1 < n and vals[j + 1][0] == vals[i][0]:
            j += 1
        r = (i + j) / 2
        for t in range(i, j + 1):
            out[vals[t][1]] = 100.0 if n == 1 else round(100 * r / (n - 1), 1)
        i = j + 1
    return out


def split_safe(q):
    """Los precios publicados no están ajustados: un salto que coincide con un split típico (2:1, 1:10…) cuenta como día sin cambio."""
    if 0.6 < q < 1.6:
        return q
    for k in SPLITS:
        if abs(q * k - 1) < 0.04 or abs(q / k - 1) < 0.04:
            return 1.0
    return q


class Closes:
    """Cierres diarios de data/p/<SYM>.json convertidos en un índice de rentabilidad total (dividendo sumado el día ex)
    sin saltos por splits."""

    def __init__(self, folder):
        self.folder, self.cache = folder, {}

    def get(self, sym):
        if sym not in self.cache:
            t, idx = [], []
            try:
                d = json.load(open(os.path.join(self.folder, sym.replace("/", "_") + ".json")))
                lv, last = 1.0, None
                dv = {x[0]: x[1] for x in ((d.get("ev") or {}).get("div") or []) if x and x[1]}
                for day, c in zip(d.get("t", []), d.get("c", [])):
                    if not c or c <= 0:
                        continue
                    if last:
                        lv *= split_safe((c + dv.get(day, 0.0)) / last)
                    t.append(day)
                    idx.append(lv)
                    last = c
            except Exception:  # noqa: BLE001
                pass
            self.cache[sym] = (t, idx)
        return self.cache[sym]

    def fwd(self, sym, day, h):
        """Rentabilidad de h sesiones desde el último cierre en o antes de «day»; None si el horizonte aún no se ha cerrado."""
        t, idx = self.get(sym)
        i = bisect.bisect_right(t, day) - 1
        if i < 0 or i + h >= len(t):
            return None
        return idx[i + h] / idx[i] - 1


def spearman(pairs):
    """Correlación de rangos de [(x, y)]."""
    if len(pairs) < 3:
        return None
    rx = pct_ranks([(i, x) for i, (x, _) in enumerate(pairs)])
    ry = pct_ranks([(i, y) for i, (_, y) in enumerate(pairs)])
    a = [rx[i] for i in range(len(pairs))]
    b = [ry[i] for i in range(len(pairs))]
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    num = sum((x - ma) * (y - mb) for x, y in zip(a, b))
    den = (sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b)) ** 0.5
    return num / den if den else None


def eval_signals(weeks, closes):
    """Acierto de las señales técnicas a horizontes cerrados: alcista acierta si sube más que el universo en esas
    mismas sesiones; bajista, si sube menos. Solo cuenta un horizonte cuando ya ha transcurrido entero."""
    out = []
    for w in weeks:
        if not w.get("senales"):
            continue
        day = w["fecha"][:10]
        for hn, h in HZ.items():
            ur = [x for x in (closes.fwd(s, day, h) for s in w["precios"]) if x is not None]
            if len(ur) < 20:
                continue
            u = sum(ur) / len(ur)
            for kind in ("Alcista", "Bajista"):
                rs = [x for x in (closes.fwd(s, day, h) for s, (v, _) in w["senales"].items() if v == kind) if x is not None]
                if rs:
                    hits = sum(1 for x in rs if (x > u if kind == "Alcista" else x < u))
                    out.append({"fecha": w["fecha"], "horizonte": hn, "sesiones": h, "tipo": kind, "n": len(rs), "aciertos": round(100 * hits / len(rs), 1),
                                "rent_media": round(100 * sum(rs) / len(rs), 2), "universo": round(100 * u, 2)})
    return out


def previous_snapshot(prev, fday):
    """Foto de la sesión anterior a «fday» a partir del score.json publicado. Si ese fichero es de la misma sesión
    (varias actualizaciones el mismo día), se conserva su propia foto anterior para no comparar el día consigo mismo."""
    if not isinstance(prev, dict) or not prev.get("factores"):
        return None
    pf = prev.get("fecha_precio") or (prev.get("generado") or "")[:10]
    if pf == fday:
        return prev.get("anterior")
    return {"fecha": pf, "factores": prev["factores"], "veredictos": prev.get("veredictos") or {}, "total": prev.get("total_defecto") or {}}


def eval_daily(days, closes):
    """Nota operativa registrada cada día, evaluada tal cual: IC (Spearman) entre la nota y la rentabilidad posterior
    a cada horizonte cerrado, y diferencia del mejor quinto frente al universo."""
    res = {}
    for hn, h in HZ.items():
        ics, q5 = [], []
        for d in days:
            pairs = [(n, r) for s, n in d["nota"].items() if n is not None for r in [closes.fwd(s, d["fecha"], h)] if r is not None]
            if len(pairs) < 40:
                continue
            ic = spearman(pairs)
            if ic is None:
                continue
            ics.append(ic)
            pairs.sort(key=lambda x: -x[0])
            top = pairs[: max(1, len(pairs) // 5)]
            q5.append(sum(r for _, r in top) / len(top) - sum(r for _, r in pairs) / len(pairs))
        res[hn] = {"dias": len(ics), "ic": round(sum(ics) / len(ics), 4) if ics else None,
                   "ic_pos": round(100 * sum(1 for x in ics if x > 0) / len(ics), 1) if ics else None,
                   "q5_vs_universo": round(100 * sum(q5) / len(q5), 2) if q5 else None}
    return res


def by_group(rows, key, fn):
    """Percentil de fn(row) dentro de su sector (o del universo si el sector tiene menos de 8 valores con dato)."""
    allp = pct_ranks([(r["sym"], fn(r)) for r in rows])
    groups = {}
    for r in rows:
        groups.setdefault(r.get(key) or "-", []).append(r)
    out = {}
    for g, rs in groups.items():
        vals = [(r["sym"], fn(r)) for r in rs]
        if sum(1 for _, v in vals if v is not None) >= 8:
            out.update(pct_ranks(vals))
        else:
            out.update({s: allp[s] for s, v in vals if s in allp})
    return out


def neg(x):
    return None if x is None else -x


def mean(xs):
    xs = [x for x in xs if x is not None]
    return round(sum(xs) / len(xs), 1) if xs else None


METODO = "v2 · 14-nov-2026 · factor sin dato = neutral (50); antes se repartía su peso entre los demás y smart money sin dato puntuaba 0 en EE. UU."
NEUTRAL = 50.0
BASICOS = ("calidad", "valor", "crecimiento", "momentum")


def nota(f, w):
    """Nota de ordenación (0-100). Un factor sin dato cuenta como neutral (50) con su peso: no se reparte en silencio
    entre los demás. Sin al menos 3 de los 4 factores básicos no hay nota (no concluyente)."""
    if not f or sum(f.get(k) is not None for k in BASICOS) < 3:
        return None
    den = sum(v for v in w.values() if v)
    if not den:
        return None
    return sum(w[k] * (f[k] if f.get(k) is not None else NEUTRAL) for k in w if w[k]) / den


def cobertura(f, w=None):
    """Porcentaje del peso de la nota que tiene dato real (100 = todos los factores con dato)."""
    w = w or DEFAULT_W
    den = sum(v for v in w.values() if v)
    return round(100 * sum(w[k] for k in w if w[k] and f.get(k) is not None) / den) if den else None


def main():
    U = load("universe.json")
    smart = load("smart.json", False) or {}
    macro = load("macro.json", False) or {}
    rows = U["filas"]
    por = smart.get("por_valor", {})
    for r in rows:
        p = por.get(r["sym"], {"f": [], "c": []})
        buys = sum(1 for x in p["f"] if (x[2] or "").startswith(("Add", "Buy")))
        sells = sum(1 for x in p["f"] if (x[2] or "").startswith("Reduce"))
        cb = sum(1 for x in p["c"] if x[1] == "Compra")
        cs = sum(1 for x in p["c"] if x[1].startswith("Venta"))
        r["_smart"] = len(p["f"]) + 2 * buys - sells + 1.5 * cb - 0.5 * cs if (p["f"] or p["c"]) else 0
        r["_trend"] = (r["precio"] / r["sma200"] - 1) * 100 if r.get("precio") and r.get("sma200") else None
        r["_per_vs"] = r.get("per_vs_sector") if (r.get("per") or 0) > 0 else None

    sub = {
        "roe": by_group(rows, "sector", lambda r: r.get("roe")),
        "mop": by_group(rows, "sector", lambda r: r.get("margen_op")),
        "deu": by_group(rows, "sector", lambda r: neg(r.get("deuda_neta_ebitda"))),
        "per": by_group(rows, "sector", lambda r: neg(r.get("_per_vs"))),
        "ev": by_group(rows, "sector", lambda r: neg(r.get("ev_ebitda_vs_sector"))),
        "pb": by_group(rows, "sector", lambda r: neg(r.get("pb_vs_sector"))),
        "cv": by_group(rows, "sector", lambda r: r.get("crec_ventas")),
        "cb": by_group(rows, "sector", lambda r: r.get("crec_bpa")),
        "r3": pct_ranks([(r["sym"], r.get("r3m")) for r in rows]),
        "r6": pct_ranks([(r["sym"], r.get("r6m")) for r in rows]),
        "tr": pct_ranks([(r["sym"], r.get("_trend")) for r in rows]),
        "sm": pct_ranks([(r["sym"], r["_smart"]) for r in rows]),
    }
    R = macro.get("regimen", {})
    probs = R.get("probabilidades") if R.get("estado") == "ok" else None

    out = {}
    for r in rows:
        s = r["sym"]
        g = lambda k: sub[k].get(s)
        f = {
            "calidad": mean([g("roe"), g("mop"), g("deu")]),
            "valor": mean([g("per"), g("ev"), g("pb")]),
            "crecimiento": mean([g("cv"), g("cb")]),
            "momentum": mean([g("r3"), g("r6"), g("tr")]),
            # Sin superinversores ni operaciones del Congreso (o fuera de EE. UU.): sin dato, que en la nota cuenta como neutral
            "smart": g("sm") if r["_smart"] else None,
            "macro": round(sum(probs[k] / 100 * CYCLE[k].get(r.get("sector"), 50) for k in probs), 1) if probs and r.get("sector") else None,
        }
        out[s] = f
    # nota con pesos por defecto (la web la recalcula con los del usuario)
    tot_r = {r["sym"]: r for r in rows}

    def total(sym, w=DEFAULT_W):
        f, r = out[sym], tot_r[sym]
        t = nota(f, w)
        if t is None:
            return None
        if r.get("veredicto") == "Bajista":
            t = min(t, 60)
        return round(t, 1)
    tot = {s: total(s) for s in out}
    cob = {s: cobertura(out[s]) for s in out}
    top = sorted([s for s in tot if tot[s] is not None], key=lambda s: -tot[s])[:20]

    # registro semanal del top 20 y su resultado posterior
    hist = remote("score_hist.json") or load("score_hist.json", False)
    hist_ok = hist is not None   # fase 28: sin el histórico publicado no se escribe uno nuevo de 1 semana encima
    hist = hist or {"semanas": []}
    price = {r["sym"]: r.get("precio") for r in rows}
    last = hist["semanas"][-1]["fecha"] if hist["semanas"] else None
    if not last or (NOW - datetime.fromisoformat(last)).days >= 7:
        hist["semanas"].append({"fecha": NOW.isoformat(timespec="seconds"), "top": [[s, tot[s], price[s]] for s in top],
                                "precios": {k: v for k, v in price.items() if v},
                                "senales": {r["sym"]: [r["veredicto"], r["precio"]] for r in rows if r.get("veredicto") in ("Alcista", "Bajista") and r.get("precio")}})
        hist["semanas"] = hist["semanas"][-104:]
    lw = hist["semanas"][-1]
    if "senales" not in lw and (NOW - datetime.fromisoformat(lw["fecha"])).days <= 2:
        lw["senales"] = {r["sym"]: [r["veredicto"], r["precio"]] for r in rows if r.get("veredicto") in ("Alcista", "Bajista") and r.get("precio")}
    res = []
    for w in hist["semanas"]:
        tr = [price[s] / p0 - 1 for s, _, p0 in w["top"] if price.get(s) and p0]
        ur = [price[s] / p0 - 1 for s, p0 in w["precios"].items() if price.get(s) and p0]
        res.append({"fecha": w["fecha"], "dias": (NOW - datetime.fromisoformat(w["fecha"])).days, "n": len(tr),
                    "top": round(100 * sum(tr) / len(tr), 2) if tr else None, "universo": round(100 * sum(ur) / len(ur), 2) if ur else None,
                    "valores": [s for s, _, _ in w["top"]]})
    # acierto de las señales técnicas a horizontes cerrados (21/63/126/252 sesiones)
    closes = Closes(os.path.join(DATA, "p"))
    sig = eval_signals(hist["semanas"], closes)

    # foto diaria de la nota operativa (con los pesos por defecto) para evaluarla tal cual, sin reconstrucciones
    daily = remote("score_diario.json") or load("score_diario.json", False) or {"dias": []}
    fday = max((r.get("fecha_precio") or "" for r in rows if "." not in r["sym"]), default="") or NOW.strftime("%Y-%m-%d")
    daily["dias"] = [d for d in daily["dias"] if d["fecha"] != fday] + [{"fecha": fday, "nota": {s: tot[s] for s in tot if tot[s] is not None}}]
    daily["dias"] = sorted(daily["dias"], key=lambda d: d["fecha"])[-DAILY_KEEP:]
    daily["generado"] = NOW.isoformat(timespec="seconds")
    nota_reg = {"desde": daily["dias"][0]["fecha"], "fotos": len(daily["dias"]), "horizontes": eval_daily(daily["dias"], closes)}
    json.dump(daily, open(os.path.join(DATA, "score_diario.json"), "w"), separators=(",", ":"))
    # «qué ha cambiado»: factores y técnico de la sesión anterior (la web recalcula la nota con los pesos del usuario)
    prev = remote("score.json") or {}
    tec = {r["sym"]: r.get("veredicto") for r in rows if r.get("veredicto")}
    anterior = previous_snapshot(prev, fday)
    try:
        lab_v = json.load(open(os.path.join(DATA, "lab.json"))).get("veredicto")
    except Exception:  # noqa: BLE001
        lab_v = None
    json.dump({"generado": NOW.isoformat(timespec="seconds"), "pesos_defecto": DEFAULT_W, "factores": out, "total_defecto": tot, "cobertura_defecto": cob, "metodo": METODO, "veredicto_lab": lab_v,
               "regimen": R.get("dominante"), "ciclo": CYCLE, "historial": res, "senales": sig, "nota_registrada": nota_reg,
               "fecha_precio": fday, "veredictos": tec, "anterior": anterior,
               "metodo": "Cada factor es el percentil (0-100) del valor dentro de su sector; momentum y smart money, dentro de todo el universo. "
                         "Un veredicto técnico bajista limita la nota a 60. Sin al menos 3 de los 4 factores básicos (calidad, valor, crecimiento, momentum) no hay nota. El encaje macro es una heurística de rotación sectorial según el régimen de EE. UU."},
              open(os.path.join(DATA, "score.json"), "w"), ensure_ascii=False, separators=(",", ":"))
    if hist_ok:
        json.dump(hist, open(os.path.join(DATA, "score_hist.json"), "w"), separators=(",", ":"))
    else:
        print("  score_hist.json: no se pudo leer el publicado; no se reescribe (se conserva el último válido)", flush=True)
    print("Puntuación: valores", len(out), "· top 5:", [(s, tot[s]) for s in top[:5]], "· semanas registradas:", len(hist["semanas"]),
          "· señales evaluadas:", len(sig), "· fotos diarias de la nota:", len(daily["dias"]), nota_reg["horizontes"]["1m"])
    print("  muestra", {s: (out[s], tot[s]) for s in ("AAPL", "FN", "SAN.MC") if s in out})


if __name__ == "__main__":
    main()
