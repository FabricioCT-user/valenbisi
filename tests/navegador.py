"""Prueba la web en Firefox con el API simulado. Uso: uv run --no-project --with selenium python tests/navegador.py [carpeta de capturas]"""
import functools, http.server, sys, threading, time
from pathlib import Path
from selenium import webdriver
from selenium.webdriver.common.keys import Keys
WEB = Path(__file__).resolve().parent.parent / 'web'; FOTOS = Path(sys.argv[1]) if len(sys.argv) > 1 else None
FALSO = """<script>
const real = fetch; window.api = { edad: 30, estado: 200, espera: 0, bicis: 8, quita: [], vacia: new URLSearchParams(location.search).has('vacia'), n: 0 }; window.errores = []; addEventListener('error', (e) => errores.push(e.message)); addEventListener('unhandledrejection', (e) => errores.push(String(e.reason)));
let cuadros = 0; const raf = requestAnimationFrame; window.requestAnimationFrame = (f) => { cuadros++; return raf(f); }; window.cuadros = () => cuadros;
window.fetch = async (u, o) => { if (!String(u).includes('cyclocity')) return real(u, o); const a = { ...api }; api.n++; const ids = (await (await real('estaciones.json')).json()).map((e) => e[0]).filter((i) => !a.quita.includes(i));
  if (a.espera) await new Promise((r) => setTimeout(r, a.espera)); if (a.estado !== 200) return new Response('', { status: a.estado });
  return Response.json({ last_updated: Math.floor(Date.now() / 1000) - a.edad, data: { stations: a.vacia ? [] : ids.map((i) => ({ station_id: String(i), num_bikes_available: a.bicis, num_docks_available: 9, is_installed: true, is_renting: true, is_returning: true })) } }); };
</script>"""


class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_): pass
    def do_GET(self):
        if self.path.split('?')[0] not in ('/', '/index.html'): return super().do_GET()
        d = (WEB / 'index.html').read_text().replace('<head>', '<head>' + FALSO, 1).encode()
        self.send_response(200); self.send_header('Content-Type', 'text/html; charset=utf-8'); self.send_header('Content-Length', str(len(d))); self.end_headers(); self.wfile.write(d)


srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(H, directory=WEB)); threading.Thread(target=srv.serve_forever, daemon=True).start()
U = f'http://127.0.0.1:{srv.server_address[1]}/'; o = webdriver.FirefoxOptions(); o.add_argument('-headless'); f = webdriver.Firefox(options=o); mal = []
js = f.execute_script
def espera(c, s=5):
    t = time.time()
    while time.time() - t < s:
        if js('return ' + c): return True
        time.sleep(.05)
    return False
def bien(que, c, s=3):
    ok = espera(c, s); print('  bien ' if ok else '  MAL  ', que, flush=True); ok or mal.append(que)
