import { Mapa, aMetros } from './mapa.js';
import { Prediccion } from './prediccion.js';

const $ = (s) => document.querySelector(s), API = 'https://api.cyclocity.fr/contracts/valence/gbfs/v2/station_status.json';
const est = { modo: 'bici', rato: 0, aqui: aMetros(39.4697, -0.3764), donde: 'la plaza del Ayuntamiento', elegida: null };
const PASO = 78, RODEO = 1.3;                             // metros por minuto a pie, y lo que alarga ir por calles

const minutosAndando = (m) => Math.max(1, Math.round(m * RODEO / PASO));
/** Una probabilidad dicha como se diría de palabra. */
export function dicho(p, modo) {
  const que = modo === 'bici' ? 'bici' : 'hueco', d = Math.round(p * 10);
  if (p >= .96) return `Habrá ${que} casi seguro`; if (p <= .04) return `Casi seguro que no hay ${que}`;
  return d === 5 ? `A cara o cruz` : `${Math.min(9, Math.max(1, d))} de cada 10 veces hay ${que}`;
}
const cuantas = (n, uno, varios) => `${n} ${n === 1 ? uno : varios}`;

function momento(e) { return est.modo === 'bici' ? est.rato + minutosAndando(e.metros) : est.rato; }
function calcular() {
  if (est.dia) return;
  for (const e of est.estaciones) {
    e.metros = Math.hypot(e.xy[0] - est.aqui[0], e.xy[1] - est.aqui[1]); const v = est.ahora.get(e.id);
    // en el plano, todas a la misma hora: la de salir o llegar. En la lista, contando el paseo.
    const q = v && est.red.dentroDe(e.id, est.rato); e.meta = q ? q[est.modo] : -1; e.orden = 0; e.elegida = e.id === est.elegida;
    const r = v && e.metros < 1600 ? est.red.dentroDe(e.id, momento(e)) : null; e.p = r ? r[est.modo] : null; e.espera = r?.bicis;
  }
  // un paseo más largo compensa si sube bastante la probabilidad
  est.mejores = est.estaciones.filter((e) => e.p !== null).sort((a, b) => coste(a) - coste(b)).slice(0, 5); est.mejores.forEach((e, i) => { e.orden = i + 1; });
  const s = est.estaciones.find((e) => e.id === est.elegida); if (s && !est.mejores.includes(s)) { const r = est.red.dentroDe(s.id, Math.min(60, momento(s))); s.p = r ? r[est.modo] : null; est.suelta = s; } else est.suelta = null;
  est.mapa.aqui = est.aqui; est.mapa.sucio = true;
}
const coste = (e) => minutosAndando(e.metros) + (1 - e.p) * 14;

