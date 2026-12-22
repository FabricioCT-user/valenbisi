/** El plano: calles de OpenStreetMap dibujadas en azul cobalto sobre blanco de cerámica, y las estaciones encima. Todo en metros. */
export const CENTRO = [39.47, -0.37], KX = 111320 * Math.cos(CENTRO[0] * Math.PI / 180), KY = 110574;
export const aMetros = (lat, lon) => [(lon - CENTRO[1]) * KX, (CENTRO[0] - lat) * KY];
const C = { fondo: '#f7f2e6', parque: '#d3e0c3', mar: '#bfd4ea', agua: '#a9c6e4', calle: '#a9bade', media: '#6d8bc8', grande: '#33559f' };
const TINTA = '#17357f', OCRE = '#f2a71b', BARRO = '#b63a23', VIDRIO = '#fffdf7', LIMITE = [-6500, -5600, 6600, 5600];

function camino(lineas, cerrar) {
  const p = new Path2D();
  for (const v of lineas) { let x = v[0], y = v[1]; p.moveTo(x, y); for (let i = 2; i < v.length; i += 2) p.lineTo(x += v[i], y += v[i + 1]); if (cerrar) p.closePath(); }
  return p;
}

const QUIETO = matchMedia('(prefers-reduced-motion: reduce)');

