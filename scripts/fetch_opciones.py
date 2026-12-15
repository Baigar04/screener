"""Fase 18 · Opciones del evento: cuánto movimiento pagan las opciones por los próximos resultados y con qué
probabilidad (neutral al riesgo), con la cadena real leída en sesión de EE. UU.

Reglas fijadas antes de programar: claude/opciones-f18-reglas.md. Método: Natenberg, *Option Volatility and Pricing*,
apéndice B (p. 449): desviaciones = ln(K/F) / (v·√t). Fuente: Yahoo vía yfinance (uso personal).
Flujo propio (.github/workflows/opciones.yml) en sesión de EE. UU.; caché en la rama «opciones». Escribe:
  data/opciones_cache.json     última lectura por valor (rama «opciones»)
  data/opciones_registro.json  foto en los 3 días previos a los resultados y movimiento real después; nunca se reescribe una foto
  data/opciones.json           resumen publicado: cobertura y motivos de descarte
  data/o/<SYM>.json            un fichero por valor con lectura vigente, el que lee la ficha
"""
import json
import math
import os
import re
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch_equities import fecha_momento  # noqa: E402

DATA = Path(__file__).resolve().parents[1] / "data"
NOW = datetime.now(timezone.utc)
TODAY = NOW.date()
FUENTE = "Yahoo Finance vía yfinance (uso personal); cadena leída en sesión de EE. UU."
NY = "America/New_York"
MAX_MIN = float(os.environ.get("OPCIONES_MIN", "30"))
PAUSA = float(os.environ.get("OPCIONES_PAUSA", "1.0"))
SOLO = [s for s in os.environ.get("OPCIONES_SOLO", "").split(",") if s]
VENTANA = 30                 # días hasta los resultados
FOTO_DIAS = 3                # registro: foto en los 3 días previos
DIF_MAX = 0.25               # diferencial ≤ 25 % del punto medio
OI_MIN = 100                 # interés abierto mínimo en la call y la put del straddle
IV_MIN, IV_MAX = 0.05, 3.0   # volatilidad implícita aceptable
CADUCA_HABILES = 1           # una lectura con más de 1 día hábil no se muestra
NIVELES = (5, 10, 15)
LEJOS = 0.01                # si el precio de ejercicio más cercano está a más de un 1 % del precio, se interpola el straddle        # probabilidades para ±5, ±10 y ±15 %
ERRORS = []


def log(*a):
    print(*a, flush=True)


def num(x, nd=4):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return round(v, nd) if math.isfinite(v) else None


