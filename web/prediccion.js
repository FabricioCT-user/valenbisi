/** La red de src/red.py en JavaScript, sin dependencias. Con lo que hay ahora dice qué habrá dentro de h minutos. */
const DIA = 864e5, FIJOS = ['1-1', '1-6', '1-22', '3-19', '5-1', '6-24', '8-15', '10-9', '10-12', '11-1', '12-6', '12-8', '12-25'];

/** Domingo de Pascua, en milisegundos UTC (algoritmo gregoriano anónimo). */
export function pascua(a) {
  const f = Math.floor, g = a % 19, s = f(a / 100), h = (s - f(s / 4) - f((8 * s + 13) / 25) + 19 * g + 15) % 30;
  const i = h - f(h / 28) * (1 - f(h / 28) * f(29 / (h + 1)) * f((21 - g) / 11)), j = (a + f(a / 4) + i + 2 - s + f(s / 4)) % 7;
  const m = 3 + f((i - j + 40) / 44); return Date.UTC(a, m - 1, i - j + 28 - 31 * f(m / 4));
}

/** 0 laborable, 1 sábado, 2 domingo o festivo en València. */
export function tipoDeDia(a, m, d) {
  const hoy = Date.UTC(a, m - 1, d), sem = new Date(hoy).getUTCDay(), p = pascua(a);
  return sem === 0 || FIJOS.includes(`${m}-${d}`) || [-2, 1, 8].some((n) => p + n * DIA === hoy) ? 2 : +(sem === 6);
}

const reloj = new Intl.DateTimeFormat('en-GB', { timeZone: 'Europe/Madrid', year: 'numeric', month: 'numeric', day: 'numeric', hour: 'numeric', minute: 'numeric', hourCycle: 'h23' });
export function enValencia(ms) {
  const v = {}; for (const p of reloj.formatToParts(ms)) v[p.type] = +p.value;
  return { tipo: tipoDeDia(v.year, v.month, v.day), franja: v.hour * 2 + (v.minute >= 30), minutos: v.hour * 60 + v.minute };
}

export class Prediccion {
  constructor(m) {
    this.m = m; this.indice = new Map(m.estaciones.map((e, i) => [e, i]));
    this.capas = m.capas.map((c) => ({ w: c.w.map((f) => Float32Array.from(f)), b: c.b }));
  }
  habitual(i, t) { return this.m.habitual[i][t.tipo * 48 + t.franja] / 999; }

  /** Ocupación habitual (0 a 1) a un minuto del día, sin saltos entre medias horas. */
  normal(estacion, tipo, minuto) {
    const i = this.indice.get(estacion); if (i === undefined) return null; const f = minuto / 30, a = Math.floor(f) % 48, k = f - Math.floor(f), h = this.m.habitual[i];
    return (h[tipo * 48 + a] * (1 - k) + h[tipo * 48 + (a + 1) % 48] * k) / 999;
  }

  /** ahora: Map estación -> [bicis, huecos]. Se guarda y se calcula cuánto se aparta hoy cada una de lo habitual. */
  poner(ahora, ms) {
    const t = enValencia(ms); this.ms = ms; this.ahora = ahora; this.t = t;
    this.desvio = this.m.estaciones.map((e, i) => { const v = ahora.get(e); return v ? v[0] / Math.max(1, v[0] + v[1]) - this.habitual(i, t) : null; });
  }

  entrada(i, b, l, h) {
    const t = this.t, f = enValencia(this.ms + h * 6e4), oc = b / Math.max(1, b + l), ah = this.habitual(i, t), fu = this.habitual(i, f);
    const ve = this.m.vecinas[i].map((k) => this.desvio[k]).filter((v) => v !== null), dv = ve.length ? ve.reduce((a, c) => a + c, 0) / ve.length : 0;
    const w = 2 * Math.PI * (t.minutos + h) / 1440;
    return [b / 20, l / 20, +(b === 0), +(b === 1), +(b === 2), +(l === 0), +(l === 1), +(l === 2), oc, ah, fu, (fu - ah) * 4, oc - ah, dv,
      h / 60, Math.sin(w), Math.cos(w), Math.sin(2 * w), Math.cos(2 * w), +(f.tipo === 0), +(f.tipo === 2), ...this.m.propias[i]];
  }

  /** Probabilidad de alguna bici y de algún hueco, y bicis esperadas, dentro de h minutos (0 a 60). null si no la conoce. */
  dentroDe(estacion, h) {
    const i = this.indice.get(estacion), v = this.ahora.get(estacion); if (i === undefined || !v) return null;
    const [b, l] = v, ya = { bici: +(b > 0), hueco: +(l > 0), bicis: b }; if (h <= 0) return ya;
    if (h < 15) { const q = this.dentroDe(estacion, 15), k = h / 15; return { bici: ya.bici + (q.bici - ya.bici) * k, hueco: ya.hueco + (q.hueco - ya.hueco) * k, bicis: b + (q.bicis - b) * k }; }
    let x = this.entrada(i, b, l, Math.min(60, h));
    this.capas.forEach((c, n) => { x = c.w.map((f, j) => { let s = c.b[j]; for (let k = 0; k < f.length; k++) s += f[k] * x[k]; return n < 2 ? Math.max(0, s) : s; }); });
    const K = this.m.k; let tot = 0, bici = 0, hueco = 0, media = 0, max = -Infinity;
    x = x.map((s, j) => (j - K < -b || j - K > l ? -Infinity : s)); for (const s of x) max = Math.max(max, s);
    x.forEach((s, j) => { const p = Math.exp(s - max), c = j - K; tot += p; if (b + c >= 1) bici += p; if (l - c >= 1) hueco += p; media += p * c; });
    return { bici: bici / tot, hueco: hueco / tot, bicis: b + media / tot };
  }
}
