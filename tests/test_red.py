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