export class Mapa {
  constructor(lienzo, plano, alTocar) {
    this.l = lienzo; this.c = lienzo.getContext('2d'); this.fondo = document.createElement('canvas'); this.alTocar = alTocar;
    this.p = Object.fromEntries(Object.entries(plano).map(([k, v]) => [k, camino(v, ['parque', 'agua', 'mar', 'tierra'].includes(k))]));
    this.v = { x: 0, y: 0, z: .1 }; this.puntos = []; this.margen = [0, 0, 0, 0]; this.sucio = true; this.manos();
    new ResizeObserver(() => this.medir()).observe(lienzo); this.medir();
  }
  /** Solo se dibuja cuando algo cambia: en reposo no gasta. */
  pedir() { if (!this.cola) this.cola = requestAnimationFrame(() => { this.cola = 0; this.cuadro(); }); }
  get sucio() { return this.manchado; }
  set sucio(v) { this.manchado = v; if (v) this.pedir(); }
  medir() {
    const d = Math.min(2, devicePixelRatio || 1), w = this.l.clientWidth, h = this.l.clientHeight; if (!w || !h) return;
    this.d = d; this.w = w; this.h = h; for (const k of [this.l, this.fondo]) { k.width = w * d; k.height = h * d; } this.sucio = true;
  }
  /** Encaja unos puntos en la parte del lienzo que no tapa el panel. */
  encajar(puntos, zmax = .2, suave = true) {
    const [a, r, b, i] = this.margen, xs = puntos.map((p) => p[0]), ys = puntos.map((p) => p[1]), x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys), y1 = Math.max(...ys);
    const w = Math.max(80, this.w - i - r - 70), h = Math.max(80, this.h - a - b - 70), z = Math.min(zmax, w / Math.max(1, x1 - x0), h / Math.max(1, y1 - y0));
    this.volar({ x: (x0 + x1) / 2 + (r - i) / 2 / z, y: (y0 + y1) / 2 + (b - a) / 2 / z, z }, suave);
  }
  volar(a, suave = true) {
    if (!suave || QUIETO.matches) { this.v = this.freno(a); this.vuelo = null; this.sucio = true; return; }
    this.vuelo = { de: { ...this.v }, a: this.freno(a), t: performance.now() }; this.pedir();
  }
  freno(v) { const z = Math.min(.9, Math.max(.03, v.z)); return { z, x: Math.min(LIMITE[2], Math.max(LIMITE[0], v.x)), y: Math.min(LIMITE[3], Math.max(LIMITE[1], v.y)) }; }
  aPantalla([x, y]) { return [(x - this.v.x) * this.v.z + this.w / 2, (y - this.v.y) * this.v.z + this.h / 2]; }
  aPlano(px, py) { return [(px - this.w / 2) / this.v.z + this.v.x, (py - this.h / 2) / this.v.z + this.v.y]; }
  radio() { return Math.min(17, Math.max(5, 3.4 + this.v.z * 62)); }

  pintarFondo() {
    const c = this.fondo.getContext('2d'), { x, y, z } = this.v, d = this.d, p = this.p;
    c.setTransform(1, 0, 0, 1, 0, 0); c.fillStyle = C.fondo; c.fillRect(0, 0, this.fondo.width, this.fondo.height);
    c.setTransform(z * d, 0, 0, z * d, (this.w / 2 - x * z) * d, (this.h / 2 - y * z) * d);
    c.fillStyle = C.parque; c.fill(p.parque); c.fillStyle = C.mar; c.fill(p.mar); c.fillStyle = C.agua; c.fill(p.agua);
    c.lineCap = c.lineJoin = 'round'; const linea = (k, m, min) => { c.strokeStyle = C[k]; c.lineWidth = Math.max(m, min / z); c.stroke(p[k]); };
    if (z > .05) linea('calle', 7, .5); linea('media', 12, .9); linea('grande', 19, 1.5);
  }
  cuadro() {
    if (!this.w) return; const ahora = performance.now();
    if (this.vuelo) { const { de, a, t } = this.vuelo, k = Math.min(1, (ahora - t) / 550), s = 1 - (1 - k) ** 3; this.v = { x: de.x + (a.x - de.x) * s, y: de.y + (a.y - de.y) * s, z: de.z * (a.z / de.z) ** s }; this.sucio = true; if (k === 1) this.vuelo = null; }
    let mueve = false; for (const p of this.puntos) { const n = Math.max(0, p.meta), f = n - p.nivel; if (Math.abs(f) > .004 && !QUIETO.matches) { p.nivel += f * .18; mueve = true; } else if (f) { p.nivel = n; mueve = true; } }
    if (this.vuelo || mueve) this.pedir(); if (!this.sucio && !mueve) return; if (this.sucio) this.pintarFondo(); this.sucio = false;
    const c = this.c, r = this.radio(); c.setTransform(1, 0, 0, 1, 0, 0); c.drawImage(this.fondo, 0, 0); c.setTransform(this.d, 0, 0, this.d, 0, 0);
    const orden = [...this.puntos].sort((a, b) => a.elegida - b.elegida || (b.orden || 99) - (a.orden || 99));
    for (const p of orden) this.estacion(p, r);
    if (this.aqui && !this.neutro) this.chincheta(this.aqui);
  }
  estacion(p, base) {
    const [x, y] = this.aPantalla(p.xy), destaca = p.orden || p.elegida, r = destaca ? Math.max(13, base * 1.25) : base; if (x < -40 || y < -40 || x > this.w + 40 || y > this.h + 40) return;
    const c = this.c, mal = !this.neutro && p.meta >= 0 && p.meta < .5; c.beginPath(); c.arc(x, y, r, 0, 7); c.fillStyle = VIDRIO; c.fill();
    if (p.meta >= 0) { c.save(); c.clip(); c.fillStyle = mal ? BARRO : OCRE; c.fillRect(x - r, y + r - 2 * r * p.nivel, 2 * r, 2 * r); c.restore(); }
    c.beginPath(); c.arc(x, y, r, 0, 7); c.lineWidth = p.elegida ? 3.5 : destaca ? 2.5 : 1.4; c.strokeStyle = mal && !destaca ? BARRO : TINTA; c.stroke();
    if (p.orden) { c.font = `${Math.round(r * 1.25)}px Vidaloka, serif`; c.textAlign = 'center'; c.textBaseline = 'middle'; c.lineWidth = 3.5; c.strokeStyle = VIDRIO; c.strokeText(p.orden, x, y + 1); c.fillStyle = TINTA; c.fillText(p.orden, x, y + 1); }
  }
  chincheta(q) {
    const [x, y] = this.aPantalla(q), c = this.c; c.beginPath(); c.moveTo(x, y); c.bezierCurveTo(x - 5, y - 12, x - 13, y - 16, x - 13, y - 26); c.arc(x, y - 26, 13, Math.PI, 0); c.bezierCurveTo(x + 13, y - 16, x + 5, y - 12, x, y); c.closePath();
    c.fillStyle = TINTA; c.fill(); c.lineWidth = 2; c.strokeStyle = VIDRIO; c.stroke(); c.beginPath(); c.arc(x, y - 26, 4.5, 0, 7); c.fillStyle = VIDRIO; c.fill();
  }

  manos() {
    const l = this.l, dedos = new Map(); let movido = 0, antes = null; const pos = (e) => { const r = l.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
    const zoom = (px, py, k) => { const q = this.aPlano(px, py), z = this.freno({ ...this.v, z: this.v.z * k }).z; this.vuelo = null; this.v = this.freno({ z, x: q[0] - (px - this.w / 2) / z, y: q[1] - (py - this.h / 2) / z }); this.sucio = true; };
    l.addEventListener('pointerdown', (e) => { if (e.button) return; l.setPointerCapture(e.pointerId); dedos.set(e.pointerId, pos(e)); if (dedos.size === 1) movido = 0; antes = null; this.vuelo = null; });
    l.addEventListener('pointermove', (e) => {
      if (!dedos.has(e.pointerId)) return; const a = dedos.get(e.pointerId), b = pos(e); dedos.set(e.pointerId, b);
      if (dedos.size === 1) { movido += Math.hypot(b[0] - a[0], b[1] - a[1]); if (movido > 5) { this.v = this.freno({ ...this.v, x: this.v.x - (b[0] - a[0]) / this.v.z, y: this.v.y - (b[1] - a[1]) / this.v.z }); this.sucio = true; } return; }
      const [p, q] = [...dedos.values()], n = { d: Math.hypot(p[0] - q[0], p[1] - q[1]), x: (p[0] + q[0]) / 2, y: (p[1] + q[1]) / 2 }; movido = 99;
      if (antes) { this.v.x -= (n.x - antes.x) / this.v.z; this.v.y -= (n.y - antes.y) / this.v.z; zoom(n.x, n.y, antes.d > 1 && n.d > 1 ? n.d / antes.d : 1); } antes = n;
    });
    const fin = (e) => {
      if (!dedos.delete(e.pointerId)) return; antes = null; if (e.type === 'pointercancel' || movido > 5 || dedos.size) return; const p = pos(e); let mejor = null, m = Math.max(20, this.radio() + 6);
      for (const s of this.puntos) { const q = this.aPantalla(s.xy), h = Math.hypot(q[0] - p[0], q[1] - p[1]); if (h < m) { m = h; mejor = s; } } this.alTocar(mejor, this.aPlano(...p));
    };
    l.addEventListener('pointerup', fin); l.addEventListener('pointercancel', fin);
    l.addEventListener('wheel', (e) => { e.preventDefault(); zoom(...pos(e), Math.exp(-e.deltaY * (e.deltaMode ? .05 : .0016))); }, { passive: false });
    l.addEventListener('keydown', (e) => { const n = { ArrowLeft: [-80, 0], ArrowRight: [80, 0], ArrowUp: [0, -80], ArrowDown: [0, 80] }[e.key]; if (n) { e.preventDefault(); this.v = this.freno({ ...this.v, x: this.v.x + n[0] / this.v.z, y: this.v.y + n[1] / this.v.z }); this.sucio = true; } else if (e.key === '+' || e.key === '-') zoom(this.w / 2, this.h / 2, e.key === '+' ? 1.3 : 1 / 1.3); });
    this.zoom = (k) => this.volar({ ...this.v, z: this.v.z * k });
  }
}
