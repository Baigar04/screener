"""Fase 13a · cuentas anuales oficiales de los valores europeos (ESEF, filings.xbrl.org).
Reglas fijadas antes en «claude/europa-f13-reglas.md».

Entrada: data/universe.json (valores europeos), caché data/esef_cache.json (de la rama «esef»).
Salida: data/esef.json {"generado", "cruce": {país: [cruzados, en el universo]}, "sim": {SYM: {"lei", "nombre", "moneda", "a": [[cierre, alta, v, ebit, bn, pat, act, caja, bpa, bpa_dil, acc, informe], …]}}}
        data/esef_cache.json (incremental).
"""
import gzip
import io
import json
import os
import re
import sys
import time
import unicodedata
import urllib.request
from datetime import date, datetime, timezone

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
SITE = os.environ.get("SITE_URL", "https://baigar04.github.io/screener/")
API = "https://filings.xbrl.org"
UA = "Screener Baigar04 (https://github.com/Baigar04/screener)"
# sufijo de la bolsa en Yahoo → país del emisor en filings.xbrl.org
PAIS = {"MC": "ES", "PA": "FR", "DE": "DE", "F": "DE", "MI": "IT", "AS": "NL", "BR": "BE", "LS": "PT", "HE": "FI", "ST": "SE",
        "CO": "DK", "OL": "NO", "VI": "AT", "IR": "IE", "L": "GB", "WA": "PL", "AT": "GR"}
MAX_DESCARGAS = int(os.environ.get("ESEF_MAX", "400"))   # informes nuevos por ejecución
MAX_MIN = float(os.environ.get("ESEF_MIN", "25"))          # minutos como mucho
DESDE = "2020-01-01"
FORMAS = {"sa", "s", "a", "se", "ag", "nv", "n", "v", "plc", "spa", "p", "the", "group", "groupe", "holding", "holdings", "de", "y", "et",
          "and", "co", "kgaa", "oyj", "ab", "asa", "as", "sociedad", "anonima", "societe", "anonyme", "inc", "ltd", "limited", "corporation",
          "corp", "company", "publ", "abp", "nyrt", "sab", "socimi", "bv", "gmbh", "kg", "srl", "sgps", "sca", "cie", "ord", "shs"}
CONCEPTOS = {
    "v": ["ifrs-full:Revenue", "ifrs-full:RevenueFromContractsWithCustomers"],
    "ebit": ["ifrs-full:ProfitLossFromOperatingActivities"],
    "bn": ["ifrs-full:ProfitLossAttributableToOwnersOfParent", "ifrs-full:ProfitLoss"],
    "pat": ["ifrs-full:EquityAttributableToOwnersOfParent", "ifrs-full:Equity"],
    "act": ["ifrs-full:Assets"],
    "caja": ["ifrs-full:CashAndCashEquivalents"],
    "bpa": ["ifrs-full:BasicEarningsLossPerShare"],
    "bpa_dil": ["ifrs-full:DilutedEarningsLossPerShare"],
}
INSTANTE = {"pat", "act", "caja"}
ERRORS = []


def log(*a):
    print(*a, flush=True)


def get(url, timeout=90):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/vnd.api+json, application/json", "Accept-Encoding": "gzip"})
    for intento in range(3):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                b = r.read()
            if b[:2] == b"\x1f\x8b":
                b = gzip.GzipFile(fileobj=io.BytesIO(b)).read()
            return json.loads(b)
        except Exception as e:  # noqa: BLE001
            if intento == 2:
                raise
            time.sleep(3 * (intento + 1))
    return None


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    return " ".join(w for w in s.split() if w not in FORMAS)


def parecido(a, b):
    A, B = set(a.split()), set(b.split())
    return len(A & B) / len(A | B) if A and B else 0.0


# Emisores fijados a mano cuando el nombre no basta (varias entidades del grupo con nombre casi igual).
# Cada LEI comprobado en una fuente oficial; se aplica solo si ese LEI está entre las entidades con informes ESEF.
LEI_MANUAL = {
    "SAN.MC": "5493006QMFDDMYWIAM13",   # Banco Santander, S.A. (lista de IFM del Banco de España, ES0049), 10-dic-2026
}


