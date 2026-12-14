"""Bloque 6 · Fuentes: comprueba cada fuente de la lista curada (scripts/datos/fuentes.json), trae lo último que ha publicado
(últimos 30 días, como mucho 5 piezas) y elige el «vídeo de la semana» general y por sector con reglas fijas.

Reglas fijadas el 1-dic-2026 antes de mirar (documento del proyecto «claude/fuentes-6-reglas.md»). Solo título, fecha, enlace y un
resumen corto de la propia fuente. Salida: data/fuentes.json. Las direcciones resueltas (pódcast y canales de vídeo) y el número de
fallos seguidos se guardan y se releen de la web publicada.
"""
import html
import json
import os
import re
import sys
import time
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetch_risk import http_get  # noqa: E402

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data")
LISTA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "datos", "fuentes.json")
SITE = os.environ.get("SITE_URL", "https://baigar04.github.io/screener/")
NOW = datetime.now(timezone.utc)
UA = "Mozilla/5.0 (X11; Linux x86_64) ScreenerPersonal/1.0 (+https://github.com/Baigar04/screener)"
DIAS, MAX_ITEMS, DIAS_VIDEO = 30, 5, 7
SECTORES = ["general", "tecnologia", "energia", "salud", "finanzas"]
ERRORS = []


def log(*a):
    print(*a, flush=True)


# ---------------------------------------------------------------- piezas puras (con tests)
def fecha(s):
    if not s:
        return None
    s = s.strip()
    try:
        d = parsedate_to_datetime(s)
    except (TypeError, ValueError):
        try:
            d = datetime.fromisoformat(s.replace("Z", "+00:00"))
        except ValueError:
            return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def limpio(s, n=180):
    t = re.sub(r"<[^>]+>", " ", html.unescape(s or ""))
    t = re.sub(r"\s+", " ", t).strip()
    return (t[: n - 1].rsplit(" ", 1)[0] + "…") if len(t) > n else t


def piezas(xml_txt):
    """RSS 2.0 o Atom → [(fecha, título, enlace, resumen)] ordenado del más reciente al más antiguo."""
    root = ET.fromstring(xml_txt)
    out = []
    for it in root.iter():
        tag = it.tag.split("}")[-1]
        if tag not in ("item", "entry"):
            continue
        g = {c.tag.split("}")[-1]: c for c in it}
        tit = limpio((g.get("title").text if g.get("title") is not None else "") or "", 160)
        link = ""
        for c in it:
            if c.tag.split("}")[-1] == "link":
                link = c.get("href") or (c.text or "").strip()
                if c.get("rel") in (None, "alternate"):
                    break
        if not link:   # pódcast sin <link>: el audio o el guid si es una dirección
            enc = g.get("enclosure")
            gu = g.get("guid")
            link = (enc.get("url") if enc is not None else "") or ((gu.text or "").strip() if gu is not None and (gu.text or "").startswith("http") else "")
        d = None
        for k in ("pubDate", "published", "updated", "date"):
            if g.get(k) is not None and g[k].text:
                d = fecha(g[k].text)
                if d:
                    break
        resumen = ""
        for k in ("description", "summary", "content"):
            if g.get(k) is not None and (g[k].text or ""):
                resumen = limpio(g[k].text)
                break
        if not resumen:
            for c in it.iter():
                if c.tag.split("}")[-1] == "description" and c.text:
                    resumen = limpio(c.text)
                    break
        if tit and link and d:
            out.append((d, tit, link, resumen))
    out.sort(key=lambda x: x[0], reverse=True)
    return out


def video_semana(fuentes, sector=None, ahora=None):
    """Regla fija: el vídeo más reciente de los últimos 7 días de una fuente de vídeo de nivel A; si no hay, de nivel B; si no, None.
    Fuera los vídeos cortos (/shorts/)."""
    ahora = ahora or NOW
    for nivel in ("A", "B"):
        cand = []
        for f in fuentes:
            if f["tipo"] != "video" or f["nivel"] != nivel or (sector and f["sector"] != sector):
                continue
            for it in f.get("items") or []:
                d = datetime.fromisoformat(it[0])
                if ahora - d <= timedelta(days=DIAS_VIDEO) and "/shorts/" not in it[2]:
                    cand.append((d, f, it))
        if cand:
            d, f, it = max(cand, key=lambda x: x[0])
            return {"fuente": f["nombre"], "id": f["id"], "nivel": f["nivel"], "fecha": it[0], "titulo": it[1], "url": it[2], "resumen": it[3]}
    return None


# ---------------------------------------------------------------- resolución de direcciones
def palabras(s):
    s = s.lower().replace("’", "'").replace("‘", "'")
    return set(re.findall(r"[a-z0-9']+", s))


