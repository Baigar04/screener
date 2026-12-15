"""Fase 13 · historia de múltiplos con cuentas ESEF: cada mes usa el ejercicio más reciente ya dado de alta, aunque después
se vuelva a presentar un ejercicio viejo (Santander presentó otra vez 2020 el 20-oct-2026 y tapaba el de 2025)."""
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NOMBRES = "MIN_HIST,MULT,dias,ajustar,puntos,percentil,mediana,lectura,A,historiaAnual"


def js(expr):
    out = subprocess.run(["node", str(ROOT / "tests/js_eval.mjs"), str(ROOT / "assets/multiplos.js"), NOMBRES, expr],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def test_presentacion_tardia_de_un_ejercicio_viejo_no_tapa_el_ultimo():
    # precios diarios de 2022 a dic-2026 (planos) y ejercicios 2020-2025; 2020 se vuelve a presentar en oct-2026
    expr = """(() => {
      const t = [], c = []; for (let d = new Date('2022-01-03'); d <= new Date('2026-12-14'); d.setDate(d.getDate() + 1)) {
        if (d.getDay() % 6) { t.push(d.toISOString().slice(0, 10)); c.push(5); } }
      const fila = (cierre, alta, bpa) => [cierre, alta, 1e9, null, null, 5e9, null, null, bpa, bpa, 1e9];
      const esef = { moneda: 'EUR', a: [fila('2020-12-31', '2026-10-20', -0.5), fila('2021-12-31', '2022-03-18', 0.44), fila('2022-12-31', '2023-03-14', 0.54),
        fila('2023-12-31', '2024-03-21', 0.65), fila('2024-12-31', '2025-03-04', 0.77), fila('2025-12-31', '2026-03-04', 0.9)] };
      const h = historiaAnual(esef, { t, c }, 'EUR');
      return { ins: !!h.per.insuficiente, act: h.per.act, n: h.per.n };
    })()"""
    r = js(expr)
    assert not r["ins"] and abs(r["act"] - 5 / 0.9) < 1e-6 and r["n"] >= 24
