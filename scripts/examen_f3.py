"""Fase 3 · examen de las 8 señales con el protocolo de la fase 2. Escribe hist/examen_f3.json y lo resume en pantalla.
Reglas: «claude/senales-f3-reglas.md» y «claude/examen-f2-reglas.md»."""
import json, os, sys, time
from datetime import date

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import examen, historico as h, panel, senales as S  # noqa: E402


def main():
    t0 = time.time()
    U, P, F = h.cargar("universo.pkl.gz"), h.cargar("precios.pkl.gz"), h.cargar("fund.pkl.gz")
    I = h.cargar("insiders.pkl.gz", {"compras": []})
    R, elig, sector, X = panel.construir(U, P, F)
    PX = X["PX"]
    flot = {y: dict(l) for y, l in U["miembros"].items()}
    reb = examen.fechas_rebalanceo(R.index)
    E = {d: elig(d) for d in reb}
    print(f"Panel listo: {len(reb)} rebalanceos, {len(R.columns)} series ({time.time() - t0:.0f} s)", flush=True)

    def valor(d, c):
        y = panel.cesta(d.date())
        f = flot.get(y, {}).get(c)
        if not f or c not in PX:
            return None
        s = PX[c]
        p30 = s.loc[pd.Timestamp(y, 6, 16):pd.Timestamp(y, 7, 14)].dropna()
        pd_ = s.get(d)
        if p30.empty or pd_ is None or pd_ != pd_:
            return None
        return f * pd_ / p30.iloc[0]

    cache = {}
    for clave, nombre, fn in S.SEÑALES:
        vals = {}
        for d in reb:
            ds = d.date().isoformat()
            out = {}
            for c in E[d]:
                H = F["hechos"].get(c)
                if not H:
                    continue
                try:
                    v = fn(H, ds, valor=valor(d, c) if clave == "fcf_yield" else None)
                except Exception:  # noqa: BLE001
                    v = None
                if v is not None and np.isfinite(v):
                    out[c] = v
            vals[d] = out
        cache[clave] = vals
        cob = np.mean([len(vals[d]) / max(1, len(E[d])) for d in reb])
        print(f"  {nombre}: cobertura media {cob * 100:.0f} % de los elegibles ({time.time() - t0:.0f} s)", flush=True)

    res = {}
    for clave, nombre, fn in S.SEÑALES:
        df = examen.examinar(R, lambda d: E.get(d) or elig(d), sector, lambda d, c=clave: cache[c].get(d, {}))
        res[clave] = {"nombre": nombre, "df": df}

    # señal 8: compras oportunistas de directivos (variante de cartera fijada antes)
    if I["compras"]:
        II = S.preparar_insiders(I)
        hasta = II["ultimo"]
        df8 = examen.examinar_cartera(R, lambda d: E.get(d) or elig(d), lambda d, e: S.compradores(II, d.date().isoformat(), e), hasta=hasta)
        res["directivos"] = {"nombre": "Compras oportunistas de directivos", "df": df8, "nota": f"Form 4 hasta {hasta}: rebalanceos posteriores fuera"}

    ps = {k: examen.p_unilateral(examen.newey_west_t(v["df"]["dif"].values)) for k, v in res.items()}
    claves = list(ps)
    adj = dict(zip(claves, examen.holm([ps[k] for k in claves])))
    salida = {"generado": h.NOW.isoformat(timespec="seconds"), "hipotesis": len(claves), "reglas": ["claude/senales-f3-reglas.md", "claude/examen-f2-reglas.md"], "senales": {}}
    print("\nResultado (diferencial neto mejor − peor por trimestre):", flush=True)
    for k in claves:
        df = res[k]["df"]
        r = examen.resumen(df, n_hipotesis=len(claves), p_ajustado=adj[k])
        r["nombre"] = res[k]["nombre"]
        r["serie"] = df.to_dict("records")
        if res[k].get("nota"):
            r["nota"] = res[k]["nota"]
        salida["senales"][k] = r
        print(f"  {r['nombre']:<40} {r['trimestres']:>3} trim · {r['dif_medio'] * 100:+.2f} %/trim ({r['dif_anual'] * 100:+.1f} %/año) · t {r['t_nw']:.2f} · p Holm {r['p_holm']:.3f}"
              f" · IC90 [{r['ic90'][0] * 100:+.2f}, {r['ic90'][1] * 100:+.2f}] · años+ {r['anios_pos'] * 100:.0f} % · mitades {r['mitades'][0] * 100:+.2f}/{r['mitades'][1] * 100:+.2f}"
              f" → {'APRUEBA' if r['aprueba'] else 'no aprueba'}", flush=True)
    with open(os.path.join(h.HIST, "examen_f3.json"), "w") as f:
        json.dump(salida, f, ensure_ascii=False, indent=1, default=float)


if __name__ == "__main__":
    main()
