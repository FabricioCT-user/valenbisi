try {
const m = (await (await fetch('modelo.json')).json()).medidas, n = (v) => v.toFixed(3).replace('.', ',');
for (const [id, k] of [['aciertos', 'brier_bici'], ['huecos', 'brier_hueco']]) for (const h of Object.keys(m)) {
  const f = document.querySelector(`#${id} tbody`).insertRow(); for (const t of [`${h} min`, ...m[h][k].map(n)]) f.insertCell().textContent = t;
}
const L = 300, x = (v) => 40 + v * L, y = (v) => 10 + (1 - v) * L, c = m[30].calibracion_bici, tot = c.reduce((a, q) => a + q[2], 0); let s = '';
for (const v of [0, .5, 1]) s += `<path d="M${x(v)},${y(0)}V${y(1)}M${x(0)},${y(v)}H${x(1)}" stroke="#cfd8ec"/><text x="${x(v)}" y="${y(0) + 18}" text-anchor="middle">${v * 10}</text><text x="${x(0) - 8}" y="${y(v) + 4}" text-anchor="end">${v * 10}</text>`;
s += `<path d="M${x(0)},${y(0)}L${x(1)},${y(1)}" stroke="#55618a" stroke-dasharray="4 5"/>` + c.map((q) => `<circle cx="${x(q[0])}" cy="${y(q[1])}" r="${(4 + 9 * Math.sqrt(q[2] / tot)).toFixed(1)}" fill="#f2a71b" stroke="#17357f" stroke-width="2"/>`).join('');
s += `<text x="${x(.5)}" y="${y(0) + 38}" text-anchor="middle">veces de cada 10 que dice</text><text transform="translate(12 ${y(.5)}) rotate(-90)" text-anchor="middle">veces de cada 10 que ocurre</text>`;
document.querySelector('#calibracion').insertAdjacentHTML('afterbegin', `<svg viewBox="0 0 350 352" role="img" aria-label="Lo que dice el modelo frente a lo que ocurre, a 30 minutos">${s}</svg>`);
} catch (e) { console.error(e); document.querySelector('#calibracion').insertAdjacentHTML('afterbegin', '<p>Las cifras no se han podido cargar. Recarga la página para volver a intentarlo.</p>'); }
