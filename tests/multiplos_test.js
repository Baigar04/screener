/* Pruebas de cálculo de la fase 9 (las lanza tests/test_multiplos.py con node). */
const M = require("../assets/multiplos.js");
const assert = require("assert");
// trimestres: [fin, pres, ventas, bn, ebit, _, act, pat, bpa, _, _, _, caja, deuda, acc]
const tri = (fin, pres, v, ebit, pat, bpa, caja = 0, deuda = 0, acc = 100) => [fin, pres, v, null, ebit, null, null, pat, bpa, null, null, null, caja, deuda, acc];
const q = [];
for (let y = 2019; y <= 2026; y++) for (const [m, d] of [["03", "31"], ["06", "30"], ["09", "30"], ["12", "31"]]) {
  const fin = `${y}-${m}-${d}`, pres = new Date(new Date(fin).getTime() + 40 * 864e5).toISOString().slice(0, 10);
  q.push(tri(fin, pres, 250, 50, 1000, 1));
}
// 1) TTM y sin mirar al futuro: a 2024-01-15 el T4 2023 aún no está presentado → últimos 4 = T4 2022..T3 2023
const f = M.conocidos(q, "2024-01-15");
assert.strictEqual(f.bpa, 4); assert.strictEqual(f.v, 1000);
assert.ok(M.conocidos(q, "2019-08-01") === null, "con menos de 4 trimestres no hay dato");
// 2) múltiplos: precio 40 → PER 10; cap 4000 → P/V 4, P/VC 4; EV/EBIT 4000/200 = 20
const m = M.multiplos(f, 40);
assert.strictEqual(m.per, 10); assert.strictEqual(m.ps, 4); assert.strictEqual(m.pb, 4); assert.strictEqual(m.ev_ebit, 20);
// 3) denominador negativo → sin múltiplo
const neg = M.multiplos({ bpa: -1, v: 1000, ebit: -5, pat: -10, acc: 100, deuda: 0, caja: 0 }, 40);
assert.strictEqual(neg.per, null); assert.strictEqual(neg.pb, null); assert.strictEqual(neg.ev_ebit, null); assert.strictEqual(neg.ps, 4);
// 4) split sin ajustar: el salto 1:4 desaparece
const aj = M.ajustar([100, 101, 25.4, 25.5]);
assert.ok(Math.abs(aj[0] - 25) < 1e-9 && Math.abs(aj[3] - 25.5) < 1e-9);
// 5) historia: precio subiendo de 20 a 60 en 5 años → PER actual en el máximo, percentil alto, «caro»
const t = [], c = [];
for (let d = new Date("2021-12-01"); d <= new Date("2026-12-04"); d = new Date(d.getTime() + 864e5)) {
  if ([0, 6].includes(d.getUTCDay())) continue;
  t.push(d.toISOString().slice(0, 10)); c.push(20 + (40 * t.length) / 1260);
}
const h = M.historia(q, { t, c });
assert.ok(h.per.n >= 24, "al menos 24 meses");
assert.ok(h.per.pct >= 95 && h.per.lectura === "caro frente a su historia", JSON.stringify(h.per));
assert.ok(Math.abs(h.per.act - c[c.length - 1] / 4) < 1e-9);
// 6) sector: percentil y mínimo de valores
const uni = Array.from({ length: 20 }, (_, i) => ({ sector: "Tech", per: i + 1 }));
const s = M.sector({ sector: "Tech", per: 3 }, uni);
assert.ok(s.per.pct <= 20 && s.per.lectura === "barato frente a su sector");
assert.ok(M.sector({ sector: "Raro", per: 3 }, [{ sector: "Raro", per: 2 }]).per.pocos);
console.log("OK multiplos");
