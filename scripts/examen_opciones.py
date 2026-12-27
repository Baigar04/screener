"""Fase 26 · examen del eje de volatilidad del mapa de Natenberg (reglas en claude/natenberg-f26-reglas.md).

Regla fijada antes de ver resultados: vender volatilidad si las opciones pagan 1,2 veces el movimiento habitual o más,
comprarla si pagan 0,8 veces o menos; en medio, no operar. Resultado por evento con un straddle al vencimiento, en % del
precio: comprar = |movimiento real| − movimiento implícito; vender = lo contrario; coste = 10 % del movimiento implícito.
Aprueba con 30 eventos operados o más, media positiva y t ≥ 2. Entrada: data/opciones_registro.json (fase 18) y las velas
publicadas (data/p) para el movimiento habitual antes de cada evento. Salida: data/examen_opciones.json.
"""
import json
import math
import os
import statistics
from datetime import datetime, timezone

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
ALTA, BAJA, MIN_REAC, MIN_N, T_MIN, COSTE = 1.2, 0.8, 4, 30, 2.0, 0.10


def reaccion(t, c, f, mo):
    """Igual que reaccionUna de la ficha y reaccion de fetch_opciones."""
    k = 0
    while k < len(t) and t[k] < f:
        k += 1
    hay = k < len(t) and t[k] == f
    if mo == "c":
        i = k if hay else k - 1
        j = i + 1
    elif mo in ("a", "s"):
        j, i = k, k - 1
    else:
        i, j = k - 1, (k + 1 if hay else k)
    if i < 0 or j >= len(t) or not c[i] or not c[j]:
        return None
    return (c[j] / c[i] - 1) * 100


def habitual(p, antes):
    """Mediana de |reacción| a los resultados publicados antes de «antes» (ern de data/p: [fecha, esperado, real, sorpresa, momento])."""
    t, c = p.get("t") or [], p.get("c") or []
    ern = [e for e in ((p.get("ev") or {}).get("ern") or []) if e and e[0] < antes and e[2] is not None]
    rs = [abs(r) for r in (reaccion(t, c, e[0], e[4] if len(e) > 4 else "?") for e in ern[-8:]) if r is not None]
    return (statistics.median(rs), len(rs)) if len(rs) >= MIN_REAC else (None, len(rs))


def resultado(mov, real, k):
    """Resultado del evento (% del precio) según la regla; None si no se opera."""
    if k >= ALTA:
        return mov - abs(real) - COSTE * mov
    if k <= BAJA:
        return abs(real) - mov - COSTE * mov
    return None


def examen(registro, velas):
    filas, sin_prev = [], 0
    for x in registro:
        if x.get("real") is None or not x.get("mov_impl"):
            continue
        p = velas(x["sym"])
        h, n = habitual(p, x["fecha_res"]) if p else (None, 0)
        if h is None or h <= 0:
            sin_prev += 1
            continue
        k = x["mov_impl"] / h
        r = resultado(x["mov_impl"], x["real"], k)
        filas.append({"sym": x["sym"], "fecha": x["fecha_res"], "mov": x["mov_impl"], "hab": round(h, 2), "k": round(k, 2), "real": x["real"],
                      "accion": "vender" if k >= ALTA else "comprar" if k <= BAJA else "no operar", "res": None if r is None else round(r, 2)})
    op = [f["res"] for f in filas if f["res"] is not None]
    n = len(op)
    media = statistics.mean(op) if op else None
    t = media / (statistics.stdev(op) / math.sqrt(n)) if n >= 3 and statistics.stdev(op) > 0 else None
    aprueba = n >= MIN_N and media is not None and media > 0 and t is not None and t >= T_MIN
    return {"generado": datetime.now(timezone.utc).isoformat(timespec="seconds"), "reglas": "claude/natenberg-f26-reglas.md",
            "eventos": len(filas), "operados": n, "sin_prevision": sin_prev,
            "media": None if media is None else round(media, 2), "t": None if t is None else round(t, 2),
            "aciertos": sum(1 for v in op if v > 0), "aprueba": aprueba,
            "criterio": f"≥ {MIN_N} eventos operados, media > 0 y t ≥ {T_MIN}", "filas": filas[-200:]}


def main():
    try:
        reg = json.load(open(os.path.join(DATA, "opciones_registro.json"))).get("registro") or []
    except (OSError, ValueError):
        reg = []

    def velas(s):
        try:
            return json.load(open(os.path.join(DATA, "p", s.replace("/", "_") + ".json")))
        except (OSError, ValueError):
            return None

    out = examen(reg, velas)
    json.dump(out, open(os.path.join(DATA, "examen_opciones.json"), "w"), ensure_ascii=False, separators=(",", ":"))
    print(f"Examen de opciones (fase 26): {len(reg)} fotos en el registro · {out['eventos']} eventos con resultado y previsión · "
          f"{out['operados']} operados · media {out['media']} · t {out['t']} · aprueba {out['aprueba']} ({out['criterio']})", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