GENERICAS = {"the", "and", "with", "from", "tv", "news", "official", "channel", "de", "la", "el", "los", "las", "y"}


def canal_coincide(nombre, titulo):
    """B1: el nombre de la fuente y el del canal comparten al menos una palabra propia (de 3 letras o más, no genérica).
    «Bloomberg Technology» ↔ «Bloomberg Tech» sí; «Bloomberg Television» ↔ un canal coreano, no."""
    if not titulo:
        return False
    a = {w for w in palabras(nombre) if len(w) >= 3 and w not in GENERICAS}
    b = {w for w in palabras(titulo) if len(w) >= 3 and w not in GENERICAS}
    return bool(a & b)


RESUELTAS_V = 3   # súbela para obligar a resolver de nuevo todas las direcciones guardadas


def titulo_canal(xml_txt):
    """Nombre del canal o del programa que declara el propio feed (RSS <channel><title> o Atom <feed><title>)."""
    m = re.search(r"<(?:channel|feed)\b[^>]*>.*?<title[^>]*>(.*?)</title>", xml_txt or "", re.S)
    if not m:
        return None
    t = re.sub(r"<!\[CDATA\[|\]\]>", "", m.group(1)).strip()
    return html.unescape(t)[:120] or None


def resolver(f, cache):
    if f.get("rss"):
        return f["rss"]
    if f["id"] in cache:
        return cache[f["id"]]
    if f.get("itunes"):
        terms = f["itunes"] if isinstance(f["itunes"], list) else [f["itunes"]]
        ok, vistos = [], set()
        for term in terms:
            j = json.loads(http_get("https://itunes.apple.com/search?" + urllib.parse.urlencode({"term": term, "media": "podcast", "limit": 25}), ua=UA))
            log(f"  iTunes «{term}»: " + " | ".join(f"{r.get('collectionName')} · {r.get('artistName')} · {'feed' if r.get('feedUrl') else 'sin feed'} ({(r.get('releaseDate') or '')[:10]})" for r in j.get("results", [])[:8]))
            for r in j.get("results", []):
                if r.get("feedUrl") and r["feedUrl"] not in vistos and palabras(term) <= palabras(r.get("collectionName", "") + " " + r.get("artistName", "")):
                    vistos.add(r["feedUrl"])
                    ok.append(r)
        if not ok:
            raise RuntimeError(f"Apple Podcasts no encuentra «{' / '.join(terms)}»")
        ok.sort(key=lambda r: r.get("releaseDate") or "", reverse=True)
        exactos = [r for r in ok if any(palabras(t) == palabras(r.get("collectionName", "")) for t in terms)]
        ok = exactos or ok   # el nombre exacto manda sobre programas derivados (ACQ2, «Acquired AI»…)
        # si hay varios, se queda con el feed que de verdad publica más reciente (Apple puede listar feeds abandonados)
        mejor, fmax = ok[0]["feedUrl"], ""
        for r in ok[:4]:
            try:
                its = piezas(http_get(r["feedUrl"], ua=UA, timeout=40, tries=1))
                d = max((x[0].isoformat() for x in its), default="")
                log(f"  feed {r['feedUrl'][:70]} · último {d[:10]}")
                if d > fmax:
                    mejor, fmax = r["feedUrl"], d
            except Exception as e:  # noqa: BLE001
                log(f"  feed {r['feedUrl'][:70]} · error {str(e)[:60]}")
        url = mejor
    elif f.get("youtube"):
        hs = f["youtube"] if isinstance(f["youtube"], list) else [f["youtube"]]
        url, last, vistos = None, None, []
        for h in hs:
            try:
                page = http_get(f"https://www.youtube.com/@{h}", ua=UA, timeout=40, tries=1)
                # primero el canal de la propia página (canónico o externalId); el primer «channelId» suelto
                # puede ser el de un vídeo recomendado (así Bloomberg Television acabó en un canal coreano)
                m = (re.search(r'<link rel="canonical" href="https://www\.youtube\.com/channel/(UC[\w-]{22})"', page)
                     or re.search(r'"externalId":"(UC[\w-]{22})"', page)
                     or re.search(r'"channelId":"(UC[\w-]{22})"', page) or re.search(r"channel/(UC[\w-]{22})", page))
                if not m:
                    continue
                cand = f"https://www.youtube.com/feeds/videos.xml?channel_id={m.group(1)}"
                # B1 (15-dic-2026): el canal encontrado tiene que llamarse como la fuente; si no, se prueba el siguiente
                t = titulo_canal(http_get(cand, ua=UA, timeout=40, tries=1))
                vistos.append(f"@{h} → {t or '—'}")
                if canal_coincide(f.get("canal") or f["nombre"], t):
                    url = cand
                    break
            except Exception as e:  # noqa: BLE001
                last = e
        if not url:
            raise RuntimeError(f"ningún canal se llama como la fuente ({'; '.join(vistos) or ', '.join('@' + h for h in hs)}){': ' + str(last)[:60] if last and not vistos else ''}")
    else:
        raise RuntimeError("sin dirección")
    cache[f["id"]] = url
    return url