def cruzar(entidades, filas):
    """entidades: {lei: (nombre, país)}; filas: universo europeo. Devuelve {sym: lei} solo con cruces únicos y seguros."""
    por_pais = {}
    for lei, (nom, pais) in entidades.items():
        por_pais.setdefault(pais, []).append((lei, norm(nom)))
    out = {}
    for r in filas:
        pais = PAIS.get(r["sym"].rsplit(".", 1)[-1]) if "." in r["sym"] else None
        if not pais or pais not in por_pais:
            continue
        n = norm(r.get("nombre") or "")
        if not n:
            continue
        exactos = {lei for lei, e in por_pais[pais] if e == n}
        if len(exactos) == 1:
            out[r["sym"]] = exactos.pop()
            continue
        if exactos:
            continue
        cand = sorted(((parecido(n, e), lei) for lei, e in por_pais[pais]), reverse=True)
        if cand and cand[0][0] >= 0.8 and (len(cand) == 1 or cand[1][0] < 0.8):
            out[r["sym"]] = cand[0][1]
    # dos valores con el mismo emisor (p. ej. dos clases de acción): se quedan ambos (mismas cuentas)
    for sym, lei in LEI_MANUAL.items():
        if lei in entidades and any(r["sym"] == sym for r in filas):
            out[sym] = lei
    return out


def sin_cruce(entidades, filas, cruce):
    """Valores con país cubierto que no se cruzan, y por qué: «varios emisores» (nombre repetido) o «sin emisor parecido»."""
    por_pais = {}
    for lei, (nom, pais) in entidades.items():
        por_pais.setdefault(pais, []).append(norm(nom))
    out = {"varios emisores": [], "sin emisor parecido": []}
    for r in filas:
        pais = PAIS.get(r["sym"].rsplit(".", 1)[-1]) if "." in r["sym"] else None
        if r["sym"] in cruce or not pais or pais not in por_pais:
            continue
        n = norm(r.get("nombre") or "")
        out["varios emisores" if sum(1 for e in por_pais[pais] if e == n or parecido(n, e) >= 0.8) > 1 else "sin emisor parecido"].append(r["sym"])
    return out


def _fin_ok(periodo, cierre, instante):
    """xBRL-JSON da el fin como el día siguiente a las 00:00 (fin exclusivo)."""
    try:
        siguiente = date.fromordinal(date.fromisoformat(cierre).toordinal() + 1).isoformat()
    except ValueError:
        return False
    if instante:
        return "/" not in periodo and periodo[:10] in (siguiente, cierre)
    if "/" not in periodo:
        return False
    a, b = periodo.split("/")
    if b[:10] not in (siguiente, cierre):
        return False
    dias = (date.fromisoformat(b[:10]) - date.fromisoformat(a[:10])).days
    return 330 <= dias <= 400


