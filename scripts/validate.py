#!/usr/bin/env python3
"""Validación previa a publicar: ningún JSON roto o incompleto sustituye a la última versión publicada.

Para cada fichero de data/ comprueba estructura, número de filas (≥ 95 % de la versión publicada), rangos,
monedas y fechas. Si un fichero no pasa, se sustituye por la última versión publicada (que pasó esta misma
validación al publicarse). Si no se puede recuperar, el script termina con error y el workflow no despliega:
la web sigue mostrando la última versión válida.

Uso: python scripts/validate.py   (variables opcionales: SITE_URL, VALIDATE_PREV_DIR para pruebas sin red)
Salida: data/validacion.json con el resultado de cada fichero.
"""
import json
import math
import os
import re
import sys
import urllib.request
from pathlib import Path
from datetime import date, datetime, timedelta, timezone

DATA = os.environ.get("VALIDATE_DATA_DIR") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
SITE = os.environ.get("SITE_URL", "https://baigar04.github.io/screener/")
PREV_DIR = os.environ.get("VALIDATE_PREV_DIR")  # carpeta con la «versión publicada» (pruebas locales)
MIN_RATIO = 0.95
MAX_AGE_DAYS = 5          # «generado» no puede ser más antiguo (fin de semana + festivo)
PRICE_STALE_DAYS = 10     # un precio con más días se considera desfasado
MIN_FRESH_SHARE = 0.80    # al menos el 80 % de los precios deben estar al día
CURRENCY = re.compile(r"^[A-Z]{3}$")
CURRENCY_MINOR = {"GBp", "GBX", "ZAc", "ILA"}
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}")


class Invalid(Exception):
    pass


def now():
    return datetime.now(timezone.utc)


def check(cond, msg):
    if not cond:
        raise Invalid(msg)


