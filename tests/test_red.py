"""Ra3: extracción de clientes de los 10-K (reglas fijadas antes de mirar)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
import fetch_red as R  # noqa: E402


def test_extrae_porcentaje_del_ultimo_ejercicio():
    t = R.texto("<p>Sales to Apple accounted for 24%, 19% and 15% of our net revenue in fiscal 2025, 2024 and 2023, respectively.</p>")
    fr = R.frases_cliente(t, ["Apple"])
    assert fr and fr[0][0] == 24.0


def test_descarta_cuentas_a_cobrar_y_menores_del_10():
    t = R.texto("<p>Apple represented 31% of accounts receivable. Revenue from Apple was 4% of net sales. Apple was a big customer.</p>")
    assert R.frases_cliente(t, ["Apple"]) == []


def test_se_queda_con_el_mayor_y_palabra_completa():
    t = R.texto("<p>Revenue from Amazon was 12% of revenue. Amazon accounted for 35% of our net sales in 2025. Amazonia sales were 50% of revenue.</p>")
    b = R.mejor(R.frases_cliente(t, ["Amazon"]))
    assert b[0] == 35.0 and "Amazonia" not in b[1]


def test_descarta_porcentajes_combinados():
    t = R.texto("<p>Costco, Amazon and Walmart together accounted for 74% of net sales. Sales to Amazon and Target were 40% of revenue.</p>")
    assert R.frases_cliente(t, ["Amazon"]) == []
    t2 = R.texto("<p>Our largest customer, Amazon, accounted for 27.4% of net revenue in 2025.</p>")
    assert R.frases_cliente(t2, ["Amazon"])[0][0] == 27.4


def test_listas_con_respectively():
    t = R.texto("<p>Direct sales to Apple and Qualcomm accounted for 29.8% and 11.1% of our net sales, respectively, for 2025.</p>")
    assert R.frases_cliente(t, ["Apple"])[0][0] == 29.8
    t = R.texto("<p>Our largest customers, Target, Walmart, Ulta Beauty and Amazon, accounted for 23%, 16%, 12% and 12%, respectively, of our net sales.</p>")
    assert R.frases_cliente(t, ["Amazon"])[0][0] == 12.0
    t = R.texto("<p>Spotify, YouTube and Apple, accounted for approximately 47% of our revenues, respectively.</p>")
    assert R.frases_cliente(t, ["Apple"]) == []


REALES = [   # frases reales de la prueba del 1-dic (10-K), con el resultado correcto según lectura manual
    ("Apple", "Direct sales to Apple and Qualcomm accounted for 29.8% and 11.1% of our net sales, respectively, for the year ended December 31, 2025.", 29.8),
    ("Apple", "In the twelve months ended December 31, 2025, we derived 62% of our revenue and 61% of our total bookings from the Apple App Store, and 20% of our revenue and 21% of our total bookings from the Google Play Store.", None),
    ("Microsoft", "We derive a significant portion of our revenue from the sale of products made for video game platforms manufactured by third parties, such as Sony's PlayStation consoles and Microsoft's Xbox consoles, which comprised 39.0% of our net revenue.", None),
    ("Microsoft", "In 2025 , Digicomm represented 53.1% of our revenue and Microsoft represented 28.8% of our revenue.", 28.8),
    ("Microsoft", "During 2025, sales of Microsoft products accounted for approximately 17% of our consolidated net sales.", None),
    ("Amazon", "Revenue from Amazon marketplaces increased $636.5 million, or 37.9%, year-over-year and revenue not attributable to Amazon increased $68.7 million, or 59.9%, year-over-year.", None),
    ("Amazon", "During 2024, Mattel's three largest customers (Walmart at $1.17 billion, Target at $0.68 billion, and Amazon at $0.51 billion) accounted for approximately 44% of worldwide consolidated net sales.", None),
    ("Amazon", "In 2025, 2024 and 2023, e-retailer Amazon accounted for more than 10% of our net revenue, at 27.4%, 30.9%, and 30.7%, respectively.", 27.4),
    ("Amazon", "Sales to our next largest retailer, Amazon, represented approximately 20% of consolidated sales in fiscal year 2026.", 20.0),
    ("Amazon", "Our largest customers, Target, Walmart, Amazon and Sephora, accounted for 18%, 13%, 11% and 10%, respectively, of our net sales in the fiscal year ended March 31, 2026.", 11.0),
    ("Amazon", 'Amazon.com, Inc. and its affiliates ("Amazon") represented 10.6 %, 11.8 % and 11.8 % of our consolidated revenues, respectively.', 10.6),
    ("Amazon", "For the fiscal years ended December 31, 2025, 2024, and 2023, Amazon accounted for less than 10% of total revenue.", None),
    ("Meta", "Our largest client, Meta, generated 26% of our revenue for the fiscal year ended December 31, 2025 .", 26.0),
]


def test_frases_reales():
    for nombre, f, esperado in REALES:
        r = R.mejor(R.frases_cliente(R.texto(f"<p>{f}</p>"), [nombre]))
        got = r[0] if r else None
        assert got == esperado, (f[:70], got, esperado)


def test_ejercicio_mas_reciente_compras_y_segmentos():
    t = R.texto("<p>In 2025 , Digicomm represented 53.1% of our revenue and Microsoft represented 28.8% of our revenue. "
                "In 2024, Microsoft, Digicomm and Oracle represented 43.7 %, 35.1 % and 12.4 % of its revenue, respectively.</p>")
    assert R.mejor(R.frases_cliente(t, ["Microsoft"]))[0] == 28.8
    t = R.texto("<p>Purchases from Microsoft and TD Synnex accounted for approximately 32% and 12%, respectively, of our aggregate purchases in 2025.</p>")
    assert R.frases_cliente(t, ["Microsoft"]) == []
    t = R.texto("<p>Google LLC at The Landmark accounted for approximately 13.3%, 12.3%, and 10.4% of total office segment revenues for 2025, 2024 and 2023, respectively.</p>")
    assert R.frases_cliente(t, ["Google"]) == []


def test_examen_contagio_detecta_arrastre():
    import numpy as np
    import pandas as pd
    idx = pd.date_range("2016-01-31", periods=90, freq="ME")
    rng = np.random.default_rng(1)
    g = pd.Series(100 * np.cumprod(1 + rng.normal(0, 0.05, 90)), index=idx)
    rg = g.pct_change().fillna(0).values
    sup = 100 * np.cumprod(1 + np.r_[0, 0.8 * rg[:-1]] + rng.normal(0, 0.01, 90))   # el proveedor sigue al cliente un mes después
    M = pd.DataFrame({"AAPL": g, "SUP": sup, "IDX": 100.0}, index=idx)
    enl = [["SUP", "AAPL", 30.0, f"{y}-02-15"] for y in range(2015, 2024)]
    ex = R.examen_contagio(enl, M, {"SUP": M["IDX"]})
    assert ex["media"] > 0 and ex["t"] > 2 and ex["meses"] >= 60
    assert ex["aprueba"] is False          # un solo enlace: no llega a 10
