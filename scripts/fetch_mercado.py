"""Fase 17 · Datos del mercado: consenso, revisiones, precio objetivo, cambios de bancos y sorpresas por valor.

Reglas fijadas antes de programar: claude/mercado-f17-reglas.md. Fuente: Yahoo vía yfinance (uso personal).
Se ejecuta en su propio flujo (.github/workflows/mercado.yml) con caché en la rama «mercado»; renueva primero los
valores con resultados cerca y después los de dato más antiguo, con tope de tiempo. Escribe:
  data/mercado_cache.json  caché completa (rama «mercado»)
  data/mercado.json        resumen publicado: fecha, cobertura, avisos por tipo
  data/m/<SYM>.json        un fichero por valor, el que lee la ficha
  data/mercado_registro.json  registro de resultados (foto del consenso antes y BPA real después); nunca se reescribe una foto
"""
import json
import math
import os
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"
NOW = datetime.now(timezone.utc)
TODAY = NOW.date()
MAX_MIN = float(os.environ.get("MERCADO_MIN", "75"))      # tope de minutos por ejecución
PAUSA = float(os.environ.get("MERCADO_PAUSA", "1.2"))   # segundos entre valores: Yahoo limita (primer llenado: límite a los ~315 valores sin pausa)
ESPERA_LIMITE, MAX_ESPERAS = 90, 8                     # si la fuente limita: esperar y reintentar el mismo valor
MAX_N = int(os.environ.get("MERCADO_MAX", "100000"))
SOLO = [s for s in os.environ.get("MERCADO_SOLO", "").split(",") if s]   # para pruebas: solo estos valores
CADUCA = 10          # días: un dato más viejo no se muestra
CAMBIOS_DIAS = 90
RETRASO_CAMBIOS = 30
FUENTE = "Yahoo Finance vía yfinance (uso personal)"
PERIODOS = ("0q", "+1q", "0y", "+1y")
ERRORS = []


def log(*a):
    print(*a, flush=True)


def num(x, nd=4):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return round(v, nd) if math.isfinite(v) else None


def entero(x):
    v = num(x, 0)
    return int(v) if v is not None else None


def tabla(df, cols, nd=4):
    """DataFrame indexado por periodo → {periodo: [valores de cols]} solo con periodos conocidos."""
    out = {}
    if df is None or getattr(df, "empty", True):
        return out
    for p in PERIODOS:
        if p in df.index:
            fila = df.loc[p]
            vals = [num(fila.get(c), nd) if c != "numberOfAnalysts" else entero(fila.get(c)) for c in cols]
            if any(v is not None for v in vals):
                out[p] = vals
    return out


def crec_ventas(v):
    """Fase 23: el crecimiento de las ventas previstas lo calculamos nosotros. El campo «growth» de Yahoo llega roto en
    ventas (TER, 16-dic: 0 % y +100 % en vez de +21 % y +64 %). Trimestre y año en curso: media frente a las ventas del
    mismo periodo del año anterior que da la propia fuente; año siguiente: frente a la previsión del año en curso.
    Formato: [media, mínimo, máximo, analistas, crecimiento calculado o None, ventas del año anterior o None]."""
    out = {}
    for p, x in v.items():
        avg, lo, hi, n, _g_yahoo, prev = (list(x) + [None] * 6)[:6]
        base = (v.get("0y") or [None])[0] if p == "+1y" else prev
        g = round(avg / base - 1, 4) if avg and base and base > 0 else None
        out[p] = [avg, lo, hi, n, g, prev]
    return out


def avisos_objetivo(o, precio):
    """Reglas fijas de la fase 17 sobre el precio objetivo. Devuelve lista de avisos; «roto» o «dudoso» = no se usa."""
    av = []
    m, lo, hi = o.get("media"), o.get("min"), o.get("max")
    if lo is not None and hi is not None and lo > hi:
        av.append("roto: objetivo mínimo mayor que el máximo")
    elif m is not None and lo is not None and hi is not None and not (lo - 1e-6 <= m <= hi + 1e-6):
        av.append("roto: objetivo medio fuera del rango mínimo-máximo")
    if m is not None and precio and precio > 0 and not (0.5 <= m / precio <= 2.5):
        av.append(f"dudoso: objetivo medio {m / precio:.1f} veces el precio")
    return av