def finite(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def num_or_none(x):
    return x is None or finite(x)


def parse_dt(s):
    d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def check_generado(d, name, max_days=MAX_AGE_DAYS):
    check(isinstance(d, dict), f"{name}: no es un objeto JSON")
    check("generado" in d, f"{name}: falta «generado»")
    try:
        g = parse_dt(d["generado"])
    except Exception:  # noqa: BLE001
        raise Invalid(f"{name}: «generado» no es una fecha ISO ({d['generado']!r})") from None
    check(g <= now() + timedelta(hours=1), f"{name}: «generado» está en el futuro ({d['generado']})")
    check(now() - g <= timedelta(days=max_days), f"{name}: «generado» tiene más de {max_days} días ({d['generado']})")
    return g


def check_ratio(n, prev_n, what):
    if prev_n:
        check(n >= MIN_RATIO * prev_n, f"{what}: {n} filas frente a {prev_n} publicadas (< {int(MIN_RATIO * 100)} %)")


def check_date(s, what, ref, fut_days=1):
    check(isinstance(s, str) and DATE.match(s), f"{what}: fecha no válida ({s!r})")
    check(s[:10] <= (ref + timedelta(days=fut_days)).strftime("%Y-%m-%d"), f"{what}: fecha en el futuro ({s})")


# ------------------------------------------------------------------ reglas por fichero
def v_macro(d, prev):
    check_generado(d, "macro.json")
    S = d.get("series")
    check(isinstance(S, dict) and S, "macro.json: sin series")
    ok = [s for s in S.values() if isinstance(s, dict) and s.get("estado") == "ok"]
    check(len(ok) >= 1, "macro.json: ninguna serie al día")
    for s in ok:
        check(finite(s.get("valor")), f"macro.json: {s.get('id')} con valor no numérico ({s.get('valor')!r})")
        if s.get("no_actualizada"):   # B2: dato anterior mantenido, como mucho 14 días (+1 de margen)
            check_date(s.get("sin_actualizar_desde"), f"macro.json: {s.get('id')} sin actualizar", now())
            check((now().date() - datetime.strptime(s["sin_actualizar_desde"][:10], "%Y-%m-%d").date()).days <= 15,
                  f"macro.json: {s.get('id')} lleva más de 15 días sin actualizar")
        check_date(s.get("fecha_dato"), f"macro.json: {s.get('id')}", now(), fut_days=40)  # algunos datos llevan fecha de fin de periodo
    if prev:
        pok = sum(1 for s in (prev.get("series") or {}).values() if isinstance(s, dict) and s.get("estado") == "ok")
        check_ratio(len(ok), pok, "macro.json (series al día)")
    R = d.get("regimen") or {}
    if R.get("estado") == "ok":
        p = R.get("probabilidades") or {}
        check(p and all(finite(v) and 0 <= v <= 100 for v in p.values()), "macro.json: pesos del régimen fuera de 0-100")
    return f"{len(ok)}/{len(S)} series al día"


MAX_CUARENTENA = 0.005   # fase 10: más del 0,5 % de valores con datos rotos = fallo general → se rechaza el fichero


def fila_universe(r, g):
    """Comprueba un valor; devuelve {campo: motivo} con los campos rotos (fase 10, cuarentena)."""
    malos = {}
    px = r.get("precio")
    if not (px is None or (finite(px) and px > 0)):
        malos["precio"] = f"precio no válido ({px!r})"
    for k, lim in (("mcap", 1e16), ("mcap_usd", 1e14), ("acciones", 1e14)):   # mcap en moneda local: wones y yenes llegan a 10^15
        v = r.get(k)
        if not (v is None or (finite(v) and 0 <= v < lim)):
            malos[k] = f"{k} fuera de rango ({v!r})"
    for k in ("per", "pb", "ev_ebitda", "roe", "margen_op", "crec_ventas", "r1d", "r1m", "r3m", "r6m", "r1a", "sma50", "sma200", "deuda_neta_ebitda"):
        if not num_or_none(r.get(k)):
            malos[k] = f"{k} no numérico ({r.get(k)!r})"
    v = r.get("rsi")
    if not (v is None or (finite(v) and 0 <= v <= 100)):
        malos["rsi"] = f"RSI fuera de 0-100 ({v!r})"
    v = r.get("vol3m")
    if not (v is None or (finite(v) and 0 <= v <= 1000)):
        malos["vol3m"] = f"volatilidad fuera de rango ({v!r})"
    m = r.get("moneda")
    if not (m is None or (isinstance(m, str) and (CURRENCY.match(m) or m in CURRENCY_MINOR))):
        malos["moneda"] = f"moneda no válida ({m!r})"
    if px is not None and "precio" not in malos:
        try:
            check_date(r.get("fecha_precio"), "fecha_precio", g)
        except Invalid as e:
            malos["fecha_precio"] = str(e)
    return malos


def v_universe(d, prev):
    g = check_generado(d, "universe.json")
    F = d.get("filas")
    check(isinstance(F, list) and F, "universe.json: sin filas")
    syms = [r.get("sym") for r in F if isinstance(r, dict)]
    check(len(syms) == len(F) and all(isinstance(s, str) and s for s in syms), "universe.json: filas sin símbolo")
    check(len(set(syms)) == len(syms), "universe.json: símbolos duplicados")
    if prev:
        check_ratio(len(F), len(prev.get("filas") or []), "universe.json")
    cuarentena = {}
    for r in F:
        malos = fila_universe(r, g)
        if malos:
            cuarentena[r["sym"]] = malos
    check(len(cuarentena) <= MAX_CUARENTENA * len(F),
          f"universe.json: {len(cuarentena)} valores con datos rotos (más del {MAX_CUARENTENA:.1%}; p. ej. "
          + "; ".join(f"{s}: {', '.join(m.values())}" for s, m in list(cuarentena.items())[:3]) + ")")
    for r in F:   # cuarentena: se quita el dato roto y se marca el valor
        malos = cuarentena.get(r["sym"])
        if not malos:
            continue
        campos = set(malos)
        if campos & {"precio", "fecha_precio"}:
            campos |= {"precio", "fecha_precio"}
        for k in campos:
            r[k] = None
        r["dudoso"] = sorted(campos)
    if cuarentena:
        d["cuarentena"] = {s: "; ".join(m.values()) for s, m in cuarentena.items()}
    mur = v_murphy(F)
    fresh = with_px = 0
    for r in F:
        px = r.get("precio")
        if px is not None:
            with_px += 1
            if (g.date() - datetime.fromisoformat(r["fecha_precio"][:10]).date()).days <= PRICE_STALE_DAYS:
                fresh += 1
    check(with_px > 0, "universe.json: ningún valor con precio")
    check(fresh >= MIN_FRESH_SHARE * with_px, f"universe.json: solo {fresh} de {with_px} precios con menos de {PRICE_STALE_DAYS} días")
    extra = f" · en cuarentena {len(cuarentena)}: " + ", ".join(f"{s} ({m})" for s, m in d["cuarentena"].items()) if cuarentena else ""
    return f"{len(F)} valores · {fresh}/{with_px} precios al día · {mur}{extra}"


def murphy_errores(m, r, velas):
    """Fase 21: la lectura de Murphy de un valor cuadra con su precio y con sus velas publicadas (data/p)."""
    e = []
    P = m.get("precio")
    if not finite(P) or not finite(r.get("precio")) or abs(P - r["precio"]) > max(0.011, abs(r["precio"]) * 1e-4):
        e.append(f"precio {P!r} distinto del universo {r.get('precio')!r}")
    S, R = m.get("soporte"), m.get("resistencia")
    if S and not (finite(S.get("p")) and S["p"] < (P or 0)):
        e.append(f"soporte {S.get('p')!r} no queda por debajo del precio {P}")
    if R and not (finite(R.get("p")) and R["p"] > (P or 0)):
        e.append(f"resistencia {R.get('p')!r} no queda por encima del precio {P}")
    if velas:
        idx = {t: i for i, t in enumerate(velas["t"])}
        for nom, x in (("soporte", S), ("resistencia", R)):
            if not x:
                continue
            i = idx.get(x.get("fecha"))
            serie = velas["h"] if x.get("origen") == "máximo" else velas["l"]
            if i is None or serie[i] is None or abs(serie[i] - x["p"]) > max(0.011, abs(x["p"]) * 1e-4):
                e.append(f"{nom} {x.get('p')} no coincide con la vela del {x.get('fecha')} ({None if i is None else serie[i]})")
            elif velas["c"][i] is None or abs(velas["c"][i] - x.get("cierre", -1)) > max(0.011, abs(x["p"]) * 1e-4):
                e.append(f"{nom}: cierre del {x.get('fecha')} distinto de la vela")
    t = m.get("retro")
    if t and not (finite(t.get("pct")) and 0 <= t["pct"] <= 150):
        e.append(f"retroceso fuera de rango ({t.get('pct')!r})")
    q = (m.get("rsi") or {}).get("v")
    if q is not None and not (finite(q) and 0 <= q <= 100):
        e.append(f"RSI fuera de 0-100 ({q!r})")
    pl = m.get("plan")
    if pl and not (finite(pl.get("stop")) and pl["stop"] < (P or 0) and finite(pl.get("rr")) and pl["rr"] >= 0):
        e.append("plan con protección por encima del precio")
    return e


def v_murphy(F):
    """Fase 21: revisa la lectura de Murphy de todo el universo (data/t) contra sus velas (data/p). Un valor que no cuadra
    pierde la lectura (cuarentena); si fallan más del 0,5 %, es un error general y se rechaza el universo."""
    tdir, pdir = os.path.join(DATA, "t"), os.path.join(DATA, "p")
    if not os.path.isdir(tdir):
        return "sin fichas"
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import pandas as pd
        from velas import desplit   # las mismas velas sin splits pendientes con las que se calculó la lectura
    except Exception:  # noqa: BLE001
        desplit = pd = None
    n = con = 0
    malos = {}
    for r in F:
        f = os.path.join(tdir, r["sym"].replace("/", "_") + ".json")
        if not os.path.exists(f):
            continue
        try:
            d = json.load(open(f, encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        m = d.get("murphy")
        n += 1
        if not m:
            continue
        con += 1
        velas = None
        fp = os.path.join(pdir, r["sym"].replace("/", "_") + ".json")
        if os.path.exists(fp):
            try:
                v = json.load(open(fp, encoding="utf-8"))
                velas = {k: v[k] for k in ("t", "h", "l", "c")}
                if desplit is not None:
                    df = pd.DataFrame({"High": v["h"], "Low": v["l"], "Close": v["c"]}, dtype=float)
                    ds = desplit(df)
                    velas = {"t": v["t"], "h": [None if x != x else x for x in ds["High"]], "l": [None if x != x else x for x in ds["Low"]],
                             "c": [None if x != x else x for x in ds["Close"]]}
            except Exception:  # noqa: BLE001
                velas = None
        err = murphy_errores(m, r, velas)
        if err:
            malos[r["sym"]] = err
            d.pop("murphy", None)
            json.dump(d, open(f, "w", encoding="utf-8"), separators=(",", ":"))
            r["soporte"] = r["resistencia"] = None
    check(len(malos) <= MAX_CUARENTENA * max(con, 1),
          f"Murphy: {len(malos)} de {con} lecturas no cuadran con sus velas (p. ej. " + "; ".join(f"{s}: {e[0]}" for s, e in list(malos.items())[:3]) + ")")
    return f"Murphy {con - len(malos)}/{n} lecturas cuadran con sus velas" + (f" (sin lectura: {', '.join(list(malos)[:5])})" if malos else "")


def v_sectors(d, prev):
    check_generado(d, "sectors.json")
    st = (d.get("stats") or {}).get("Todos") or {}
    check(isinstance(st.get("sector"), dict) and st["sector"], "sectors.json: sin estadísticas por sector")
    if prev and len(st["sector"]) < 11:   # 11 sectores GICS: por encima no hay pérdida (la versión publicada pudo tener nombres duplicados)
        check_ratio(len(st["sector"]), len(((prev.get("stats") or {}).get("Todos") or {}).get("sector") or {}), "sectors.json (sectores)")
    return f"{len(st['sector'])} sectores"


def v_score(d, prev):
    check_generado(d, "score.json")
    F, T = d.get("factores"), d.get("total_defecto")
    check(isinstance(F, dict) and F and isinstance(T, dict), "score.json: sin factores")
    if prev:
        check_ratio(len(F), len(prev.get("factores") or {}), "score.json")
    for s, f in F.items():
        check(isinstance(f, dict), f"score.json: {s} sin factores")
        for k, v in f.items():
            check(v is None or (finite(v) and 0 <= v <= 100), f"score.json: {s}.{k} fuera de 0-100 ({v!r})")
        t = T.get(s)
        check(t is None or (finite(t) and 0 <= t <= 100), f"score.json: nota de {s} fuera de 0-100 ({t!r})")
    return f"{len(F)} valores puntuados"


def v_score_hist(d, prev):
    W = d.get("semanas") if isinstance(d, dict) else None
    check(isinstance(W, list), "score_hist.json: sin «semanas»")
    if prev:
        check(len(W) >= min(len(prev.get("semanas") or []), 104) - 1, "score_hist.json: ha perdido semanas registradas")
    for w in W:
        check_date(w.get("fecha"), "score_hist.json: semana", now())
    return f"{len(W)} semanas"


def v_score_daily(d, prev):
    W = d.get("dias") if isinstance(d, dict) else None
    check(isinstance(W, list) and W, "score_diario.json: sin «dias»")
    if prev:
        check(len(W) >= len(prev.get("dias") or []) - 1, "score_diario.json: ha perdido fotos diarias")
    for w in W:
        check_date(w.get("fecha"), "score_diario.json: foto", now())
        check(isinstance(w.get("nota"), dict), "score_diario.json: foto sin notas")
    return f"{len(W)} fotos diarias"


def v_amplitud(d, prev):
    check_generado(d, "amplitud.json")
    R = d.get("regiones")
    check(isinstance(R, dict) and R, "amplitud.json: sin regiones")
    for k, a in R.items():
        for f in ("sobre_sma50", "sobre_sma200"):
            v = a.get(f)
            check(v is None or (finite(v) and 0 <= v <= 100), f"amplitud.json: {k}.{f} fuera de 0-100 ({v!r})")
        check(isinstance(a.get("hist"), list) and a["hist"], f"amplitud.json: {k} sin histórico")
    return ", ".join(f"{k}: {a.get('sobre_sma50')} % > SMA50" for k, a in R.items())


def v_risk(d, prev):
    check_generado(d, "risk.json")
    M = d.get("mercados") or {}
    check(len(M) >= 6, f"risk.json: solo {len(M)} bolsas con termómetro")
    for k, T in M.items():
        a = T.get("actual") or {}
        check(finite(a.get("p")) and 0 <= a["p"] <= 100, f"risk.json {k}: probabilidad fuera de 0-100 ({a.get('p')!r})")
        check(finite(a.get("base")) and 0 < a["base"] < 100, f"risk.json {k}: tasa base no válida")
        check(isinstance(T.get("hist"), list) and len(T["hist"]) >= 36, f"risk.json {k}: histórico corto")
        check(sum(1 for s in T.get("senales") or [] if s.get("modelo")) >= 5, f"risk.json {k}: menos de 5 señales en el modelo")
        L = T.get("lectura") or {}
        check(len(L.get("termometro") or []) == 3 and (L.get("conjunta") or {}).get("conclusion"), f"risk.json {k}: sin lectura")
        for s in T.get("senales") or []:
            check(s.get("fuente") and s.get("ultimo", {}).get("fecha"), f"risk.json {k}: señal {s.get('k')} sin fuente o fecha")
    if prev and prev.get("mercados"):
        check(len(M) >= len(prev["mercados"]) - 2, "risk.json: ha perdido bolsas")
    v = sum(1 for T in M.values() if T["actual"].get("validado"))
    return f"{len(M)} bolsas · {v} validadas · " + " · ".join(f"{T['nombre']} {T['actual']['p']} %" for T in list(M.values())[:4])


def v_geo(d, prev):
    check_generado(d, "geo.json")
    g = d.get("global") or {}
    check(finite(g.get("valor")) and g["valor"] > 0, "geo.json: GPR global no válido")
    check(len((d.get("mensual") or {}).get("global") or []) >= 300, "geo.json: serie mensual corta")
    check(len(d.get("paises") or []) >= 20, "geo.json: menos de 20 países")
    check((d.get("lectura") or {}).get("conclusion"), "geo.json: sin lectura conjunta")
    for r in d.get("rearme") or []:
        check(r.get("fuente") and r.get("url"), "geo.json: cifra de rearme sin fuente")
    return f"GPR {g.get('valor')} (p{g.get('pct')}) · {len(d.get('paises') or [])} países · {len(d.get('pistas') or [])} pistas · {len(d.get('sens_valores') or {})} valores"


def v_stress(d, prev):
    check_generado(d, "stress.json")
    E, I, V = d.get("escenarios") or [], d.get("indices") or {}, d.get("valores") or {}
    check(len(E) >= 10, "stress.json: faltan escenarios")
    check(len(I) >= 8, "stress.json: menos de 8 bolsas")
    for k, x in I.items():
        check(len(x.get("v") or []) == len(E), f"stress.json: {k} sin todos los escenarios")
        c = (x.get("v") or [None])[0]
        check(c is None or (finite(c) and -90 < c < 10), f"stress.json: 2008 imposible en {k}")
    if prev:
        check(len(V) >= 0.8 * len(prev.get("valores") or {}), "stress.json: ha perdido muchos valores")
    for s, x in list(V.items())[:4000]:
        check(len(x.get("v") or []) == len(E) and all(v is None or (finite(v) and -100 < v < 400) for v in x["v"]), f"stress.json: valores imposibles en {s}")
    # fase 16: cada crisis estimada (no cotizaba) debe ser exactamente beta × caída de su bolsa; cuenta en todo el universo
    nest, malas = 0, []
    for s, x in V.items():
        ref = (I.get(x.get("m")) or {}).get("v") or []
        for j, q in enumerate(x.get("q") or []):
            if q == 0.5 and j < len(ref) and ref[j] is not None and x.get("b") is not None and x["v"][j] is not None and ref[j] > -100:
                nest += 1
                est = (math.exp(x["b"] * math.log(1 + ref[j] / 100)) - 1) * 100
                if abs(est - x["v"][j]) > 1.5:
                    malas.append(s)
    check(not malas, f"stress.json: {len(malas)} crisis estimadas que no cuadran con beta × su bolsa ({', '.join(malas[:5])})")
    print(f"     stress.json: {nest} crisis estimadas (no cotizaba), todas = beta × caída de su bolsa" if not malas else "", flush=True)
    for e in E:
        check(e.get("base"), f"stress.json: escenario {e.get('id')} sin base del cálculo")
        check(not str(e.get("etiqueta") or e.get("nombre") or "").startswith("Capex"), f"stress.json: escenario {e.get('id')} con nombre que no dice lo que mide")
    for c, t in (d.get("tipos10") or {}).items():
        check(finite(t.get("valor")) and -1 < t["valor"] < 25 and t.get("fuente"), f"stress.json: bono a 10 años imposible en {c}")
    return f"{len(E)} escenarios · {len(I)} bolsas · {len(V)} valores · {len((d.get('divisas') or {}).get('fx') or {})} divisas"


def v_prob(d, prev):
    check_generado(d, "prob.json")
    M, V = d.get("mercados") or {}, d.get("valores") or {}
    check(len(M) >= 5, "prob.json: menos de 5 mercados")
    for k, m in M.items():
        x = m.get("examen") or {}
        check(finite(x.get("skill")) and finite(x.get("ece")) and isinstance(x.get("validado"), bool), f"prob.json: examen incompleto en {k}")
        check(not x.get("validado") or (x["skill"] >= 3 and x["ece"] < 10 and x.get("meses", 0) >= 60), f"prob.json: {k} validado sin cumplir el criterio")
    if prev:
        check(len(V) >= 0.7 * len(prev.get("valores") or {}), "prob.json: ha perdido muchos valores")
    for s, v in list(V.items())[:6000]:
        check(isinstance(v, list) and len(v) == 6 and all(finite(x) and 0 <= x <= 100 for x in v[:3]) and v[1] <= v[2], f"prob.json: valor imposible en {s}")
    return f"{len(M)} mercados · {sum(1 for m in M.values() if (m.get('examen') or {}).get('validado'))} validados · {len(V)} valores"


def v_estrategia(d, prev):
    check_generado(d, "estrategia.json")
    M = [m for m in (d.get("mercados") or {}).values() if not m.get("na")]
    check(len(M) >= 1, "estrategia.json: ninguna bolsa con resultado")
    for m in M:
        check(m.get("meses", 0) >= 60 and -1 < m["bh"]["caida_max"] <= 0 and -1 < m["est"]["caida_max"] <= 0, f"estrategia.json: {m.get('nombre')} con datos imposibles")
    return " · ".join(f"{m['nombre']}: {'mejora' if m['aprueba'] else 'no mejora'}" for m in M)


def v_fuentes(d, prev):
    check_generado(d, "fuentes.json")
    F = d.get("fuentes") or []
    check(len(F) >= 20, f"fuentes.json: solo {len(F)} fuentes")
    check(d.get("ok", 0) >= d.get("total", 1) * 0.6, f"fuentes.json: solo responden {d.get('ok')} de {d.get('total')}")
    for f in F:
        check(f.get("nivel") in ("A", "B", "C") and f.get("web"), f"fuentes.json: fuente sin nivel o web ({f.get('id')})")
        for it in f.get("items") or []:
            check(len(it) == 4 and str(it[2]).startswith("http"), f"fuentes.json: pieza mal formada en {f.get('id')}")
    return f"{d.get('ok')} de {d.get('total')} fuentes responden · vídeo general: {(d.get('video_semana') or {}).get('general', {}) and 'sí' or 'no'}"


def v_red(d, prev):
    check_generado(d, "red.json")
    G = d.get("gigantes") or []
    check(len(G) == 7, f"red.json: {len(G)} gigantes en vez de 7")
    n = 0
    for g in G:
        syms = [p.get("sym") for p in g.get("proveedores") or []]
        check(len(set(syms)) == len(syms) and g.get("sym") not in syms, f"red.json: proveedores repetidos o el propio gigante en {g.get('sym')}")
        for p in g.get("proveedores") or []:
            n += 1
            check(finite(p.get("pct")) and 10 <= p["pct"] <= 100 and p.get("frase") and p.get("url"), f"red.json: enlace imposible {g.get('sym')}-{p.get('sym')}")
    if prev:
        pn = sum(len(g.get("proveedores") or []) for g in prev.get("gigantes") or [])
        check(n >= pn * 0.5, f"red.json: pierde más de la mitad de los enlaces ({pn} → {n})")
    return f"{n} enlaces · {d.get('n_leidos')} 10-K leídos · pendientes {d.get('pendientes')}"


def v_radar(d, prev):
    check_generado(d, "radar.json")
    T = d.get("temas") or []
    check(len(T) >= 10, f"radar.json: solo {len(T)} temas")
    con = [t for t in T if t.get("fase")]
    check(len(con) >= 8, f"radar.json: solo {len(con)} temas con fase")
    for t in T:
        check(t.get("fase") in (None, "Euforia", "Agotamiento", "Aceleración", "Incipiente", "Reposo"), f"radar.json: fase desconocida en {t.get('id')}")
        check(t.get("semaforo") in (None, "Verde", "Ámbar", "Rojo"), f"radar.json: semáforo desconocido en {t.get('id')}")
        check(t.get("nivel") is None or 0 <= t["nivel"] <= 100, f"radar.json: nivel imposible en {t.get('id')}")
        check(t.get("r26") is None or -100 < t["r26"] < 1000, f"radar.json: cesta imposible en {t.get('id')}")
        check(len(set(t.get("cesta") or [])) == len(t.get("cesta") or []), f"radar.json: cesta con repetidos en {t.get('id')}")
    if prev:
        check(len(con) >= len([t for t in prev.get("temas") or [] if t.get("fase")]) - 3, "radar.json: pierde más de 3 temas con fase")
    return f"{len(T)} temas · {len(con)} con fase · " + ", ".join(f"{t['nombre']}: {t['fase']}" for t in con[:4]) + "…"


def v_top10(d, prev):
    check_generado(d, "top10.json")
    L = d.get("listas") or {}
    check(set(L) & {"corto", "medio", "largo"}, "top10.json: sin listas")
    for k, x in L.items():
        it = x.get("items") or []
        check(len(it) <= 10 and len({i.get("sym") for i in it}) == len(it), f"top10.json: lista {k} con más de 10 o repetidos")
        sec = {}
        for i in it:
            sec[i.get("sector")] = sec.get(i.get("sector"), 0) + 1
        check(all(v <= 3 for v in sec.values()), f"top10.json: lista {k} con más de 3 por sector")
    ex = (L.get("corto") or {}).get("examen") or {}
    if ex.get("aprueba"):
        check(ex.get("media", 0) > 0 and ex.get("t", 0) >= 2 and ex.get("anios_pos", 0) >= 60, "top10.json: examen aprobado sin cumplir el criterio")
    for i in (L.get("largo") or {}).get("items") or []:
        check(finite(i.get("up")) and -100 < i["up"] <= 200 and finite(i.get("bajista")) and i["bajista"] > 0, f"top10.json: valor imposible en la lista larga ({i.get('sym')})")
    for k, sg in (d.get("seguimiento") or {}).items():
        for row in sg.get("serie") or []:
            check(len(row) == 5 and finite(row[2]) and abs(row[2]) < 60, f"top10.json: semana imposible en el seguimiento de {k}")
        if prev:
            pv = ((prev.get("seguimiento") or {}).get(k) or {}).get("serie") or []
            check(len(sg.get("serie") or []) >= len(pv), f"top10.json: el seguimiento de {k} ha perdido semanas")
    return " · ".join(f"{k} {len(x.get('items') or [])}" for k, x in L.items()) + f" · examen corto: {'aprueba' if ex.get('aprueba') else 'no aprueba'}"


def v_insiders(d, prev):
    check_generado(d, "insiders.json")
    O, P = d.get("ops"), d.get("por_valor")
    check(isinstance(O, list) and isinstance(P, dict), "insiders.json: estructura incompleta")
    if prev:
        check(len(d.get("dias") or []) >= 0.9 * len(prev.get("dias") or []), "insiders.json: ha perdido días procesados")
    for o in O[:5000]:
        check(o.get("codigo") in ("P", "S") and isinstance(o.get("sym"), str), "insiders.json: operación no válida")
        check_date(o.get("fecha_op"), "insiders.json: fecha de operación", now())
        check(num_or_none(o.get("importe")) and (o.get("importe") is None or o["importe"] >= 0), f"insiders.json: importe no válido en {o.get('sym')}")
    return f"{len(O)} operaciones · {len(d.get('dias') or [])} días · pendientes {d.get('pendientes')}"


def v_smart(d, prev):
    check_generado(d, "smart.json")
    G, P = d.get("gestores"), d.get("por_valor")
    check(isinstance(G, list) and isinstance(P, dict) and isinstance(d.get("congreso"), list), "smart.json: estructura incompleta")
    if prev:
        check_ratio(len(G), len(prev.get("gestores") or []), "smart.json (gestores)")
        check_ratio(len(P), len(prev.get("por_valor") or {}), "smart.json (valores)")
    return f"{len(G)} gestores · {len(P)} valores"


def v_lab(d, prev):
    check_generado(d, "lab.json")
    v = (d.get("veredicto") or {}).get("etiqueta")
    check(v in ("oportunidad", "ordenación"), f"lab.json: veredicto no válido ({v!r})")
    check(isinstance(d.get("categorias"), list) and d["categorias"], "lab.json: sin categorías")
    for c in d["categorias"]:
        check(num_or_none(c.get("ic")) and (c.get("ic") is None or -1 <= c["ic"] <= 1), f"lab.json: IC fuera de rango en {c.get('k')}")
    return f"veredicto «{v}» · {d.get('meses')} meses"


def v_dict(name, min_ratio=True):
    def f(d, prev):
        check(isinstance(d, dict), f"{name}: no es un objeto JSON")
        body = d.get("sim") if name == "sec_cache.json" else d
        check(isinstance(body, dict), f"{name}: estructura incompleta")
        if prev and min_ratio:
            pb = prev.get("sim") if name == "sec_cache.json" else prev
            check_ratio(len(body), len(pb or {}), name)
        return f"{len(body)} entradas"
    return f


def v_esef(d, prev):
    """Fase 13: cuentas anuales ESEF por valor europeo."""
    check_generado(d, "esef.json", max_days=10)   # se actualiza cada semana
    S = d.get("sim")
    check(isinstance(S, dict), "esef.json: sin «sim»")
    for s, x in S.items():
        A = x.get("a")
        check(isinstance(A, list) and A, f"esef.json: {s} sin ejercicios")
        for a in A:
            check(isinstance(a, list) and len(a) == 12, f"esef.json: {s} ejercicio con formato inesperado")
            check(isinstance(a[0], str) and isinstance(a[1], str) and (a[1] == "" or a[1] >= a[0][:10]), f"esef.json: {s} fecha de alta anterior al cierre")
            for v in a[2:11]:
                check(v is None or finite(v), f"esef.json: {s} cifra no numérica")
    if prev and prev.get("sim"):
        check(len(S) >= 0.8 * len(prev["sim"]), f"esef.json: {len(S)} valores frente a {len(prev['sim'])} publicados")
    return f"{len(S)} valores europeos con cuentas ESEF · pendientes {d.get('pendientes', 0)}"


def v_mercado(d, prev):
    """Fase 17: datos del mercado (resumen y un fichero por valor en data/m). Reglas: claude/mercado-f17-reglas.md."""
    check_generado(d, "mercado.json", max_days=3)
    c = d.get("cobertura") or {}
    for k in ("universo", "con_dato", "con_consenso", "con_objetivo", "objetivo_usable"):
        check(isinstance(c.get(k), int) and c[k] >= 0, f"mercado.json: cobertura sin «{k}»")
    check(c.get("con_dato", 0) <= c.get("universo", 0), "mercado.json: más valores con dato que en el universo")
    for a in c.get("alarmas") or []:   # 17-r: aviso, no bloquea
        print(f"ALARMA mercado.json: {a}", flush=True)
    if prev and (prev.get("cobertura") or {}).get("con_dato"):
        check(c["con_dato"] >= 0.8 * prev["cobertura"]["con_dato"], f"mercado.json: cobertura {c['con_dato']} frente a {prev['cobertura']['con_dato']} publicada")
    hoy, n, sin_fecha = now().date().isoformat(), 0, []
    for p in sorted(Path(DATA, "m").glob("*.json")) if Path(DATA, "m").exists() else []:
        x = json.load(open(p, encoding="utf-8"))
        n += 1
        f = x.get("f")
        if not (isinstance(f, str) and len(f) == 10 and f <= hoy):
            sin_fecha.append(p.stem)
            continue
        for k in ("bpa", "ventas"):
            for per, v in (x.get(k) or {}).items():
                check(isinstance(v, list) and len(v) in (5, 6) and (v[3] is None or v[3] >= 0), f"mercado: {p.stem} {k} {per} con formato inesperado")
                if k == "ventas" and len(v) == 6 and v[4] is not None:   # 23: crecimiento calculado por nosotros, nunca el campo roto de Yahoo
                    check(v[0] and v[5] is not None and v[5] > 0 and abs(v[0] / v[5] - 1 - v[4]) < 1e-3 if per in ("0q", "0y") else True, f"mercado: {p.stem} ventas {per}: crecimiento que no sale de sus cifras")
        o = x.get("obj") or {}
        check(isinstance(o.get("avisos"), list), f"mercado: {p.stem} objetivo sin lista de avisos")
        if o.get("usable"):   # un objetivo usable nunca rompe las reglas fijas
            check(o.get("media") is not None and (o.get("min") is None or o.get("max") is None or o["min"] <= o["media"] <= o["max"]), f"mercado: {p.stem} objetivo usable incoherente")
        for ch in x.get("cambios") or []:
            check(isinstance(ch, list) and len(ch) == 8 and ch[0] <= hoy, f"mercado: {p.stem} cambio de banco con formato o fecha inválidos")
    check(not sin_fecha, f"mercado: {len(sin_fecha)} valores sin fecha de extracción válida ({', '.join(sin_fecha[:5])})")
    return f"{c.get('con_dato')} de {c.get('universo')} valores con dato · consenso {c.get('con_consenso')} · objetivo usable {c.get('objetivo_usable')} · {n} ficheros"


def v_examen_opciones(d, prev):
    """Fase 26: examen del eje de volatilidad del mapa de Natenberg. Las cifras salen de sus filas y el aprobado cumple el criterio."""
    check_generado(d, "examen_opciones.json", max_days=4)
    F = d.get("filas") or []
    op = [f["res"] for f in F if f.get("res") is not None]
    for f in F:
        k = f.get("k")
        accion = "vender" if k >= 1.2 else "comprar" if k <= 0.8 else "no operar"
        check(f.get("accion") == accion, f"examen_opciones: {f.get('sym')} {f.get('fecha')}: acción «{f.get('accion')}» con k {k}")
    check(d.get("operados") == len(op) or len(F) == 200, "examen_opciones: operados no cuadra con sus filas")
    if d.get("aprueba"):
        check(d["operados"] >= 30 and (d.get("media") or 0) > 0 and (d.get("t") or 0) >= 2, "examen_opciones: aprobado sin cumplir el criterio")
    return f"{d.get('eventos')} eventos · {d.get('operados')} operados · media {d.get('media')} · aprueba {d.get('aprueba')}"


def v_opciones(d, prev):
    """Fase 18: opciones del evento (resumen y un fichero por valor con lectura vigente en data/o). Reglas: claude/opciones-f18-reglas.md."""
    check_generado(d, "opciones.json", max_days=4)
    c = d.get("cobertura") or {}
    for k in ("con_resultados_30d", "leidos", "fiables"):
        check(isinstance(c.get(k), int) and c[k] >= 0, f"opciones.json: cobertura sin «{k}»")
    check(c.get("fiables", 0) <= c.get("leidos", 0) <= c.get("con_resultados_30d", 0), "opciones.json: cobertura incoherente")
    ahora, n = now().isoformat(), 0
    for p in sorted(Path(DATA, "o").glob("*.json")) if Path(DATA, "o").exists() else []:
        x = json.load(open(p, encoding="utf-8"))
        n += 1
        check(x.get("fiable") is True, f"opciones: {p.stem} publicado sin ser fiable")
        check(isinstance(x.get("f"), str) and x["f"][:19] <= ahora[:19], f"opciones: {p.stem} fecha de lectura inválida")
        v, fr, mo = x.get("venc"), x.get("fecha_res"), x.get("momento")
        check(v and fr and (v > fr or (v == fr and mo in ("a", "s"))), f"opciones: {p.stem} vencimiento {v} no recoge los resultados del {fr} ({mo})")
        try:   # 15-dic: el evento tiene que caer en los 30 días siguientes a la lectura (ORCL salió con los resultados de marzo)
            dd = (date.fromisoformat(fr) - date.fromisoformat(x["f"][:10])).days
        except (TypeError, ValueError):
            dd = -1
        check(0 <= dd <= 30, f"opciones: {p.stem} resultados del {fr} fuera de los 30 días siguientes a la lectura")
        pr, st, mv = x.get("precio"), x.get("straddle"), x.get("mov")
        check(pr and pr > 0 and st and st > 0 and mv and abs(mv - 100 * st / pr) < 0.05, f"opciones: {p.stem} movimiento implícito incoherente")
        for leg in ("call", "put"):
            g = x.get(leg) or {}
            check(g.get("bid", 0) > 0 and g.get("ask", 0) >= g["bid"] and (g.get("oi") or 0) >= 100, f"opciones: {p.stem} {leg} no cumple las reglas de fiabilidad")
        pr_ = {q["nivel"]: q["prob"] for q in x.get("probs") or []}
        check(all(0 <= q <= 100 for q in pr_.values()) and len(pr_) == 6, f"opciones: {p.stem} probabilidades fuera de rango")
        check(pr_.get(5, 0) >= pr_.get(10, 0) >= pr_.get(15, 0) and pr_.get(-5, 0) >= pr_.get(-10, 0) >= pr_.get(-15, 0),
              f"opciones: {p.stem} probabilidades no decrecen con la distancia")
    return f"{c.get('fiables')} fiables de {c.get('leidos')} leídos ({c.get('con_resultados_30d')} con resultados en 30 días) · {n} ficheros"


RULES = {
    "macro.json": v_macro,
    "universe.json": v_universe,
    "sectors.json": v_sectors,
    "score.json": v_score,
    "score_hist.json": v_score_hist,
    "score_diario.json": v_score_daily,
    "amplitud.json": v_amplitud,
    "insiders.json": v_insiders,
    "risk.json": v_risk,
    "geo.json": v_geo,
    "stress.json": v_stress,
    "prob.json": v_prob,
    "top10.json": v_top10,
    "radar.json": v_radar,
    "red.json": v_red,
    "fuentes.json": v_fuentes,
    "estrategia.json": v_estrategia,
    "esef.json": v_esef,
    "mercado.json": v_mercado,
    "opciones.json": v_opciones,
    "examen_opciones.json": v_examen_opciones,
    "smart.json": v_smart,
    "lab.json": v_lab,
    "fund_cache.json": v_dict("fund_cache.json"),
    "news_cache.json": v_dict("news_cache.json", min_ratio=False),
    "sec_cache.json": v_dict("sec_cache.json"),
    "smart_cache.json": v_dict("smart_cache.json", min_ratio=False),
    "lab_extra.json": v_dict("lab_extra.json", min_ratio=False),
}
# si se recupera un fichero, también los que se calculan a partir de él (para que la web sea coherente)
DERIVED = {"universe.json": ["sectors.json", "score.json"]}


# ------------------------------------------------------------------ versión publicada
def published_bytes(name):
    if PREV_DIR:
        p = os.path.join(PREV_DIR, name)
        return open(p, "rb").read() if os.path.exists(p) else None
    try:
        req = urllib.request.Request(SITE + "data/" + name, headers={"User-Agent": "screener-personal"})
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.read()
    except Exception:  # noqa: BLE001
        return None


def load_json_bytes(b):
    try:
        return json.loads(b)
    except Exception:  # noqa: BLE001
        return None


def main():
    if "--solo" in sys.argv:   # p. ej. el flujo de la fase 17 valida solo su fichero antes de guardarlo
        solo = sys.argv[sys.argv.index("--solo") + 1]
        for k in [k for k in RULES if k != solo]:
            RULES.pop(k)
    report, failed = {}, []
    restore = set()
    prev_cache = {}

    def prev_of(name):
        if name not in prev_cache:
            b = published_bytes(name)
            prev_cache[name] = (b, load_json_bytes(b) if b else None)
        return prev_cache[name]

    for name, rule in RULES.items():
        p = os.path.join(DATA, name)
        if not os.path.exists(p):
            report[name] = {"estado": "ausente"}
            continue
        try:
            try:
                d = json.load(open(p, encoding="utf-8"))
            except Exception as e:  # noqa: BLE001
                raise Invalid(f"{name}: JSON no válido ({str(e)[:120]})") from None
            prev = prev_of(name)[1]
            msg = rule(d, prev if isinstance(prev, dict) else None)
            report[name] = {"estado": "ok", "detalle": msg}
            if d.get("cuarentena"):   # fase 10: se publica sin los datos rotos de esos valores
                json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
                report[name]["cuarentena"] = d["cuarentena"]
            print(f"OK   {name}: {msg}", flush=True)
        except Invalid as e:
            report[name] = {"estado": "no válido", "motivo": str(e)}
            print(f"FALLA {e}", flush=True)
            restore.add(name)
            restore.update(DERIVED.get(name, []))

    for name in sorted(restore):
        b, j = prev_of(name)
        p = os.path.join(DATA, name)
        if b is None or j is None:
            if os.path.exists(os.path.join(DATA, name)) and report.get(name, {}).get("estado") == "ok":
                # derivado válido sin versión publicada: se conserva
                continue
            failed.append(name)
            print(f"ERROR {name}: no válido y sin versión publicada que recuperar", flush=True)
            continue
        open(p, "wb").write(b)
        report.setdefault(name, {})["recuperado"] = "última versión publicada"
        print(f"RECUPERADO {name}: se publica la última versión válida", flush=True)

    os.makedirs(DATA, exist_ok=True)
    json.dump({"generado": now().isoformat(timespec="seconds"), "ficheros": report, "recuperados": sorted(restore), "sin_recuperar": failed},
              open(os.path.join(DATA, "validacion.json"), "w"), ensure_ascii=False, indent=1)
    if failed:
        print("Validación: hay ficheros no válidos sin versión anterior; no se publica nada nuevo.", flush=True)
        return 1
    print(f"Validación: {sum(1 for r in report.values() if r.get('estado') == 'ok')} ficheros correctos · recuperados: {sorted(restore) or 'ninguno'}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