def main():
    L = json.load(open(LISTA))["fuentes"]
    prev = {}
    try:
        prev = json.loads(http_get(SITE + "data/fuentes.json", ua=UA, tries=2))
    except Exception as e:  # noqa: BLE001
        log("Sin fuentes.json publicado:", str(e)[:80])
    cache = dict(prev.get("resueltas") or {})
    if prev.get("resueltas_v") != RESUELTAS_V:
        # B1 (9-dic-2026): direcciones resueltas antes del arreglo del resolutor (5e2dbea) pueden apuntar a otro canal
        # (Bloomberg Television → canal coreano); al cambiar la versión se vuelven a resolver todas una vez
        log(f"Caché de direcciones de la versión {prev.get('resueltas_v')} → se vacía y se resuelve de nuevo (versión {RESUELTAS_V})")
        cache = {}
    fallos_prev = {f["id"]: f.get("fallos", 0) for f in prev.get("fuentes") or []}
    out = []
    for f in L:
        r = {k: f.get(k) for k in ("id", "nombre", "tipo", "nivel", "estrella", "sector", "idioma", "web", "por_que")}
        if f.get("solo_enlace"):
            r.update({"estado": "solo enlace", "fallos": 0, "items": [], "revisar": False})
            out.append(r)
            continue
        try:
            url = resolver(f, cache)
            xml = http_get(url, ua=UA, timeout=60)
            its = piezas(xml)
            canal = titulo_canal(xml)
            log(f"      canal: {canal or '—'} · {url[:100]}")   # B1: qué canal resuelve cada fuente
            if f.get("youtube") and not canal_coincide(f.get("canal") or f["nombre"], canal):
                raise RuntimeError(f"el canal guardado «{canal}» no se llama como la fuente")
            if not its:
                # B1 (11-dic-2026): un canal que responde sin ninguna pieza no es «ok» (Bloomberg Television salía así,
                # apuntando a un canal vacío); cuenta como fallo y se vuelve a resolver la próxima vez
                raise RuntimeError(f"el canal responde sin ninguna pieza ({canal or url[:60]})")
            r["canal"] = canal
            r["ultimo"] = its[0][0].date().isoformat() if its else None
            r["items"] = [[d.isoformat(timespec="seconds"), t, link, res] for d, t, link, res in its if NOW - d <= timedelta(days=DIAS)][:MAX_ITEMS]
            r["estado"], r["fallos"] = "ok", 0
        except Exception as e:  # noqa: BLE001
            cache.pop(f["id"], None) if not f.get("rss") else None
            r["estado"], r["fallos"], r["items"] = "no responde", fallos_prev.get(f["id"], 0) + 1, []
            r["motivo"] = str(e)[:140]
            ERRORS.append({"fuente": f["nombre"], "serie": f["id"], "motivo": str(e)[:140]})
        r["revisar"] = r["fallos"] >= 3
        out.append(r)
        log(f"{f['nivel']} {f['tipo']:8} {f['nombre'][:38]:38} {r['estado']:12} último {r.get('ultimo')} · {len(r['items'])} piezas en 30 días")
        if r["items"]:   # fase 10: el título deja comprobar que el canal es el que dice ser (Bloomberg Television apuntaba a otro)
            log(f"      último título: {str(r['items'][0][1])[:90]}")
        time.sleep(0.4)
    vs = {"general": video_semana(out)}
    for s in SECTORES[1:]:
        vs[s] = video_semana(out, s)
    for k, v in vs.items():
        log(f"Vídeo de la semana · {k}: " + (f"{v['fuente']} · {v['fecha'][:10]} · {v['titulo'][:70]}" if v else "sin vídeo"))
    res = {"generado": NOW.isoformat(timespec="seconds"), "errores": ERRORS, "fuentes": out, "video_semana": vs,
           "resueltas": cache, "resueltas_v": RESUELTAS_V, "ok": sum(1 for x in out if x["estado"] == "ok"), "total": sum(1 for x in out if x["estado"] != "solo enlace"),
           "regla_video": "El vídeo más reciente de los últimos 7 días de una fuente de vídeo de nivel A; si no hay, de nivel B; sin vídeos cortos."}
    json.dump(res, open(os.path.join(DATA, "fuentes.json"), "w"), ensure_ascii=False, separators=(",", ":"))
    log(f"fuentes.json escrito · {res['ok']} de {res['total']} fuentes responden")
    return 0


if __name__ == "__main__":
    sys.exit(main())