def ncdf(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def en_sesion(ahora=None):
    """Sesión regular de EE. UU. con las cotizaciones ya formadas: 10:00-16:00 hora de Nueva York, lunes a viernes.
    15-dic: una lectura lanzada por GitHub a las 9:35 dio compra y venta a 0 en 63 de 77 valores; se exige media hora de sesión."""
    a = pd.Timestamp(ahora or NOW).tz_convert(NY)
    m = a.hour * 60 + a.minute
    return a.weekday() < 5 and 10 * 60 <= m < 16 * 60


def habiles_entre(d1, d2):
    """Días hábiles (lunes a viernes) entre dos fechas, sin contar d1."""
    n, d = 0, d1
    while d < d2:
        d += timedelta(days=1)
        n += d.weekday() < 5
    return n


def elegir_vencimiento(vencs, fecha_res, momento):
    """Primer vencimiento posterior a los resultados; el del mismo día solo si publica antes de abrir o en sesión."""
    for v in sorted(vencs):
        if v > fecha_res or (v == fecha_res and momento in ("a", "s")):
            return v
    return None


def pierna(row):
    """Datos de una opción y si cumple las reglas de fiabilidad del straddle."""
    bid, ask = num(row.get("bid")), num(row.get("ask"))
    oi, iv = num(row.get("openInterest"), 0), num(row.get("impliedVolatility"))
    mid = (bid + ask) / 2 if bid is not None and ask is not None else None
    motivos = []
    if not (bid and bid > 0 and ask and ask > 0):
        motivos.append("sin compra o venta")
    elif (ask - bid) > DIF_MAX * mid:
        motivos.append(f"diferencial {100 * (ask - bid) / mid:.0f} % del punto medio")
    if not (oi and oi >= OI_MIN):
        motivos.append(f"interés abierto {int(oi or 0)} < {OI_MIN}")
    if iv is None or not (IV_MIN <= iv <= IV_MAX):
        motivos.append("volatilidad implícita fuera de rango")
    return {"k": num(row.get("strike")), "bid": bid, "ask": ask, "mid": num(mid), "oi": int(oi) if oi is not None else None,
            "iv": num(iv), "ok": not motivos, "motivos": motivos}


def iv_fiable(row):
    """Volatilidad de una opción fuera del dinero para las probabilidades: compra y venta > 0 y volatilidad en rango."""
    bid, ask, iv = num(row.get("bid")), num(row.get("ask")), num(row.get("impliedVolatility"))
    if bid and bid > 0 and ask and ask > 0 and iv is not None and IV_MIN <= iv <= IV_MAX and (ask - bid) <= 0.5 * (ask + bid):
        return iv
    return None


def prob_encima(K, F, v, t):
    """Natenberg, apéndice B (p. 449): desviaciones = ln(K/F)/(v·√t); probabilidad de acabar por encima = 1 − N(d)."""
    d = math.log(K / F) / (v * math.sqrt(t))
    return 1 - ncdf(d)


def calcular(calls, puts, precio, venc, ahora=None):
    """Straddle en el dinero, movimiento implícito y probabilidades. calls/puts: listas de dicts de la cadena."""
    ahora = pd.Timestamp(ahora or NOW)
    cs = {c["strike"]: c for c in calls if c.get("strike") is not None}
    ps = {p["strike"]: p for p in puts if p.get("strike") is not None}
    comunes = sorted(set(cs) & set(ps))
    if not comunes or not precio:
        return {"fiable": False, "motivos": ["sin precios de ejercicio comunes"]}
    K0 = min(comunes, key=lambda k: abs(k - precio))
    c, p = pierna(cs[K0]), pierna(ps[K0])
    vence = pd.Timestamp(f"{venc} 16:00", tz=NY)
    t = max((vence - ahora.tz_convert(NY)).total_seconds(), 3600) / (365 * 86400)
    out = {"strike": K0, "call": c, "put": p, "t_anios": num(t, 5), "dias": round(t * 365, 1)}
    motivos = [f"call: {m}" for m in c["motivos"]] + [f"put: {m}" for m in p["motivos"]]
    if motivos:
        return {**out, "fiable": False, "motivos": motivos}
    straddle = c["mid"] + p["mid"]
    F = K0 + c["mid"] - p["mid"]              # paridad put-call: precio a plazo implícito (incluye tipos y dividendos)
    v0 = (c["iv"] + p["iv"]) / 2
    if abs(K0 - precio) / precio > LEJOS:
        # 15-dic: con precios de ejercicio espaciados (GIS: 30 con la acción a 31,2) el straddle más cercano lleva valor
        # intrínseco y exagera el movimiento; se interpola entre los dos que rodean al precio, si los dos son fiables
        lo = max((k for k in comunes if k <= precio), default=None)
        hi = min((k for k in comunes if k >= precio), default=None)
        if lo is None or hi is None or lo == hi:
            return {**out, "fiable": False, "motivos": ["sin precios de ejercicio a los dos lados del precio"]}
        pl = [pierna(cs[lo]), pierna(ps[lo]), pierna(cs[hi]), pierna(ps[hi])]
        if not all(x["ok"] for x in pl):
            return {**out, "fiable": False, "motivos": ["precio de ejercicio lejos del precio y sin straddles fiables a los dos lados"]}
        w = (precio - lo) / (hi - lo)
        s_lo, s_hi = pl[0]["mid"] + pl[1]["mid"], pl[2]["mid"] + pl[3]["mid"]
        straddle = (1 - w) * s_lo + w * s_hi
        F = (1 - w) * (lo + pl[0]["mid"] - pl[1]["mid"]) + w * (hi + pl[2]["mid"] - pl[3]["mid"])
        v0 = (1 - w) * (pl[0]["iv"] + pl[1]["iv"]) / 2 + w * (pl[2]["iv"] + pl[3]["iv"]) / 2
        out["interp"] = {"k_lo": lo, "k_hi": hi, "s_lo": num(s_lo, 3), "s_hi": num(s_hi, 3), "w": num(w, 4)}
    probs = []
    for n in NIVELES:
        for sgn in (1, -1):
            K = F * (1 + sgn * n / 100)
            lado = cs if sgn > 0 else ps          # fuera del dinero: calls por encima, puts por debajo
            if lado:
                kk = min(lado, key=lambda k: abs(k - K))
                v = iv_fiable(lado[kk]) if abs(kk - K) <= 0.025 * F else None
            else:
                v = None
            aprox = v is None
            v = v or v0
            pe = prob_encima(K, F, v, t)
            probs.append({"nivel": sgn * n, "K": num(K, 2), "iv": num(v), "aprox": aprox,
                          "prob": num(100 * (pe if sgn > 0 else 1 - pe), 1)})
    return {**out, "fiable": True, "motivos": [], "straddle": num(straddle, 3), "mov": num(100 * straddle / precio, 2),
            "rango": [num(precio * (1 - straddle / precio), 2), num(precio * (1 + straddle / precio), 2)],
            "forward": num(F, 3), "iv_straddle": num(v0), "probs": probs}


def leer(sym, yf):
    t = yf.Ticker(sym)
    info = t.info or {}
    tz = info.get("exchangeTimezoneName")
    ts = info.get("earningsTimestampStart") or info.get("earningsTimestamp")
    if not ts:
        return {"f": NOW.isoformat(timespec="seconds"), "fiable": False, "motivos": ["sin fecha de resultados en la fuente"]}
    fres, mo = fecha_momento(pd.Timestamp(ts, unit="s"), tz)
    base = {"f": NOW.isoformat(timespec="seconds"), "fecha_res": fres, "momento": mo,
            "estimada": bool(info.get("isEarningsDateEstimate"))}
    # 15-dic: tras publicar, la fuente ya da los resultados siguientes (ORCL: de 14-dic a 11-mar) y el straddle a 3 meses
    # no mide el evento; solo se calcula si los resultados caen en los próximos 30 días y aún no han ocurrido
    d = (date.fromisoformat(fres) - TODAY).days
    if not (0 <= d <= VENTANA) or (d == 0 and mo in ("a", "s")):
        return {**base, "fiable": False, "motivos": ["resultados fuera de la ventana de 30 días o ya publicados"]}
    if tz and tz != NY:
        return {**base, "fiable": False, "motivos": ["fuera de EE. UU."]}
    vencs = list(t.options or [])
    if not vencs:
        return {**base, "fiable": False, "motivos": ["sin opciones en la fuente"]}
    venc = elegir_vencimiento(vencs, fres, mo)
    if not venc:
        return {**base, "fiable": False, "motivos": ["ningún vencimiento después de los resultados"]}
    ch = t.option_chain(venc)
    und = getattr(ch, "underlying", None) or {}
    precio = num(und.get("regularMarketPrice")) or num(info.get("regularMarketPrice"))
    res = calcular(ch.calls.to_dict("records"), ch.puts.to_dict("records"), precio, venc)
    return {**base, "venc": venc, "precio": precio, "mon": info.get("currency"), **res}


def cola(filas, cache):
    """Valores de EE. UU. con resultados en ≤ 30 días (o en los 2 pasados, para completar el registro); primero los más cercanos."""
    out = []
    for r in filas:
        f = r.get("resultados")
        if not f or (r.get("region") and r["region"] != "EE. UU."):
            continue
        try:
            d = (date.fromisoformat(f) - TODAY).days
        except ValueError:
            continue
        if -2 <= d <= VENTANA:
            out.append((abs(d), r["sym"]))
    return [s for _, s in sorted(out)]


def reaccion(t, c, f, mo):
    """Igual que reaccionUna de la ficha: movimiento real según el momento de la publicación."""
    k = 0
    while k < len(t) and t[k] < f:
        k += 1
    hay = k < len(t) and t[k] == f
    if mo == "c":
        i = k if hay else k - 1; j = i + 1
    elif mo in ("a", "s"):
        j = k; i = k - 1
    else:
        i = k - 1; j = k + 1 if hay else k
    if i < 0 or j >= len(t) or not c[i] or not c[j]:
        return None
    return round((c[j] / c[i] - 1) * 100, 2)


def registrar(reg, cache, yf=None):
    """Foto en los 3 días previos (una por valor y fecha); movimiento real cuando ya hay la sesión necesaria."""
    hechas = {(x["sym"], x["fecha_res"]) for x in reg}
    nuevas = 0
    for s, c in cache.items():
        if not c.get("fiable") or not c.get("fecha_res") or (s, c["fecha_res"]) in hechas:
            continue
        d = (date.fromisoformat(c["fecha_res"]) - date.fromisoformat(c["f"][:10])).days
        if 0 <= d <= FOTO_DIAS and not (d == 0 and c.get("momento") in ("a", "s")):
            reg.append({"sym": s, "fecha_res": c["fecha_res"], "momento": c["momento"], "foto": c["f"], "venc": c["venc"],
                        "precio": c["precio"], "mov_impl": c["mov"], "iv": c["iv_straddle"], "real": None})
            nuevas += 1
    completados = 0
    if yf is not None:
        for x in reg:
            if x["real"] is not None or date.fromisoformat(x["fecha_res"]) >= TODAY:
                continue
            try:
                h = yf.Ticker(x["sym"]).history(start=str(date.fromisoformat(x["fecha_res"]) - timedelta(days=7)),
                                                end=str(date.fromisoformat(x["fecha_res"]) + timedelta(days=7)), auto_adjust=False)
                t = [d.strftime("%Y-%m-%d") for d in h.index]; cl = [float(v) for v in h["Close"]]
                r = reaccion(t, cl, x["fecha_res"], x["momento"])
                if r is not None:
                    x["real"] = r; x["real_f"] = NOW.isoformat(timespec="seconds"); completados += 1
            except Exception as e:  # noqa: BLE001
                ERRORS.append(f"registro {x['sym']}: {type(e).__name__}: {str(e)[:100]}")
    return nuevas, completados


def resumen(cache, objetivo):
    motivos = {}
    for s in objetivo:
        c = cache.get(s)
        if c and not c.get("fiable"):
            for m in c.get("motivos", [])[:1]:
                clave = re.sub(r"\s*[\d<>%.]+.*$", "", m).strip()      # «call: interés abierto 50 < 100» → «call: interés abierto»
                motivos[clave] = motivos.get(clave, 0) + 1
    leidos = [s for s in objetivo if s in cache]
    return {"con_resultados_30d": len(objetivo), "leidos": len(leidos),
            "fiables": sum(1 for s in leidos if cache[s].get("fiable")), "descartes": dict(sorted(motivos.items(), key=lambda x: -x[1]))}


def vigente(c, hoy=TODAY):
    """Lectura publicable: fiable, de hace como mucho 1 día hábil y de un evento que aún no ha pasado y cae en 30 días."""
    try:
        d = (date.fromisoformat(c["fecha_res"]) - hoy).days
        return bool(c.get("fiable")) and habiles_entre(date.fromisoformat(c["f"][:10]), hoy) <= CADUCA_HABILES and 0 <= d <= VENTANA
    except (KeyError, ValueError, TypeError):
        return False


def main():
    import yfinance as yf
    if not en_sesion() and not os.environ.get("OPCIONES_FUERA_DE_SESION"):
        log("Fuera de la sesión de EE. UU.: la cadena no es fiable (compra y venta a 0). No se lee nada.")
        return
    filas = json.loads((DATA / "universe.json").read_text()).get("filas") or []
    cpath, rpath = DATA / "opciones_cache.json", DATA / "opciones_registro.json"
    cache = json.loads(cpath.read_text()).get("valores", {}) if cpath.exists() else {}
    reg = json.loads(rpath.read_text()).get("registro", []) if rpath.exists() else []
    objetivo = SOLO or cola(filas, cache)
    log(f"Valores de EE. UU. con resultados en ≤ {VENTANA} días: {len(objetivo)} · tope {MAX_MIN} min")
    t0, ok, fallos, esperas, i, conservadas = time.time(), 0, 0, 0, 0, 0
    while i < len(objetivo):
        s = objetivo[i]
        if time.time() - t0 > MAX_MIN * 60:
            log(f"Tope de tiempo: quedan {len(objetivo) - i}")
            break
        try:
            nuevo, viejo = leer(s, yf), cache.get(s)
            if not nuevo.get("fiable") and viejo and viejo.get("fiable") and viejo.get("fecha_res") == nuevo.get("fecha_res") and vigente(viejo):
                conservadas += 1   # 15-dic: una lectura peor no tapa la última fiable del mismo evento
                nuevo = {**viejo, "conservada": True, "motivo_nueva": (nuevo.get("motivos") or [""])[0]}
            cache[s] = nuevo; ok += 1; i += 1
            c = cache[s]   # registro legible por valor (sirve para contrastar con otras fuentes)
            log(f"  {s}: {'fiable' if c.get('fiable') else 'no fiable'} · resultados {c.get('fecha_res')} ({c.get('momento')}) · vence {c.get('venc')} · "
                f"precio {c.get('precio')} · strike {c.get('strike')} · call {(c.get('call') or {}).get('mid')} + put {(c.get('put') or {}).get('mid')} "
                f"= {c.get('straddle')} → ±{c.get('mov')} % · {c.get('f')}{'' if c.get('fiable') else ' · ' + '; '.join(c.get('motivos') or [])}")
            time.sleep(PAUSA)
        except Exception as e:  # noqa: BLE001
            if ("RateLimit" in type(e).__name__ or "Too Many Requests" in str(e)) and esperas < 6:
                esperas += 1; log(f"  límite de la fuente en {s}: espera 90 s ({esperas}/6)"); time.sleep(90); continue
            fallos += 1; i += 1
            if fallos <= 20:
                ERRORS.append(f"{s}: {type(e).__name__}: {str(e)[:120]}")
    nuevas, completados = registrar(reg, cache, yf)
    st = resumen(cache, objetivo)
    log(f"Tiempo {(time.time() - t0) / 60:.1f} min · {ok} leídos, {fallos} con error, {esperas} esperas · {conservadas} lecturas fiables conservadas")
    log(f"Registro: {nuevas} fotos nuevas, {completados} completados, {len(reg)} en total")
    log("Cobertura:", json.dumps(st, ensure_ascii=False))
    for e in ERRORS[:10]:
        log("  ERROR", e)
    gen = NOW.isoformat(timespec="seconds")
    cache = {s: c for s, c in cache.items() if c.get("fecha_res") and c["fecha_res"] >= str(TODAY - timedelta(days=5))}
    cpath.write_text(json.dumps({"generado": gen, "valores": cache}, ensure_ascii=False, separators=(",", ":")))
    rpath.write_text(json.dumps({"generado": gen, "registro": reg}, ensure_ascii=False, separators=(",", ":")))
    out = DATA / "o"; out.mkdir(exist_ok=True)
    for f in out.glob("*.json"):
        f.unlink()
    for s, c in cache.items():
        if vigente(c):
            (out / f"{s.replace('/', '_')}.json").write_text(json.dumps({"sym": s, "fuente": FUENTE, **c}, ensure_ascii=False, separators=(",", ":")))
    (DATA / "opciones.json").write_text(json.dumps({"generado": gen, "fuente": FUENTE, "reglas": "claude/opciones-f18-reglas.md",
                                                    "cobertura": st, "registro": len(reg), "con_dato": len(list(out.glob("*.json"))),
                                                    "errores": ERRORS[:20]}, ensure_ascii=False, indent=1))
    log(f"Escritos opciones.json y {len(list(out.glob('*.json')))} ficheros en data/o")


if __name__ == "__main__":
    main()
