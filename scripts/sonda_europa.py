"""Fase 13 · sonda: qué dan filings.xbrl.org (ESEF) y la CNMV, y cuántos valores europeos del universo se pueden cruzar.
Solo explora e imprime; no escribe datos de la web."""
import collections
import gzip
import io
import json
import re
import sys
import unicodedata
import urllib.request

UA = "Screener Baigar04 (https://github.com/Baigar04/screener)"
API = "https://filings.xbrl.org"


def get(url, raw=False, timeout=60):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/vnd.api+json, application/json, */*", "Accept-Encoding": "gzip"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        b = r.read()
        if r.headers.get("Content-Encoding") == "gzip" or b[:2] == b"\x1f\x8b":
            b = gzip.GzipFile(fileobj=io.BytesIO(b)).read()
        return b if raw else json.loads(b)


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    stop = {"sa", "s", "a", "se", "ag", "nv", "n", "v", "plc", "spa", "p", "the", "group", "groupe", "holding", "holdings", "de", "y", "et", "and", "co", "kgaa", "oyj", "ab", "asa", "as", "sociedad", "anonima", "societe", "anonyme", "inc", "ltd", "limited", "corporation", "corp", "company", "the"}
    return " ".join(w for w in s.split() if w not in stop)


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "cnmv":
        return cnmv()
    # 1) índice de un año
    for y in (2025, 2024):
        try:
            idx = get(f"{API}/indexes/filings-{y}.json", timeout=180)
            data = idx.get("data", [])
            print(f"ÍNDICE {y}: {len(data)} presentaciones")
            c = collections.Counter(d["attributes"].get("country") for d in data)
            print("  por país:", c.most_common(30))
            print("  atributos de una:", sorted(data[0]["attributes"].keys()))
            print("  relaciones:", list((data[0].get("relationships") or {}).keys()))
            print("  ejemplo:", json.dumps(data[0]["attributes"], ensure_ascii=False)[:700])
            break
        except Exception as e:  # noqa: BLE001
            print(f"ÍNDICE {y}: error {e}")
            data = []
    # 2) entidades ES por la API (nombre y LEI)
    try:
        r = get(f"{API}/api/filings?filter[country]=ES&page[size]=5&sort=-date_added&include=entity")
        print("API ES filings:", len(r.get("data", [])), "· incluidos:", len(r.get("included", [])))
        for d in r.get("data", [])[:5]:
            a = d["attributes"]
            print("  ", a.get("period_end"), a.get("date_added"), a.get("json_url"), a.get("fxo_id"))
        for e in r.get("included", [])[:5]:
            print("   entidad:", json.dumps(e.get("attributes"), ensure_ascii=False)[:300])
    except Exception as e:  # noqa: BLE001
        print("API ES error", e)
    # 3) un xBRL-JSON (Inditex si está; si no, el primero ES)
    try:
        r = get(f"{API}/api/entities?filter[name]=INDUSTRIA DE DISEÑO TEXTIL SOCIEDAD ANONIMA".replace(" ", "%20").replace("Ñ", "%C3%91"))
        print("Inditex entidad:", json.dumps(r.get("data", [])[:1], ensure_ascii=False)[:500])
    except Exception as e:  # noqa: BLE001
        print("entidad Inditex error", e)
    try:
        r = get(f"{API}/api/filings?filter[country]=ES&page[size]=50&sort=-period_end")
        cand = [d for d in r.get("data", []) if d["attributes"].get("json_url")]
        a = cand[0]["attributes"]
        j = get(API + a["json_url"], timeout=180)
        facts = j.get("facts", {})
        print("xBRL-JSON:", a.get("json_url"), "· hechos:", len(facts))
        conc = collections.Counter(f["dimensions"]["concept"] for f in facts.values())
        claves = ["ifrs-full:Revenue", "ifrs-full:ProfitLoss", "ifrs-full:ProfitLossAttributableToOwnersOfParent", "ifrs-full:Equity",
                  "ifrs-full:EquityAttributableToOwnersOfParent", "ifrs-full:Assets", "ifrs-full:CashAndCashEquivalents",
                  "ifrs-full:ProfitLossFromOperatingActivities", "ifrs-full:BasicEarningsLossPerShare", "ifrs-full:DilutedEarningsLossPerShare",
                  "ifrs-full:Borrowings", "ifrs-full:CurrentBorrowings", "ifrs-full:NoncurrentBorrowings", "ifrs-full:NumberOfSharesOutstanding"]
        for k in claves:
            ej = [f for f in facts.values() if f["dimensions"]["concept"] == k and len(f["dimensions"]) <= 4][:2]
            print(f"   {k}: {conc.get(k, 0)} · {[ (f['dimensions'].get('period'), f['dimensions'].get('unit'), f.get('value')) for f in ej]}")
        print("   dimensiones de un hecho:", list(next(iter(facts.values()))["dimensions"].keys()))
    except Exception as e:  # noqa: BLE001
        print("xBRL-JSON error", e)
    # 4) cruce con el universo publicado
    try:
        U = json.load(open("data/universe.json"))["filas"]
        eu = [r for r in U if (r.get("region") or "").startswith("Europ") or r.get("sym", "").split(".")[-1] in {"MC", "PA", "DE", "MI", "AS", "BR", "LS", "HE", "ST", "CO", "OL", "VI", "IR", "SW", "L"}]
        print("Universo europeo:", len(eu), collections.Counter(r["sym"].split(".")[-1] for r in eu if "." in r["sym"]).most_common(20))
        ents = {}
        for d in data:
            a = d["attributes"]
            ents.setdefault(a.get("country"), set())
        print("  (cruce por nombre: pendiente de ver si el índice trae nombre de entidad)")
        print("  ejemplo de fila del universo:", {k: eu[0].get(k) for k in ("sym", "nombre", "pais", "region", "isin")})
    except Exception as e:  # noqa: BLE001
        print("universo error", e)
    cnmv()


def cnmv_post():
    """Consulta real: notificaciones de directivos de Inditex (LEI) en los últimos 6 meses."""
    import http.cookiejar
    import urllib.parse
    cj = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    url = "https://www.cnmv.es/portal/consultas/directivos-consulta?lang=es"
    h = {"User-Agent": "Mozilla/5.0 (Screener Baigar04; +https://github.com/Baigar04/screener)"}
    b = op.open(urllib.request.Request(url, headers=h), timeout=60).read().decode("utf-8", "ignore")
    campos = dict(re.findall(r'<input[^>]*name="(__[A-Z]+)"[^>]*value="([^"]*)"', b))
    datos = {**campos, "ctl00$ContentPrincipal$txtLEI": "549300LKQ7HGFC1G2D69", "ctl00$ContentPrincipal$txtNombre": "",
             "ctl00$ContentPrincipal$txtDeclarante": "", "ctl00$ContentPrincipal$txtFechaD": "01/06/2026",
             "ctl00$ContentPrincipal$txtFechaH": "09/12/2026", "ctl00$ContentPrincipal$btnBuscar": "Buscar"}
    r = op.open(urllib.request.Request(url, data=urllib.parse.urlencode(datos).encode(), headers={**h, "Content-Type": "application/x-www-form-urlencoded", "Referer": url}), timeout=60)
    t = r.read().decode("utf-8", "ignore")
    print("CNMV POST:", r.status, len(t), "bytes · tablas:", len(re.findall(r"<table", t)), "· filas:", len(re.findall(r"<tr", t)))
    tab = re.findall(r"<table.*?</table>", t, re.S)
    if tab:
        txt = re.sub(r"<[^>]+>", " | ", tab[0])
        print("   primera tabla:", re.sub(r"\s+", " ", txt)[:1500])
    print("   enlaces a documentos:", re.findall(r'href="([^"]*(?:\.pdf|Ver|Documento|aspx\?[^"]*)[^"]*)"', t)[:8])
    i = t.find("Inditex") if "Inditex" in t else t.find("INDUSTRIA")
    print("   contexto:", re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t[max(0, i - 200): i + 1500]))[:1200] if i >= 0 else "sin mención a Inditex")


def cnmv():
    try:
        cnmv_post()
    except Exception as e:  # noqa: BLE001
        print("CNMV POST error", e)
    for url in ("https://www.cnmv.es/portal/consultas/directivos-consulta?lang=es",
                "https://www.cnmv.es/portal/Consultas/Notificacion-Directivos?lang=es&nif=A39000013",
                "https://www.cnmv.es/portal/Consultas/Notificacion-Directivos"):
        try:
            b = get(url, raw=True, timeout=60).decode("utf-8", "ignore")
            print("CNMV", url, "·", len(b), "bytes · formularios:", len(re.findall(r"<form", b)), "· tablas:", len(re.findall(r"<table", b)),
                  "· enlaces xml/csv:", re.findall(r'href="([^"]+\.(?:xml|csv|xlsx))"', b)[:5])
            print("   título:", re.findall(r"<title>(.*?)</title>", b, re.S)[:1])
            for f in re.findall(r"<form[^>]*>", b)[:2]:
                print("   form:", f[:200])
            print("   inputs:", sorted(set(re.findall(r'<input[^>]*name="([^"]+)"', b)))[:40])
            for sel in re.findall(r'<select[^>]*name="([^"]+)"[^>]*>(.*?)</select>', b, re.S)[:5]:
                ops = re.findall(r'<option[^>]*value="([^"]*)"[^>]*>([^<]*)', sel[1])
                print("   select:", sel[0], len(ops), ops[:4])
            print("   enlaces con «directivo»:", sorted(set(re.findall(r'href="([^"]*[Dd]irectiv[^"]*)"', b)))[:10])
            print("   scripts de datos:", re.findall(r'(https?://[^"\' ]+(?:api|ashx|json|svc)[^"\' ]*)', b)[:10])
        except Exception as e:  # noqa: BLE001
            print("CNMV", url, "error", e)
    sys.stdout.flush()


if __name__ == "__main__":
    main()
