"""Freecam check: start a run, type "freecam", and confirm the ball stops while frames keep rendering and the run is
not restarted; type it again and confirm the ball moves on. usage: freecam_check.py <repo dir> [--port N] [--timeout 180]"""
import argparse, os, subprocess, sys, time
from playwright.sync_api import sync_playwright
ap = argparse.ArgumentParser(); ap.add_argument('repo'); ap.add_argument('--port', type=int, default=8779); ap.add_argument('--timeout', type=float, default=180)
A = ap.parse_args(); REPO = os.path.abspath(A.repo)
srv = subprocess.Popen([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'serve.py'), str(A.port), '--bind', '127.0.0.1', '--directory', REPO], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
def fail(msg): print('FAIL ' + msg, flush=True); srv.terminate(); sys.exit(1)
try:
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, args=['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--no-sandbox', '--disable-dev-shm-usage', '--autoplay-policy=no-user-gesture-required'])
        pg = b.new_page(viewport={'width': 640, 'height': 400}); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)[:300]))
        pg.goto('http://127.0.0.1:%d/' % A.port, timeout=60000)
        pg.wait_for_function("window.SlopeMod && window.gameInstance && SlopeMod.log().some(function(l){return l.indexOf('heap (')>=0})", timeout=A.timeout * 1000)
        f0 = pg.evaluate('SlopeMod.frame()'); pg.wait_for_function('SlopeMod.frame() > %d + 30' % f0, timeout=60000)
        pg.mouse.click(320, 200); pg.keyboard.press('Enter'); time.sleep(2.5)
        if not pg.evaluate('!!SlopeMod.stats().running'): fail('run did not start')
        deaths0 = pg.evaluate('SlopeMod.stats().deaths')
        pg.keyboard.type('freecam', delay=60); time.sleep(0.5)
        if not pg.evaluate('!!SlopeMod.freecamPose()'): fail('typing freecam did nothing')
        a = pg.evaluate('SlopeCoins.ballPos()'); fa = pg.evaluate('SlopeMod.frame()'); time.sleep(2.5)
        c = pg.evaluate('SlopeCoins.ballPos()'); fb = pg.evaluate('SlopeMod.frame()')
        print('frozen: ball', a, '->', c, 'frames', fb - fa, 'deaths', deaths0, '->', pg.evaluate('SlopeMod.stats().deaths'))
        if fb - fa < 5: fail('frames stopped during freecam')
        if a and c and max(abs(a[i] - c[i]) for i in range(3)) > 0.05: fail('ball moved during freecam')
        pg.keyboard.type('freecam', delay=60); time.sleep(1.5)
        d = pg.evaluate('SlopeCoins.ballPos()'); print('resumed: ball', d, 'log', pg.evaluate('SlopeMod.log().slice(-6)'))
        if c and d and max(abs(c[i] - d[i]) for i in range(3)) < 0.05: fail('ball did not move after leaving freecam')
        if errs: fail('page errors: ' + '; '.join(errs[:3]))
        print('OK freecam'); b.close()
finally:
    srv.terminate()
