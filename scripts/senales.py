"""Fase 3 · las 8 señales fundamentales, calculadas «a fecha» (definiciones fijadas antes en «claude/senales-f3-reglas.md»).
Cada señal: función (fecha d, empresas) → dict cik → valor (más alto = mejor). La 8 devuelve el conjunto de la cartera."""
import math
import os, sys
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

DIAS_ANIO = (350, 380)


def _anual(H, c, d):
    """{fin: valor} de los ejercicios de 12 meses presentados antes de d (primera versión)."""
    out = {}
    for e, m, val, fl, fo in H.get(c, ()):
        if m == 12 and fl < d and e not in out:
            out[e] = val
    return out


def _saldo(H, c, d, fin):
    """Saldo al cierre `fin` (± 10 días) presentado antes de d."""
    f = date.fromisoformat(fin)
    best = None
    for e, m, val, fl, fo in H.get(c, ()):
        if m == 0 and fl < d and abs((date.fromisoformat(e) - f).days) <= 10:
            if best is None or fl < best[0]:
                best = (fl, val)
    return best[1] if best else None


def _anterior(fins, e):
    f = date.fromisoformat(e)
    c = [x for x in fins if DIAS_ANIO[0] <= (f - date.fromisoformat(x)).days <= DIAS_ANIO[1]]
    return max(c) if c else None


def ejercicios(H, d):
    """Último ejercicio (fin E) y el anterior (E1), según el beneficio neto anual presentado antes de d."""
    ni = _anual(H, "beneficio", d)
    if not ni:
        return None, None, ni
    E = max(ni)
    return E, _anterior(ni, E), ni


def _ventas_coste(H, d, E):
    v = _anual(H, "ventas", d).get(E)
    c = _anual(H, "coste_ventas", d).get(E)
    b = _anual(H, "bruto", d).get(E)
    bruto = (v - c) if (v is not None and c is not None) else b
    return v, bruto


def _acciones_dil(H, d, E, E1):
    """Acciones diluidas medias de E y E1 tomadas del MISMO informe (el que primero presentó E), para que un split no parezca emisión."""
    vers = [(fl, e, val) for e, m, val, fl, fo in H.get("acciones_dil", ()) if m == 12 and fl < d]
    pres = sorted(fl for fl, e, _ in vers if e == E)
    if not pres or not E1:
        return None, None
    f0 = pres[0]
    a0 = next((v for fl, e, v in vers if fl == f0 and e == E), None)
    a1 = next((v for fl, e, v in vers if fl == f0 and e == E1), None)
    return a0, a1


def rentabilidad_bruta(H, d, **k):
    E, _, _ = ejercicios(H, d)
    if not E:
        return None
    _, bruto = _ventas_coste(H, d, E)
    A = _saldo(H, "activos", d, E)
    return bruto / A if bruto is not None and A else None


def devengos(H, d, **k):
    E, E1, ni = ejercicios(H, d)
    if not (E and E1):
        return None
    cfo = _anual(H, "fco", d).get(E)
    A0, A1 = _saldo(H, "activos", d, E), _saldo(H, "activos", d, E1)
    if cfo is None or not A0 or not A1:
        return None
    return -(ni[E] - cfo) / ((A0 + A1) / 2)


def crecimiento_activos(H, d, **k):
    E, E1, _ = ejercicios(H, d)
    if not (E and E1):
        return None
    A0, A1 = _saldo(H, "activos", d, E), _saldo(H, "activos", d, E1)
    return -(A0 / A1 - 1) if A0 and A1 and A1 > 0 else None


def emision_acciones(H, d, **k):
    E, E1, _ = ejercicios(H, d)
    a0, a1 = _acciones_dil(H, d, E, E1) if E else (None, None)
    return -math.log(a0 / a1) if a0 and a1 and a0 > 0 and a1 > 0 else None


def fcf_yield(H, d, valor=None, **k):
    E, _, _ = ejercicios(H, d)
    if not E or not valor:
        return None
    cfo = _anual(H, "fco", d).get(E)
    capex = _anual(H, "capex", d).get(E)
    if cfo is None or capex is None:
        return None
    return (cfo - capex) / valor


def _trimestres(H, d):
    """Beneficio neto trimestral {fin: (valor, presentado)}; 4.º trimestre = anual − 9 meses."""
    q, nueve, anual = {}, {}, {}
    for e, m, val, fl, fo in H.get("beneficio", ()):
        if fl >= d:
            continue
        if m == 3 and e not in q:
            q[e] = (val, fl)
        elif m == 9 and e not in nueve:
            nueve[e] = val
        elif m == 12 and e not in anual:
            anual[e] = (val, fl)
    for e, (val, fl) in anual.items():
        f = date.fromisoformat(e)
        n9 = [x for x in nueve if 80 <= (f - date.fromisoformat(x)).days <= 100]
        if n9 and e not in q:
            q[e] = (val - nueve[n9[0]], fl)
    return q