def aviso_cambio(nuevo, anterior, precio):
    if nuevo and precio and precio > 0 and nuevo < 0.3 * precio:
        return "a revisar: objetivo por debajo del 30 % del precio"
    if nuevo and anterior and anterior > 0 and abs(nuevo / anterior - 1) > 0.5:
        return f"a revisar: cambio del {abs(nuevo / anterior - 1) * 100:.0f} % frente a su objetivo anterior"
    return None


def leer(sym, yf):
    """Lee un valor. Devuelve el registro compacto o lanza excepción."""
    t = yf.Ticker(sym)
    pt = t.analyst_price_targets or {}
    try:
        info = t.info or {}
    except Exception:  # noqa: BLE001
        info = {}
    precio = num(pt.get("current") or info.get("currentPrice") or info.get("regularMarketPrice"))
    r = {"f": TODAY.isoformat(), "precio_ref": precio, "mon": info.get("currency"), "mon_bpa": info.get("financialCurrency")}
    r["bpa"] = tabla(t.earnings_estimate, ["avg", "low", "high", "numberOfAnalysts", "growth"])
    r["ventas"] = crec_ventas(tabla(t.revenue_estimate, ["avg", "low", "high", "numberOfAnalysts", "growth", "yearAgoRevenue"], nd=0))
    tr, rv = t.eps_trend, t.eps_revisions
    rev = {}
    for p, v in tabla(tr, ["current", "30daysAgo", "90daysAgo"]).items():
        cur, d30, d90 = v
        pct = lambda a, b: round((a / b - 1) * 100, 1) if a is not None and b not in (None, 0) and b > 0 else None   # noqa: E731
        ud = tabla(rv, ["upLast30days", "downLast30days"]).get(p, [None, None])
        rev[p] = {"actual": cur, "r30": pct(cur, d30), "r90": pct(cur, d90), "sube30": entero(ud[0]), "baja30": entero(ud[1])}
    r["rev"] = rev
    o = {"media": num(pt.get("mean")), "mediana": num(pt.get("median")), "min": num(pt.get("low")), "max": num(pt.get("high")),
         "n": entero(info.get("numberOfAnalystOpinions")), "rec_media": num(info.get("recommendationMean"), 2)}
    rs = t.recommendations_summary
    if rs is not None and not rs.empty:
        f0 = rs.iloc[0]
        o["reparto"] = [entero(f0.get(k)) for k in ("strongBuy", "buy", "hold", "sell", "strongSell")]
    o["avisos"] = avisos_objetivo(o, precio)
    o["usable"] = o["media"] is not None and not any(a.startswith(("roto", "dudoso")) for a in o["avisos"])
    r["obj"] = o
    ud = t.upgrades_downgrades
    cambios, ult = [], None
    if ud is not None and not ud.empty:
        ult = max(ud.index).date().isoformat()   # último cambio de toda la historia: mide el retraso de la fuente
        corte = NOW.replace(tzinfo=None) - timedelta(days=CAMBIOS_DIAS)
        for f, x in ud.sort_index(ascending=False).iterrows():
            f = f.tz_localize(None) if getattr(f, "tzinfo", None) else f
            if f < corte:
                break
            nuevo, ant = num(x.get("currentPriceTarget")), num(x.get("priorPriceTarget"))
            nuevo, ant = (nuevo or None), (ant or None)   # 0 = sin dato en la fuente
            cambios.append([f.date().isoformat(), str(x.get("Firm") or ""), str(x.get("FromGrade") or ""), str(x.get("ToGrade") or ""),
                            str(x.get("priceTargetAction") or x.get("Action") or ""), ant, nuevo, aviso_cambio(nuevo, ant, precio)])
    r["cambios"], r["ult_cambio"] = cambios[:40], ult
    r["cambios_retraso"] = bool(ult) and (TODAY - date.fromisoformat(ult)).days > RETRASO_CAMBIOS
    eh = t.earnings_history
    sor = []
    if eh is not None and not eh.empty:
        for f, x in eh.sort_index().iterrows():
            a, e = num(x.get("epsActual")), num(x.get("epsEstimate"))
            if a is not None and e is not None:
                sor.append([f.date().isoformat(), a, e, round((a / e - 1) * 100, 1) if e not in (0, None) and e > 0 else None])
    r["sorpresas"] = sor[-4:]
    r["tiene"] = {"consenso": bool(r["bpa"]), "objetivo": o["media"] is not None, "cambios": bool(ud is not None and not ud.empty)}
    return r


