"""Bloque 6: lectura de feeds y regla del vídeo de la semana."""
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import fetch_fuentes as F  # noqa: E402

RSS = """<?xml version="1.0"?><rss version="2.0"><channel><title>X</title>
<item><title>Uno</title><link>https://a/1</link><pubDate>Mon, 30 Nov 2026 10:00:00 GMT</pubDate><description>&lt;p&gt;Resumen &amp;amp; más&lt;/p&gt;</description></item>
<item><title>Dos</title><link>https://a/2</link><pubDate>Tue, 01 Dec 2026 09:00:00 +0100</pubDate></item></channel></rss>"""
ATOM = """<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom" xmlns:media="http://search.yahoo.com/mrss/">
<entry><title>Vídeo</title><link rel="alternate" href="https://www.youtube.com/watch?v=1"/><published>2026-11-29T12:00:00+00:00</published>
<media:group><media:description>Desc</media:description></media:group></entry></feed>"""


def test_rss_y_atom():
    p = F.piezas(RSS)
    assert [x[1] for x in p] == ["Dos", "Uno"] and p[1][3] == "Resumen & más"
    a = F.piezas(ATOM)
    assert a[0][2] == "https://www.youtube.com/watch?v=1" and a[0][3] == "Desc"


def test_video_de_la_semana_prefiere_nivel_a_y_excluye_cortos():
    ahora = datetime(2026, 12, 1, tzinfo=timezone.utc)
    fs = [
        {"tipo": "video", "nivel": "B", "sector": "general", "nombre": "B1", "id": "b1", "items": [["2026-11-30T10:00:00+00:00", "b", "https://y/b", ""]]},
        {"tipo": "video", "nivel": "A", "sector": "general", "nombre": "A1", "id": "a1", "items": [["2026-11-29T10:00:00+00:00", "a", "https://y/a", ""],
                                                                                                 ["2026-11-30T12:00:00+00:00", "corto", "https://y/shorts/x", ""]]},
        {"tipo": "video", "nivel": "A", "sector": "tecnologia", "nombre": "T", "id": "t", "items": [["2026-11-10T10:00:00+00:00", "viejo", "https://y/t", ""]]},
    ]
    assert F.video_semana(fs, ahora=ahora)["titulo"] == "a"
    assert F.video_semana(fs, "tecnologia", ahora=ahora) is None
    assert F.video_semana(fs[:1], ahora=ahora)["titulo"] == "b"


def test_podcast_sin_link_usa_enclosure():
    from fetch_fuentes import piezas
    x = """<rss><channel><item><title>Ep 1</title><pubDate>Mon, 30 Nov 2026 10:00:00 GMT</pubDate>
    <guid isPermaLink="false">abc-123</guid><enclosure url="https://traffic.megaphone.fm/x.mp3" type="audio/mpeg"/></item></channel></rss>"""
    p = piezas(x)
    assert len(p) == 1 and p[0][2] == "https://traffic.megaphone.fm/x.mp3"


def test_titulo_canal_b1():
    """B1: el registro dice qué canal resuelve cada fuente (RSS y Atom de YouTube)."""
    import fetch_fuentes as F
    rss = "<rss><channel><title><![CDATA[Odd Lots]]></title><item><title>Ep 1</title></item></channel></rss>"
    atom = '<feed xmlns="http://www.w3.org/2005/Atom"><id>x</id><title>Bloomberg Television</title><entry><title>V</title></entry></feed>'
    assert F.titulo_canal(rss) == "Odd Lots"
    assert F.titulo_canal(atom) == "Bloomberg Television"
    assert F.titulo_canal("<html></html>") is None


def test_canal_coincide_b1():
    """B1 (15-dic): el canal encontrado tiene que llamarse como la fuente."""
    assert F.canal_coincide("Bloomberg Technology", "Bloomberg Tech")
    assert F.canal_coincide("Bloomberg Television", "Bloomberg Television")
    assert not F.canal_coincide("Bloomberg Television", "미소 다이어리 : 미소맘 계정")
    assert not F.canal_coincide("CNBC Television", None)
    assert not F.canal_coincide("The News Channel", "Official TV News")   # solo palabras genéricas no cuentan