function curva(e) {
  const W = 290, H = 92, x = (h) => 30 + h / 60 * (W - 36), y = (p) => 8 + (1 - p) * (H - 30), P = []; for (let h = 0; h <= 60; h += 5) P.push([x(h), y(est.red.dentroDe(e.id, h)[est.modo])]);
  const l = P.map((q) => q.map((v) => v.toFixed(1)).join()).join('L'), h = Math.min(60, momento(e)), q = [x(h), y(est.red.dentroDe(e.id, h)[est.modo])];
  return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Probabilidad de ${est.modo} según los minutos que pasen, de ahora a una hora"><path d="M${x(0)},${y(0)}L${l}L${x(60)},${y(0)}Z" fill="#f2a71b" opacity=".35"/><path d="M${l}" fill="none" stroke="#17357f" stroke-width="2.5" stroke-linejoin="round"/><path d="M${x(0)},${y(0)}H${x(60)}" stroke="#cfd8ec"/>
  <circle cx="${q[0]}" cy="${q[1]}" r="5.5" fill="#fffdf7" stroke="#17357f" stroke-width="2.5"/><text x="${x(0) - 6}" y="${y(1) + 5}" text-anchor="end">10</text><text x="${x(0) - 6}" y="${y(0) + 4}" text-anchor="end">0</text><text x="${x(0)}" y="${H - 3}">ahora</text><text x="${x(30)}" y="${H - 3}" text-anchor="middle">30 min</text><text x="${x(60)}" y="${H - 3}" text-anchor="end">1 hora</text></svg><p>Veces de cada 10 en que hay ${est.modo}, según cuándo llegues.${momento(e) > 60 ? ' Llegarías pasada la hora, y hasta ahí llega la predicción.' : ''}</p>`;
}

function fila(e) {
  const li = document.createElement('li'), b = document.createElement('button'), v = est.ahora.get(e.id), abierta = e.id === est.elegida, sabe = e.p !== null && e.p !== undefined, mal = sabe && e.p < .5;
  const ya = !v ? '' : est.modo === 'bici' ? `Ahora hay ${cuantas(v[0], 'bici', 'bicis')}` : `Ahora hay ${cuantas(v[1], 'hueco', 'huecos')}`;
  b.innerHTML = '<span class="gota"></span><span><b></b><small class="dicho"></small><small class="datos"></small></span>'; b.setAttribute('aria-expanded', abierta); b.dataset.id = e.id;
  const g = b.querySelector('.gota'); g.textContent = e.orden || ''; g.style.setProperty('--nivel', `${Math.round((sabe ? e.p : 0) * 100)}%`); g.style.setProperty('--color', mal ? 'var(--barro)' : 'var(--ocre)');
  b.querySelector('b').textContent = e.nombre; const d = b.querySelector('.dicho'); d.textContent = sabe ? dicho(e.p, est.modo) : v ? 'Estación nueva: aún sin predicción' : 'Ahora no da datos: puede estar cerrada'; d.classList.toggle('mal', mal);
  b.querySelector('.datos').textContent = `${ya && `${ya} · `}${minutosAndando(e.metros)} min a pie`;
  b.onclick = () => { est.elegida = abierta ? null : e.id; pintar(); }; li.append(b);
  if (abierta && sabe) { const c = document.createElement('div'); c.className = 'detalle'; c.innerHTML = curva(e); li.append(c); }
  return li;
}

/** Lo que oye quien usa lector de pantalla: una frase, y solo si cambia. */
function decir(t) { if ($('#oido').textContent !== t) $('#oido').textContent = t; }

function pintar() {
  if (!est.red || !est.ahora || est.dia) return; const r = $('#respuesta'), alto = r.scrollTop, foco = r.contains(document.activeElement) && document.activeElement.dataset.id, vieja = Date.now() - est.hora;
  $('#aviso').hidden = !est.fallo && vieja < 12e5; $('#aviso').textContent = `No llegan datos nuevos desde hace ${hace(vieja)}. ${vieja > CADUCA ? 'Son demasiado viejos para predecir: se vuelve a intentar cada minuto.' : 'Puede haber cambiado.'}`;
  if (vieja > CADUCA) { est.mejores = []; est.estaciones.forEach((e) => { e.meta = -1; e.orden = 0; }); est.mapa.sucio = true; r.textContent = ''; return; }
  calcular(); r.textContent = '';
  const p = document.createElement('p'); p.className = 'nota'; p.textContent = est.mejores.length ? `Las mejores cerca de ${est.donde}` : 'Aquí no hay estaciones a menos de 20 minutos a pie. Prueba más cerca de la ciudad.'; r.append(p);
  const ul = document.createElement('ul'); ul.className = 'lista'; if (est.suelta) ul.append(fila(est.suelta)); est.mejores.forEach((e) => ul.append(fila(e))); r.append(ul); r.scrollTop = alto; if (foco) r.querySelector(`[data-id="${foco}"]`)?.focus({ preventScroll: true });
  const m = est.mejores[0]; decir(m ? `La mejor, ${m.nombre}: ${dicho(m.p, est.modo)}, a ${minutosAndando(m.metros)} minutos a pie.` : p.textContent);
}
function encuadrar(suave = true) { const v = est.mejores.map((e) => e.xy); est.mapa.encajar([est.aqui, ...v], .3, suave); }
function ir(xy, donde, elegida = null) { est.aqui = xy; est.donde = donde; est.elegida = elegida; pintar(); encuadrar(); }

const CADUCA = 36e5, hace = (ms) => { const m = Math.max(1, Math.round(ms / 6e4)); return m < 90 ? cuantas(m, 'minuto', 'minutos') : cuantas(Math.round(m / 60), 'hora', 'horas'); };
let turno = 0;
async function leer() {
  const mio = ++turno, num = (n) => Math.max(0, Number(n) || 0);
  try {
    const res = await fetch(API, { cache: 'no-store', signal: AbortSignal.timeout(2e4) }); if (!res.ok) throw new Error(res.status); const d = await res.json(); if (mio !== turno) return;   // ya hay otra lectura más nueva en marcha
    const ahora = new Map(d.data.stations.filter((s) => s.is_installed).map((s) => [+s.station_id, [s.is_renting ? num(s.num_bikes_available) : 0, s.is_returning ? num(s.num_docks_available) : 0]])); if (!ahora.size || !(d.last_updated > 0)) throw new Error('sin datos'); est.ahora = ahora;
    est.hora = d.last_updated * 1000; est.red.poner(est.ahora, est.hora); est.fallo = false;
  } catch { if (mio !== turno) return; est.fallo = true; if (!est.ahora) $('#respuesta').innerHTML = '<p>No llegan los datos de las estaciones. Se vuelve a intentar cada minuto.</p>'; }
  fecha(); pintar();
}
function fecha() {
  if (!est.hora) return; const m = Math.round((Date.now() - est.hora) / 6e4), bicis = [...est.ahora.values()].reduce((a, v) => a + v[0], 0);
  $('#fecha').textContent = `${bicis.toLocaleString('es-ES', { useGrouping: 'always' })} bicis aparcadas en la ciudad, ${m < 1 ? 'dato de ahora mismo' : `dato de hace ${hace(m * 6e4)}`}.`;
}

/** Un grupo de botones que se comporta como botones de radio: uno marcado, flechas para cambiar. */
function opciones(sel, al) {
  const v = [...document.querySelectorAll(sel)], pon = (b) => { v.forEach((x) => { x.setAttribute('aria-checked', x === b); x.tabIndex = x === b ? 0 : -1; }); al(b); };
  v.forEach((b, i) => { b.onclick = () => pon(b); b.onkeydown = (e) => { const s = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key]; if (s) { e.preventDefault(); const n = v[(i + s + v.length) % v.length]; pon(n); n.focus(); } }; });
}

/** Un día normal de la ciudad: las mismas estaciones, llenas según lo que suele haber a cada hora. */
function unDia() {
  const d = { min: 360, tipo: 0, corre: false }, hora = $('#hora'); let antes = 0, ultima = -1;
  const poner = () => {
    const m = Math.floor(d.min / 5) * 5, t = `${String(Math.floor(m / 60)).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`; $('#reloj').textContent = t; hora.value = m; hora.setAttribute('aria-valuetext', t);
    for (const e of est.estaciones) e.meta = est.red.normal(e.id, d.tipo, d.min) ?? -1; est.mapa.pedir();
    const q = Math.floor(d.min / 30) + d.tipo * 48; if (q === ultima) return; ultima = q;   // la lista cambia cada media hora, para que dé tiempo a leerla
    const v = est.estaciones.filter((e) => e.meta >= 0).map((e) => [e.nombre, est.red.normal(e.id, d.tipo, (d.min + 60) % 1440) - e.meta]).sort((a, b) => b[1] - a[1]), li = (x) => { const l = document.createElement('li'); l.textContent = x[0]; return l; };
    $('#movimiento').innerHTML = '<h2>Se están llenando</h2><ul></ul><h2>Se están vaciando</h2><ul></ul>'; const u = document.querySelectorAll('#movimiento ul'), nada = ['Casi ninguna'];
    const sube = v.filter((x) => x[1] > .03).slice(0, 3), baja = v.filter((x) => x[1] < -.03).slice(-3).reverse(); u[0].append(...(sube.length ? sube : [nada]).map(li)); u[1].append(...(baja.length ? baja : [nada]).map(li));
  };
  const marcha = (si) => { d.corre = si; antes = performance.now(); $('#marcha').textContent = si ? 'Pausa' : 'Seguir'; if (si) requestAnimationFrame(anda); };
  const anda = (t) => { if (!d.corre || !est.dia) return; d.min = (d.min + Math.min(100, t - antes) * .036) % 1440; antes = t; poner(); requestAnimationFrame(anda); };   // un día en 40 segundos
  const abrir = (si) => {
    est.dia = si; est.mapa.neutro = si; est.mapa.sucio = true; for (const s of ['#pedir', '#respuesta', 'footer']) $(s).hidden = si; $('#dia').hidden = !si;
    if (!si) { d.corre = false; pintar(); encuadrar(); $('#verdia').focus(); return; }
    for (const e of est.estaciones) { e.orden = 0; e.elegida = false; } ultima = -1; poner(); margenes(); est.mapa.encajar(est.estaciones.filter((e) => e.metros < 9000).map((e) => e.xy)); marcha(!matchMedia('(prefers-reduced-motion: reduce)').matches); $('#marcha').focus();
  };
  opciones('[data-tipo]', (b) => { d.tipo = +b.dataset.tipo; poner(); }); hora.oninput = () => { marcha(false); d.min = +hora.value; poner(); };
  $('#marcha').onclick = () => marcha(!d.corre); $('#verdia').onclick = () => abrir(true); $('#volver').onclick = () => abrir(false);
}

function mandos() {
  opciones('[data-modo]', (b) => { est.modo = b.dataset.modo; rato(); pintar(); });
  const rato = () => { const n = est.rato = +$('#rato').value, v = est.modo === 'bici' ? 'Salgo' : 'Llego'; $('#ratotexto').textContent = n ? `${v} dentro de ${n} min` : `${v} ahora`; $('#rato').setAttribute('aria-valuetext', $('#ratotexto').textContent); };
  $('#rato').oninput = () => { rato(); pintar(); }; rato();
  $('#nombres').append(...est.estaciones.map((e) => new Option(e.nombre)));
  const llano = (s) => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  $('#buscar').onchange = (ev) => { const q = llano(ev.target.value.trim()); if (!q) return; const v = est.estaciones.filter((x) => llano(x.nombre).includes(q)), e = v.find((x) => llano(x.nombre) === q) ?? (v.length === 1 ? v[0] : null);
    if (e) { ev.target.setCustomValidity(''); return ir(e.xy, e.nombre, est.ahora?.has(e.id) ? null : e.id); }
    ev.target.setCustomValidity(v.length ? `Hay ${v.length} estaciones con «${ev.target.value.trim()}». Escribe algo más o elige una de la lista.` : 'No hay ninguna estación con ese nombre. También puedes tocar el plano.'); ev.target.reportValidity(); };
  $('#buscar').oninput = (ev) => ev.target.setCustomValidity('');
  $('#cerca').onclick = (ev) => {
    const b = ev.currentTarget; if (b.ariaBusy === 'true') return; clearTimeout(est.reloj); const vuelve = (t) => { b.textContent = t; decir(t); b.ariaBusy = 'false'; est.reloj = setTimeout(() => { b.textContent = 'Cerca de mí'; }, 3500); }; if (!navigator.geolocation) return vuelve('Sin ubicación'); b.ariaBusy = 'true'; b.textContent = 'Buscando…';
    navigator.geolocation.getCurrentPosition((p) => { const xy = aMetros(p.coords.latitude, p.coords.longitude); if (Math.hypot(...xy) > 9000) return vuelve('Estás lejos'); b.ariaBusy = 'false'; b.textContent = 'Cerca de mí'; ir(xy, 'ti'); }, (err) => vuelve(err.code === 1 ? 'Sin permiso' : 'Sin ubicación'), { timeout: 9000, maximumAge: 6e4 });
  };
  document.querySelectorAll('#lupa button').forEach((b) => { b.onclick = () => est.mapa.zoom(+b.dataset.k); });
}
function margenes() { const p = $('#panel').getBoundingClientRect(); est.mapa.margen = matchMedia('(max-width: 47.5em)').matches ? [0, 0, p.height, 0] : [0, 0, 0, p.right]; }

async function empezar() {
  const [plano, lista, modelo] = await Promise.all(['plano.json', 'estaciones.json', 'modelo.json'].map(async (f) => (await fetch(f)).json()));
  est.estaciones = lista.map(([id, nombre, lat, lon]) => ({ id, nombre, xy: aMetros(lat, lon), nivel: 0, meta: -1, metros: 0, p: null, orden: 0, elegida: false }));
  est.red = new Prediccion(modelo);
  est.mapa = new Mapa($('#plano'), plano, (s, xy) => { if (est.dia) return; if (s) { est.elegida = est.elegida === s.id ? null : s.id; pintar(); $('#respuesta [aria-expanded=true]')?.scrollIntoView({ block: 'nearest' }); } else ir(xy, 'el punto marcado'); });
  est.mapa.puntos = est.estaciones; mandos(); unDia(); await leer(); margenes(); if (est.mejores) encuadrar(false); addEventListener('resize', () => { margenes(); if (est.dia) est.mapa.encajar(est.estaciones.map((e) => e.xy), .2, false); });
  setInterval(() => { if (!document.hidden) leer(); }, 6e4); document.addEventListener('visibilitychange', () => { if (!document.hidden && !(Date.now() - est.hora < 9e4)) leer(); });
  window.bici = est; document.documentElement.dataset.listo = '1';
}
empezar().catch((e) => { console.error(e); $('#respuesta').innerHTML = '<p>La página no ha podido cargar el plano o el modelo. Recárgala para volver a intentarlo.</p>'; });
