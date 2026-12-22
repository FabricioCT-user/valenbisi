// Mide la predicción de la web con fotos que no ha visto nunca: las que recoge este proyecto.
// node src/comprobar.mjs carpeta_de_datos [web/modelo.json]
import { readFileSync, readdirSync } from 'node:fs';
import { Prediccion } from '../web/prediccion.js';

const [carpeta, modelo = new URL('../web/modelo.json', import.meta.url)] = process.argv.slice(2), red = new Prediccion(JSON.parse(readFileSync(modelo))), fotos = new Map();
for (const f of readdirSync(carpeta).filter((x) => /^\d{4}-\d\d-\d\d\.csv$/.test(x)).sort()) for (const l of readFileSync(`${carpeta}/${f}`, 'utf8').trim().split('\n').slice(1)) {
  const [m, e, b, h, a] = l.split(','); if (a !== '1') continue; const t = Date.parse(m); if (!fotos.has(t)) fotos.set(t, new Map()); fotos.get(t).set(+e, [+b, +h]);
}
const tiempos = [...fotos.keys()].sort((a, b) => a - b), n3 = (v) => v.toFixed(3).replace('.', ',');
console.log(`${tiempos.length} fotos, de ${new Date(tiempos[0]).toISOString().slice(0, 16)} a ${new Date(tiempos.at(-1)).toISOString().slice(0, 16)}\n`);
console.log('| Dentro de | Casos | Sin bici | Brier bici: nada cambia | red | Brier hueco: nada cambia | red | Error en bicis: nada cambia | red |\n|---|---|---|---|---|---|---|---|---|');
const cal = Array.from({ length: 10 }, () => [0, 0, 0]);
for (const h of [15, 30, 45, 60]) {
  const s = new Float64Array(8);
  for (const t of tiempos) {
    // la foto más cercana a dentro de h minutos, con 4 de margen; se predice para su hora exacta
    const u = tiempos.filter((x) => Math.abs(x - t - h * 6e4) <= 24e4).sort((a, b) => Math.abs(a - t - h * 6e4) - Math.abs(b - t - h * 6e4))[0]; if (!u) continue;
    red.poner(fotos.get(t), t);
    for (const [e, [b, l]] of fotos.get(t)) {
      const f = fotos.get(u).get(e), p = f && red.dentroDe(e, Math.min(60, (u - t) / 6e4)); if (!p) continue; const yb = +(f[0] >= 1), yl = +(f[1] >= 1);
      s[0]++; s[1] += 1 - yb; s[2] += (+(b >= 1) - yb) ** 2; s[3] += (p.bici - yb) ** 2; s[4] += (+(l >= 1) - yl) ** 2; s[5] += (p.hueco - yl) ** 2; s[6] += Math.abs(b - f[0]); s[7] += Math.abs(p.bicis - f[0]);
      if (h === 30) { const c = cal[Math.min(9, Math.floor(p.bici * 10))]; c[0]++; c[1] += p.bici; c[2] += yb; }
    }
  }
  if (s[0]) console.log(`| ${h} min | ${s[0].toLocaleString('es-ES')} | ${Math.round(100 * s[1] / s[0])} % | ${[2, 3, 4, 5, 6, 7].map((i) => n3(s[i] / s[0])).join(' | ')} |`);
}
console.log('\nA 30 min, cuando dice → ocurre: ' + cal.filter((c) => c[0] > 30).map((c) => `${n3(c[1] / c[0])} → ${n3(c[2] / c[0])} (${c[0]})`).join(' · '));