def _hace_un_anio(q, e):
    f = date.fromisoformat(e)
    c = [x for x in q if DIAS_ANIO[0] <= (f - date.fromisoformat(x)).days <= DIAS_ANIO[1]]
    return c[0] if c else None


def sorpresa(H, d, **k):
    q = _trimestres(H, d)
    if not q:
        return None
    lim = (date.fromisoformat(d) - timedelta(days=120)).isoformat()
    recientes = [e for e, (v, fl) in q.items() if fl >= lim]
    if not recientes:
        return None
    e = max(recientes)
    fins = sorted(q)

    def cambio(x):
        y = _hace_un_anio(q, x)
        return q[x][0] - q[y][0] if y else None
    c0 = cambio(e)
    if c0 is None:
        return None
    previos = [cambio(x) for x in fins if x < e][-8:]
    previos = [x for x in previos if x is not None]
    if len(previos) < 4:
        return None
    m = sum(previos) / len(previos)
    sd = math.sqrt(sum((x - m) ** 2 for x in previos) / (len(previos) - 1))
    return c0 / sd if sd > 0 else None


def fscore(H, d, **k):
    E, E1, ni = ejercicios(H, d)
    if not (E and E1):
        return None
    cfo = _anual(H, "fco", d)
    A0, A1 = _saldo(H, "activos", d, E), _saldo(H, "activos", d, E1)
    if not A0 or not A1 or cfo.get(E) is None:
        return None
    roa0, roa1 = ni[E] / A0, ni[E1] / A1
    p = int(roa0 > 0) + int(cfo[E] > 0) + int(roa0 > roa1) + int(cfo[E] > ni[E])
    dl0, dl1 = _saldo(H, "deuda_lp", d, E), _saldo(H, "deuda_lp", d, E1)
    p += int((dl0 or 0) / A0 < (dl1 or 0) / A1)
    ac0, ac1 = _saldo(H, "activo_corriente", d, E), _saldo(H, "activo_corriente", d, E1)
    pc0, pc1 = _saldo(H, "pasivo_corriente", d, E), _saldo(H, "pasivo_corriente", d, E1)
    if ac0 and ac1 and pc0 and pc1:
        p += int(ac0 / pc0 > ac1 / pc1)
    a0, a1 = _acciones_dil(H, d, E, E1)
    if a0 and a1:
        p += int(a0 <= a1)
    v0, b0 = _ventas_coste(H, d, E)
    v1, b1 = _ventas_coste(H, d, E1)
    if v0 and v1 and b0 is not None and b1 is not None:
        p += int(b0 / v0 > b1 / v1)
    if v0 and v1:
        p += int(v0 / A0 > v1 / A1)
    return float(p)


SEÑALES = [
    ("rentabilidad_bruta", "Rentabilidad bruta", rentabilidad_bruta),
    ("devengos", "Devengos (al revés)", devengos),
    ("crecimiento_activos", "Crecimiento de activos (al revés)", crecimiento_activos),
    ("emision_acciones", "Emisión neta de acciones (al revés)", emision_acciones),
    ("fcf_yield", "Rentabilidad del flujo de caja libre", fcf_yield),
    ("sorpresa", "Sorpresa de resultados (PEAD)", sorpresa),
    ("fscore", "F-score de Piotroski", fscore),
]


def compradores(I, d, ciks):
    """Señal 8: empresas con ≥ 2 directivos distintos con compras oportunistas presentadas en los 180 días antes de d."""
    lim = (date.fromisoformat(d) - timedelta(days=180)).isoformat()
    out = {}
    for c, o, fl, td, val in I["por_empresa_ventana"](lim, d):
        if c in ciks and not I["rutinario"](c, o, td):
            out.setdefault(c, set()).add(o)
    return {c for c, s in out.items() if len(s) >= 2}


def preparar_insiders(I):
    """Índices para la señal 8: compras por fecha de presentación y meses de compra de cada directivo."""
    compras = sorted((x for x in I["compras"] if x[2]), key=lambda x: x[2])
    fechas = [x[2] for x in compras]
    meses = {}
    for c, o, fl, td, val in compras:
        if td:
            meses.setdefault((c, o), set()).add(td[:7])
    import bisect

    def ventana(a, b):
        return compras[bisect.bisect_left(fechas, a):bisect.bisect_left(fechas, b)]

    def rutinario(c, o, td):
        if not td:
            return False
        y, m = int(td[:4]), td[5:7]
        s = meses.get((c, o), set())
        return all(f"{y - k}-{m}" in s for k in (1, 2, 3))
    return {"por_empresa_ventana": ventana, "rutinario": rutinario, "ultimo": fechas[-1] if fechas else ""}