def extraer(xj, cierre):
    """Hechos sin dimensiones del ejercicio que cierra en `cierre`. Devuelve (datos, moneda, motivo|None)."""
    facts = (xj or {}).get("facts") or {}
    por = {}
    for f in facts.values():
        d = f.get("dimensions") or {}
        if set(d) - {"concept", "entity", "period", "unit", "language"}:
            continue
        por.setdefault(d.get("concept"), []).append(f)
    out, moneda = {}, None
    for k, conc in CONCEPTOS.items():
        for c in conc:
            vals = []
            for f in por.get(c, []):
                d = f["dimensions"]
                if not _fin_ok(d.get("period") or "", cierre, k in INSTANTE):
                    continue
                try:
                    vals.append((float(f.get("value")), d.get("unit") or ""))
                except (TypeError, ValueError):
                    continue
            if vals:
                out[k] = vals[0][0]
                u = vals[0][1]
                if k in ("v", "bn") and u.startswith("iso4217:") and not moneda:
                    moneda = u.split(":")[1].split("/")[0]
                break
    if not out:
        return None, None, "sin hechos del ejercicio"
    # controles de cordura
    if out.get("pat") is not None and out.get("bn") is not None and out["pat"] == out["bn"]:
        return None, moneda, "patrimonio igual al beneficio (etiqueta errónea)"
    if out.get("act") is not None and out.get("pat") is not None and out["act"] < out["pat"]:
        return None, moneda, "activos menores que el patrimonio"
    bpa = out.get("bpa")
    out["acc"] = out["bn"] / bpa if out.get("bn") and bpa and abs(bpa) > 1e-9 and out["bn"] / bpa > 0 else None
    if out.get("bpa_dil") is not None and bpa is not None and bpa > 0 and not (0.5 * bpa <= out["bpa_dil"] <= 1.05 * bpa):
        out["bpa_dil"] = None   # BPA diluido incoherente con el básico: se descarta ese dato
    return out, moneda, None


def listar(cache, pais, limite_paginas=80):
    """Presentaciones del país (más recientes primero) hasta encontrar una página ya conocida."""
    nuevas = 0
    for pag in range(1, limite_paginas + 1):
        url = f"{API}/api/filings?filter[country]={pais}&include=entity&sort=-date_added&page[size]=100&page[number]={pag}"
        try:
            r = get(url)
        except Exception as e:  # noqa: BLE001
            ERRORS.append({"pais": pais, "pagina": pag, "motivo": str(e)[:160]})
            break
        ents = {e["id"]: e.get("attributes") or {} for e in r.get("included") or [] if e.get("type") == "entity"}
        data = r.get("data") or []
        if not data:
            break
        conocidas = 0
        for d in data:
            a = d.get("attributes") or {}
            fid = a.get("fxo_id")
            if not fid:
                continue
            if fid in cache["filings"]:
                conocidas += 1
                continue
            rel = ((d.get("relationships") or {}).get("entity") or {}).get("data") or {}
            ent = ents.get(rel.get("id")) or {}
            lei = ent.get("identifier") or fid.split("-")[0]
            if (a.get("period_end") or "") < DESDE:
                continue
            cache["filings"][fid] = {"lei": lei, "pais": pais, "cierre": a.get("period_end"), "alta": (a.get("date_added") or "")[:10],
                                     "json": a.get("json_url"), "informe": a.get("viewer_url") or a.get("report_url")}
            cache["entidades"][lei] = [ent.get("name") or cache["entidades"].get(lei, [""])[0], pais]
            nuevas += 1
        if conocidas == len(data):
            break
    return nuevas


