"""Fase 2 · del histórico (hist/) al panel del examen: rentabilidades semanales, elegibles por fecha y sector.
Reglas: «claude/examen-f2-reglas.md». No calcula ninguna señal."""
import os, sys
from datetime import date, timedelta

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import historico as h  # noqa: E402

PRECIO_MIN = 5.0
VOL_MIN = 2e6          # $ al día, media de 13 semanas
COBERTURA = 0.8
SALIDA_DETERIORO = -0.30
DIVISIONES = [(100, 999, "Agricultura"), (1000, 1499, "Minería y petróleo"), (1500, 1799, "Construcción"), (2000, 3999, "Industria manufacturera"),
              (4000, 4999, "Transporte, telecos y eléctricas"), (5000, 5199, "Comercio mayorista"), (5200, 5999, "Comercio minorista"),
              (6000, 6799, "Finanzas, seguros e inmobiliario"), (7000, 8999, "Servicios")]


def division(sic):
    try:
        s = int(sic)
    except (TypeError, ValueError):
        return "Sin sector"
    for a, b, n in DIVISIONES:
        if a <= s <= b:
            return n
    return "Otros"


def cesta(d):
    """Año de flotante cuya cesta está vigente en la fecha d (abril a marzo)."""
    y = d.year - 1 if (d.month, d.day) >= (4, 1) else d.year - 2
    return y


def construir(U=None, P=None, F=None):
    U = U or h.cargar("universo.pkl.gz")
    P = P or h.cargar("precios.pkl.gz")
    F = F or h.cargar("fund.pkl.gz", {"hechos": {}, "sic": {}})
    tick = {c: m["ticker"] for c, m in U["mapa"].items()}
    cols = {}
    for c, t in tick.items():
        s = P["series"].get(t)
        if s:
            dd = {}
            for d, px, dv in s:
                dd[pd.Timestamp(d)] = (px, dv)       # si hay dos filas en la misma semana, la última
            cols[c] = dd
    idx = pd.date_range("2014-01-03", pd.Timestamp(h.NOW.date()), freq="W-FRI")
    PX = pd.DataFrame({c: pd.Series({k: v[0] for k, v in dd.items()}) for c, dd in cols.items()}).reindex(idx)
    DV = pd.DataFrame({c: pd.Series({k: v[1] for k, v in dd.items()}) for c, dd in cols.items()}).reindex(idx)
    R = PX.pct_change(fill_method=None)
    R = R.where(R.abs() < 3)                                 # saltos imposibles (datos), fuera
    # salida de bolsa: la semana siguiente a la última cotización de una desaparecida
    for c, m in U["mapa"].items():
        if m["fuente"] != "tiingo" or c not in PX:
            continue
        s = PX[c].dropna()
        if s.empty or s.index[-1] >= idx[-1] - pd.Timedelta(days=21):
            continue
        ult = s.index[-1]
        prev = s[s.index <= ult - pd.Timedelta(weeks=26)]
        if len(prev) and s.iloc[-1] / prev.iloc[-1] - 1 <= -0.5:
            pos = idx.get_loc(ult)
            if pos + 1 < len(idx):
                R.iloc[pos + 1, R.columns.get_loc(c)] = SALIDA_DETERIORO
    vol13 = DV.rolling(13, min_periods=8).mean()
    miembros = {y: {c for c, _ in lst} for y, lst in U["miembros"].items()}
    # cobertura por cesta: semanas con precio sobre las que debía tener
    cob = {}
    for y in miembros:
        ini, fin = pd.Timestamp(y + 1, 4, 1), min(pd.Timestamp(y + 2, 3, 31), idx[-1])
        if ini > idx[-1]:
            continue
        tramo = PX.loc[ini:fin]
        for c in miembros[y]:
            if c not in PX:
                continue
            m = U["mapa"][c]
            fin_c = min(fin, pd.Timestamp(m["fin"])) if m.get("fin") else fin
            esperadas = max(1, len(tramo.loc[:fin_c]))
            cob[(y, c)] = tramo[c].loc[:fin_c].notna().sum() / esperadas
    sector = {c: division((F["sic"].get(c) or ("",))[0]) for c in U["nombres"]}

    def elig(d):
        y = cesta(d.date() if hasattr(d, "date") else d)
        out = set()
        for c in miembros.get(y, ()):
            if c not in PX or cob.get((y, c), 0) < COBERTURA:
                continue
            px, v = PX.at[d, c], vol13.at[d, c]
            if px == px and px >= PRECIO_MIN and v == v and v >= VOL_MIN:
                out.add(c)
        return out

    return R, elig, (lambda c: sector.get(c, "Sin sector")), {"PX": PX, "cob": cob, "miembros": miembros, "tick": tick}


if __name__ == "__main__":
    import json, examen
    R, elig, sec, X = construir()
    reb = examen.fechas_rebalanceo(R.index)
    n = [len(elig(d)) for d in reb]
    print(f"Rebalanceos: {len(reb)} ({reb[0].date()} → {reb[-1].date()}) · elegibles por fecha: mín {min(n)}, mediana {int(np.median(n))}, máx {max(n)}")
    # comprobación del motor con datos reales: señal aleatoria (placebo) → no debe aprobar
    rng = np.random.default_rng(11)
    df = examen.examinar(R, elig, sec, lambda d: {c: float(rng.normal()) for c in elig(d)})
    r = examen.resumen(df, n_hipotesis=8)
    print("Placebo (señal aleatoria):", json.dumps({k: r[k] for k in ("trimestres", "dif_medio", "t_nw", "p_holm", "aprueba")}, ensure_ascii=False))
    uni = (1 + df["universo"]).prod() ** (4 / len(df)) - 1
    print(f"Universo con mismo peso: {uni * 100:.1f} % anual en {len(df)} trimestres")