def foto(n): FOTOS and f.save_screenshot(str(FOTOS / f'{n}.png'))
def abrir(q=''): f.get(U + q); espera("document.documentElement.dataset.listo === '1'")
def lee(): js("Object.defineProperty(document, 'hidden', { value: false, configurable: true }); bici.hora = 0; document.dispatchEvent(new Event('visibilitychange'))")
TXT = "document.querySelector('#respuesta').innerText"; AVISO = "document.querySelector('#aviso')"
try:
    f.set_window_size(1440, 985); abrir()
    bien('lista con cinco estaciones', "document.querySelectorAll('.lista li').length === 5"); foto('1-escritorio')
    time.sleep(1.2); js('window.c0 = cuadros()'); time.sleep(1); bien('en reposo no dibuja', 'cuadros() - c0 < 3', .1)
    b = f.find_element('css selector', '.lista button'); b.send_keys(Keys.ENTER); bien('Enter abre la fila', "document.activeElement.getAttribute('aria-expanded') === 'true'")
    f.switch_to.active_element.send_keys(Keys.ENTER); bien('Enter la cierra sin perder el foco', "document.activeElement.getAttribute('aria-expanded') === 'false'")
    js('api.bicis = 3'); lee(); bien('al refrescar se conserva el foco', f"{TXT}.includes('Ahora hay 3 bicis') && document.activeElement.dataset.id")
    js('api.bicis = 2; api.espera = 700'); lee(); time.sleep(.15); js('api.bicis = 11; api.espera = 0'); lee(); time.sleep(1); bien('una respuesta lenta no pisa a la nueva', f"{TXT}.includes('Ahora hay 11 bicis')", .1)
    js('const m = bici.mejores[0]; window.id0 = m.id; window.nom0 = m.nombre; api.quita = [m.id]'); lee(); time.sleep(.3); js("const b = document.querySelector('#buscar'); b.value = nom0; b.dispatchEvent(new Event('change'))")
    bien('estación desaparecida: lo dice', f"{TXT}.includes('no da datos')"); js('api.quita = []')
    js("const b = document.querySelector('#buscar'); b.value = 'plaza'; b.dispatchEvent(new Event('change'))"); bien('búsqueda ambigua: avisa', "document.querySelector('#buscar').validationMessage.startsWith('Hay ')")
    js('bici.fallo = false; api.estado = 503'); lee(); time.sleep(.3); js('bici.hora = Date.now() - 6e4'); lee(); js('0'); bien('fallo a mitad: aviso visible', f"!{AVISO}.hidden")
    js('api.estado = 200; api.edad = 1800'); lee(); bien('dato de hace 30 min: avisa y sigue', f"{AVISO}.innerText.includes('30 minutos') && document.querySelectorAll('.lista li').length >= 5"); bien('y el plano se vuelve a llenar', "bici.estaciones.every((e) => e.nivel === e.meta && e.nivel > .5)"); foto('2-aviso')
    js('api.edad = 18000'); lee(); bien('dato de hace 5 horas: no predice', f"{AVISO}.innerText.includes('5 horas') && !document.querySelector('.lista li')"); js('api.edad = 30'); lee(); bien('se recupera', f"{AVISO}.hidden && document.querySelectorAll('.lista li').length === 5")
    js("document.querySelector('#verdia').click()"); bien('el día corre', "document.querySelector('#reloj').innerText > '06:20'"); js("document.querySelector('#marcha').click(); document.querySelector('#volver').click()"); bien('y se vuelve', "document.querySelectorAll('.lista li').length === 5")
    bien('sin errores de consola', 'errores.length === 0', .1)
    abrir('?vacia'); bien('API vacío al abrir: lo explica', f"{TXT}.includes('No llegan')"); js('api.vacia = false; Object.defineProperty(document, "hidden", { value: false, configurable: true }); document.dispatchEvent(new Event("visibilitychange"))'); bien('y al volver a la pestaña lo reintenta', "document.querySelectorAll('.lista li').length === 5")
    # Firefox no baja de 450 px de ancho: los tamaños pequeños se prueban dentro de un marco
    for ancho, alto, letra in ((320, 640, 100), (390, 844, 100), (390, 844, 200), (768, 1000, 100), (1300, 900, 200)):
        f.get(U + 'como.html'); js("document.documentElement.innerHTML = '<body style=\"margin:0\"></body>'; const m = document.createElement('iframe'); m.style.cssText = `border:0;width:${arguments[0]}px;height:${arguments[1]}px`; m.src = '/'; document.body.append(m); window.m = m", ancho, alto)
        espera("m.contentDocument?.documentElement?.dataset.listo === '1'"); js("m.contentDocument.documentElement.style.fontSize = arguments[0] + '%'", letra); time.sleep(.3)
        bien(f'{ancho}×{alto} al {letra} %: nada cortado', "(() => { const d = m.contentDocument, p = d.querySelector('#panel'), a = p.getBoundingClientRect(); return p.scrollWidth <= p.clientWidth && d.querySelector('#respuesta').clientHeight > 130 && [...d.querySelectorAll('#pedir button, #pedir input')].every((e) => { const r = e.getBoundingClientRect(); return r.right <= a.right && r.left >= a.left; }); })()", 1); foto(f'm-{ancho}-{letra}')
finally: f.quit(); srv.shutdown()
print('navegador:', 'FALLOS: ' + ', '.join(mal) if mal else 'todo bien'); sys.exit(bool(mal))
