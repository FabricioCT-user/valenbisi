// node --test tests/web.test.mjs — la web calcula lo mismo que Python, y los festivos salen bien
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { Prediccion, enValencia, pascua, tipoDeDia } from '../web/prediccion.js';

const leer = (f) => JSON.parse(readFileSync(new URL(f, import.meta.url)));

test('misma predicción que en Python', () => {
  const red = new Prediccion(leer('../web/modelo.json')); let ahora, peor = 0, n = 0;
  for (const c of leer('casos_web.json')) {
    if (c.ahora) ahora = new Map(c.ahora.map(([e, b, l]) => [e, [b, l]])); red.poner(ahora, c.ms);
    for (const [e, bici, hueco, bicis] of c.esperado) { const r = red.dentroDe(e, c.h); n++; peor = Math.max(peor, Math.abs(r.bici - bici), Math.abs(r.hueco - hueco), Math.abs(r.bicis - bicis) / 10); }
  }
  assert.ok(n > 100); assert.ok(peor < .004, `diferencia de ${peor}`);
});

test('probabilidades coherentes a cualquier minuto', () => {
  const m = leer('../web/modelo.json'), red = new Prediccion(m), ahora = new Map(m.estaciones.map((e, i) => [e, [i % 7, (i * 3) % 11]])); red.poner(ahora, Date.UTC(2026, 11, 22, 7));
  for (const e of m.estaciones) for (let h = 0; h <= 60; h += 5) { const r = red.dentroDe(e, h); for (const p of [r.bici, r.hueco]) assert.ok(p >= 0 && p <= 1.000001); assert.ok(r.bicis >= 0); }
  assert.equal(red.dentroDe(99999, 30), null);
});

test('festivos y hora de València', () => {
  assert.equal(new Date(pascua(2027)).toISOString().slice(0, 10), '2027-03-28');
  assert.deepEqual([[2026, 4, 13], [2026, 12, 22], [2026, 12, 26], [2027, 1, 22], [2026, 12, 27]].map((d) => tipoDeDia(...d)), [2, 0, 1, 2, 2]);
  assert.deepEqual(enValencia(Date.UTC(2026, 6, 1, 22, 40)), { tipo: 0, franja: 1, minutos: 40 });
});