def prioridad(filas, cache):
    """Primero resultados en [−3, +15] días sin dato de hoy; después el dato más antiguo (o ninguno)."""
    def clave(r):
        c = cache.get(r["sym"]) or {}
        f = c.get("f") or "0000"
        res = r.get("resultados")
        cerca = False
        if res:
            try:
                d = (date.fromisoformat(res[:10]) - TODAY).days
                cerca = -3 <= d <= 15
            except ValueError:
                pass
        return (0 if cerca and f < TODAY.isoformat() else 1, f, r["sym"])
    return [r for r in sorted(filas, key=clave) if (cache.get(r["sym"]) or {}).get("f") != TODAY.isoformat()]


def registrar(reg, filas, cache):
    """Foto del consenso en los 3 días previos a cada resultado y, después, BPA real y sorpresa. No reescribe fotos."""
    hechos = {(x["sym"], x["fecha"]) for x in reg}
    nuevos = completados = 0
    for r in filas:
        c, res = cache.get(r["sym"]), r.get("resultados")
        if not c or not res or c.get("f") != TODAY.isoformat():
            continue
        try:
            d = date.fromisoformat(res[:10])
        except ValueError:
            continue
        if 0 <= (d - TODAY).days <= 3 and (r["sym"], d.isoformat()) not in hechos and c["bpa"].get("0q"):
            ult_q = max([x[0] for x in c.get("sorpresas") or []], default=None)   # último trimestre ya publicado en la foto
            reg.append({"sym": r["sym"], "fecha": d.isoformat(), "foto": TODAY.isoformat(), "ult_q": ult_q, "bpa": c["bpa"]["0q"][0], "n": c["bpa"]["0q"][3],
                        "ventas": (c["ventas"].get("0q") or [None])[0], "real": None, "sorpresa": None})
            nuevos += 1
    for x in reg:
        c = cache.get(x["sym"])
        if x["real"] is not None or not c or c.get("f") != TODAY.isoformat():
            continue
        d = date.fromisoformat(x["fecha"])
        if d > TODAY:
            continue
        # el trimestre que se publicó: uno POSTERIOR al último que ya estaba en la foto (si no, aún no ha salido) y
        # con cierre fiscal dentro de los 120 días anteriores a la fecha de resultados
        cands = [s for s in c.get("sorpresas") or [] if d - timedelta(days=120) <= date.fromisoformat(s[0]) < d and (x.get("ult_q") is None or s[0] > x["ult_q"])]
        if cands:
            s = cands[-1]
            x["real"], x["trimestre"] = s[1], s[0]
            x["sorpresa"] = round((s[1] / x["bpa"] - 1) * 100, 1) if x["bpa"] and x["bpa"] > 0 else None
            completados += 1
    return nuevos, completados


def resumen(cache, filas):
    U = {r["sym"] for r in filas}
    vivos = {s: c for s, c in cache.items() if s in U and (TODAY - date.fromisoformat(c["f"])).days <= CADUCA}
    av = {}
    for c in vivos.values():
        for a in c["obj"].get("avisos") or []:
            k = a.split(":")[0]
            av[k] = av.get(k, 0) + 1
        if c.get("cambios_retraso"):
            av["cambios con retraso"] = av.get("cambios con retraso", 0) + 1
        k = sum(1 for x in c.get("cambios") or [] if x[7])
        if k:
            av["cambios a revisar"] = av.get("cambios a revisar", 0) + k
    return {"universo": len(U), "con_dato": len(vivos), "caducados_o_sin_dato": len(U) - len(vivos),
            "con_consenso": sum(1 for c in vivos.values() if c["tiene"]["consenso"]),
            "con_objetivo": sum(1 for c in vivos.values() if c["tiene"]["objetivo"]),
            "objetivo_usable": sum(1 for c in vivos.values() if c["obj"].get("usable")),
            "con_cambios": sum(1 for c in vivos.values() if c["tiene"]["cambios"]),
            "avisos": av, "alarmas": alarmas(av, sum(1 for c in vivos.values() if c["tiene"]["objetivo"]))}


ALARMA_DUDOSOS = 0.07   # 17-r: si más del 7 % de los objetivos son dudosos, la fuente puede haber empeorado (con el universo completo lo normal es 5,3 %, 15-dic)


