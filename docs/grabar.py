"""Graba docs/img/dia.webp: un laborable normal, de las 5 a las 24 h. Uso: uv run --no-project --with selenium python docs/grabar.py (Firefox y ffmpeg)"""
import base64, functools, http.server, subprocess, tempfile, threading, time
from pathlib import Path
from selenium import webdriver
RAIZ = Path(__file__).resolve().parent.parent

class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_): pass
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(H, directory=RAIZ / 'web')); threading.Thread(target=srv.serve_forever, daemon=True).start()
o = webdriver.FirefoxOptions(); o.add_argument('-headless'); o.set_preference('ui.prefersReducedMotion', 1); f = webdriver.Firefox(options=o)
try:
    f.set_window_size(1300, 1000); f.get(f'http://127.0.0.1:{srv.server_address[1]}/')
    for _ in range(100):
        if f.execute_script('return document.documentElement.dataset.listo') == '1': break
        time.sleep(.1)
    f.execute_script("""document.querySelector('#verdia').click(); document.querySelector('#panel').style.visibility = 'hidden'; const M = bici.mapa; M.margen = [0, 0, 0, 0]; M.encajar(bici.estaciones.map((e) => e.xy).filter((p) => p[1] < 3300 && p[0] > -3600), .3, false);
      window.cuadro = (m) => { const h = document.querySelector('#hora'); h.value = m; h.dispatchEvent(new Event('input')); for (const e of bici.estaciones) e.nivel = e.meta; M.sucio = true; M.cuadro();
        const c = M.c, t = document.querySelector('#reloj').textContent; c.setTransform(M.d, 0, 0, M.d, 0, 0); c.fillStyle = '#fffdf7'; c.fillRect(24, 24, 214, 92); c.strokeStyle = '#17357f'; c.lineWidth = 3; c.strokeRect(24, 24, 214, 92); c.lineWidth = 1; c.strokeRect(30, 30, 202, 80);
        c.fillStyle = '#17357f'; c.font = '62px Vidaloka'; c.textAlign = 'center'; c.textBaseline = 'middle'; c.fillText(t, 131, 73); return document.querySelector('#plano').toDataURL('image/png').split(',')[1]; }""")
    with tempfile.TemporaryDirectory() as t:
        for i, m in enumerate(range(300, 1436, 15)): (Path(t) / f'{i:03}.png').write_bytes(base64.b64decode(f.execute_script('return cuadro(arguments[0])', m)))
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-framerate', '9', '-i', f'{t}/%03d.png', '-vf', 'scale=900:-2:flags=lanczos', '-c:v', 'libwebp_anim', '-quality', '58', '-compression_level', '5', '-loop', '0', str(RAIZ / 'docs/img/dia.webp')], check=True)
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', f'{t}/016.png', '-vf', 'scale=900:-2', str(RAIZ / '.tmp/dia-muestra.png')], check=True)
    print('docs/img/dia.webp', (RAIZ / 'docs/img/dia.webp').stat().st_size // 1024, 'KB')
finally: f.quit(); srv.shutdown()