def main():
    t0 = time.time()
    os.makedirs(DATA, exist_ok=True)
    try:   # caché de la rama esef (la copia el flujo esef.yml en data/)
        cache = json.load(open(os.path.join(DATA, "esef_cache.json")))
    except Exception:  # noqa: BLE001
        cache = {}
    cache.setdefault("filings", {})
    cache.setdefault("entidades", {})
    U = json.load(open(os.path.join(DATA, "universe.json")))["filas"]
    eu = [r for r in U if "." in r["sym"] and r["sym"].rsplit(".", 1)[-1] in PAIS]
    paises = sorted({PAIS[r["sym"].rsplit(".", 1)[-1]] for r in eu})
    for p in paises:
        if (time.time() - t0) / 60 > MAX_MIN * 0.6:
            log(f"{p}: sin tiempo para listar (se sigue en la próxima ejecución)")
            continue
        n = listar(cache, p)
        log(f"{p}: {n} presentaciones nuevas")
    ents = {lei: tuple(v) for lei, v in cache["entidades"].items()}
    cruce = cruzar(ents, eu)
    leis = set(cruce.values())
    log(f"Cruce: {len(cruce)} valores europeos con emisor ESEF de {len(eu)} (a mano: {sum(1 for k in LEI_MANUAL if k in cruce)})")
    for motivo, syms in sin_cruce(ents, eu, cruce).items():   # medida del problema de raíz, no solo del caso
        log(f"Sin cruce · {motivo}: {len(syms)}" + (f" · {', '.join(syms[:25])}" if syms else ""))
    # descargar los informes pendientes de los emisores cruzados (los más recientes primero)
    pend = sorted((f for f in cache["filings"].items() if f[1]["lei"] in leis and "datos" not in f[1] and "motivo" not in f[1] and f[1].get("json")),
                  key=lambda x: x[1]["cierre"] or "", reverse=True)
    hechas = 0
    for fid, f in pend:
        if hechas >= MAX_DESCARGAS or (time.time() - t0) / 60 > MAX_MIN:
            break
        try:
            xj = get(API + f["json"], timeout=120)
            datos, moneda, motivo = extraer(xj, f["cierre"])
            if motivo:
                f["motivo"] = motivo
            else:
                f["datos"], f["moneda"] = datos, moneda
        except Exception as e:  # noqa: BLE001
            ERRORS.append({"informe": fid, "motivo": str(e)[:160]})
        hechas += 1
    log(f"Informes descargados: {hechas} · pendientes: {max(0, len(pend) - hechas)}")
    # salida por valor: un ejercicio por cierre (la primera presentación conocida)
    por_lei = {}
    for fid, f in cache["filings"].items():
        if "datos" not in f:
            continue
        por_lei.setdefault(f["lei"], {})
        prev = por_lei[f["lei"]].get(f["cierre"])
        if prev is None or f["alta"] < prev["alta"]:
            por_lei[f["lei"]][f["cierre"]] = f
    sim = {}
    for s, lei in cruce.items():
        anios = sorted(por_lei.get(lei, {}).values(), key=lambda f: f["cierre"])
        if not anios:
            continue
        d = lambda f, k: f["datos"].get(k)  # noqa: E731
        sim[s] = {"lei": lei, "nombre": ents[lei][0], "moneda": anios[-1].get("moneda"),
                  "a": [[f["cierre"], f["alta"], d(f, "v"), d(f, "ebit"), d(f, "bn"), d(f, "pat"), d(f, "act"), d(f, "caja"),
                         d(f, "bpa"), d(f, "bpa_dil"), d(f, "acc"), f.get("informe")] for f in anios]}
    por_pais = {}
    for r in eu:
        p = PAIS[r["sym"].rsplit(".", 1)[-1]]
        c = por_pais.setdefault(p, [0, 0, 0])
        c[1] += 1
        c[0] += r["sym"] in cruce
        c[2] += r["sym"] in sim
    out = {"generado": datetime.now(timezone.utc).isoformat(timespec="seconds"), "fuente": "filings.xbrl.org (ESEF)",
           "cruce": {p: {"cruzados": c[0], "con_cuentas": c[2], "universo": c[1]} for p, c in sorted(por_pais.items())},
           "pendientes": max(0, len(pend) - hechas), "sim": sim, "errores": ERRORS[:50]}
    json.dump(out, open(os.path.join(DATA, "esef.json"), "w"), ensure_ascii=False, separators=(",", ":"))
    json.dump(cache, open(os.path.join(DATA, "esef_cache.json"), "w"), ensure_ascii=False, separators=(",", ":"))
    log(f"esef.json: {len(sim)} valores con cuentas · errores {len(ERRORS)}")
    for p, c in sorted(por_pais.items()):
        log(f"   {p}: cruzados {c[0]} · con cuentas {c[2]} · en el universo {c[1]}")
    for s in ("ITX.MC", "SAN.MC", "IBE.MC", "MC.PA", "SAP.DE"):
        if s in sim:
            log(f"   muestra {s}: {sim[s]['nombre']} · {sim[s]['moneda']} · {sim[s]['a'][-1][:11]}")
        else:
            log(f"   muestra {s}: sin cuentas ({'cruzado' if s in cruce else 'sin cruce'})")


if __name__ == "__main__":
    sys.exit(main())