def alarmas(av, con_objetivo):
    """Avisos para Borja: no bloquean la publicación, se anotan en mercado.json y en el registro de la validación."""
    out = []
    if con_objetivo and av.get("dudoso", 0) > ALARMA_DUDOSOS * con_objetivo:
        out.append(f"objetivos dudosos {av['dudoso']} de {con_objetivo} ({100 * av['dudoso'] / con_objetivo:.1f} % > {100 * ALARMA_DUDOSOS:.0f} %): revisar la fuente")
    return out


def main():
    import yfinance as yf
    filas = json.loads((DATA / "universe.json").read_text()).get("filas") or []
    filas = [r for r in filas if r.get("sym") and (not SOLO or r["sym"] in SOLO)]
    cpath, rpath = DATA / "mercado_cache.json", DATA / "mercado_registro.json"
    cache = json.loads(cpath.read_text()).get("valores", {}) if cpath.exists() else {}
    reg = json.loads(rpath.read_text()).get("registro", []) if rpath.exists() else []
    # 11-dic: las fotos del primer llenado no guardaban «ult_q» y podían completarse con el trimestre anterior; se descartan
    reg = [x for x in reg if "ult_q" in x]
    cola = prioridad(filas, cache)[:MAX_N]
    log(f"Universo {len(filas)} · en caché {len(cache)} · por renovar hoy {len(cola)} · tope {MAX_MIN} min")
    t0, ok, fallos, seguidos, esperas = time.time(), 0, 0, 0, 0
    i = 0
    while i < len(cola):
        r = cola[i]
        if time.time() - t0 > MAX_MIN * 60:
            log(f"Tope de tiempo: quedan {len(cola) - i} para la próxima ejecución")
            break
        try:
            cache[r["sym"]] = leer(r["sym"], yf)
            ok += 1
            seguidos = 0
            i += 1
            time.sleep(PAUSA)
        except Exception as e:  # noqa: BLE001
            if "RateLimit" in type(e).__name__ or "Too Many Requests" in str(e):
                esperas += 1
                if esperas > MAX_ESPERAS:
                    log(f"La fuente sigue limitando tras {MAX_ESPERAS} esperas: se para y se guarda lo leído")
                    break
                log(f"  límite de la fuente en {r['sym']}: espera {ESPERA_LIMITE} s ({esperas}/{MAX_ESPERAS})")
                time.sleep(ESPERA_LIMITE)
                continue
            i += 1
            fallos += 1
            seguidos += 1
            if fallos <= 20:
                ERRORS.append(f"{r['sym']}: {type(e).__name__}: {str(e)[:120]}")
            if seguidos >= 40:
                log("40 fallos seguidos: probablemente límite de la fuente; se para y se guarda lo leído")
                break
            time.sleep(1.5)
        if (ok + fallos) % 250 == 0:
            log(f"  {ok + fallos} leídos ({ok} bien, {fallos} con error) · {(time.time() - t0) / 60:.1f} min")
    n_foto, n_real = registrar(reg, filas, cache)
    st = resumen(cache, filas)
    log(f"Tiempo {(time.time() - t0) / 60:.1f} min · {(time.time() - t0) / max(1, ok + fallos):.2f} s por valor · esperas por límite {esperas}")
    log(f"Leídos hoy {ok} bien y {fallos} con error · registro: {n_foto} fotos nuevas, {n_real} completados, {len(reg)} en total")
    log("Cobertura:", json.dumps(st, ensure_ascii=False))
    for e in ERRORS[:10]:
        log("  ERROR", e)
    gen = NOW.isoformat(timespec="seconds")
    cpath.write_text(json.dumps({"generado": gen, "valores": cache}, ensure_ascii=False, separators=(",", ":")))
    rpath.write_text(json.dumps({"generado": gen, "registro": reg}, ensure_ascii=False, separators=(",", ":")))
    out = DATA / "m"
    out.mkdir(exist_ok=True)
    U = {r["sym"] for r in filas}
    for s, c in cache.items():
        if s in U:
            (out / f"{s.replace('/', '_')}.json").write_text(json.dumps({"sym": s, "fuente": FUENTE, **c}, ensure_ascii=False, separators=(",", ":")))
    (DATA / "mercado.json").write_text(json.dumps({"generado": gen, "fuente": FUENTE, "reglas": "claude/mercado-f17-reglas.md",
                                                   "caduca_dias": CADUCA, "cobertura": st, "registro": len(reg),
                                                   "errores": ERRORS[:20]}, ensure_ascii=False, indent=1))
    log(f"Escritos mercado.json y {len(list(out.glob('*.json')))} ficheros en data/m")


if __name__ == "__main__":
    main()
