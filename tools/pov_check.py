"""Check the Ball POV setting moves the rendered camera into the ball during a normal (non-autopilot) run.
Usage: pov_check.py [--port 8771]   (serves the repository itself)
"""
import argparse, os, subprocess, sys, time, math
from playwright.sync_api import sync_playwright

ap = argparse.ArgumentParser(description=__doc__); ap.add_argument('--port', type=int, default=8771); ap.add_argument('--reload', action='store_true', help='turn POV on, reload the page (cached build) and check it holds without touching the toggle'); ap.add_argument('--setup', default='', help='JS run before the first run, e.g. "SlopeMod.setGravity(\'twists\')"'); A = ap.parse_args()
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
srv = subprocess.Popen([sys.executable, os.path.join(REPO, 'tools', 'serve.py'), str(A.port), '--bind', '127.0.0.1', '--directory', REPO], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1)
SAMPLE = '() => new Promise(r => requestAnimationFrame(() => r({c: SlopeCoins.stats(), st: SlopeMod.stats(), t: SlopeMod.track().pos})))'
def dist(a, b): return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b))) if a and b else None
ok = True
try:
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, args=['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--autoplay-policy=no-user-gesture-required'])
        page = b.new_page(viewport={'width': 480, 'height': 300}); errs = []
        page.on('pageerror', lambda e: errs.append(str(e)))
        page.goto('http://127.0.0.1:%d/' % A.port)
        page.wait_for_function("window.SlopeMod && SlopeMod.log().some(l=>/heap \\(/.test(l))", timeout=90000)
        if A.reload:
            page.evaluate("localStorage.setItem('slope-mod.ballPov', 'true')")
            for _ in range(2):
                page.reload(); page.wait_for_function("window.SlopeMod && SlopeMod.log().some(l=>/heap \\(/.test(l))", timeout=90000)
        if A.setup: page.evaluate(A.setup)
        page.keyboard.press('Enter'); page.wait_for_timeout(1500)
        for on in ((True,) if A.reload else (False, True, False, True)):
            if not A.reload: page.evaluate("on => { var el = document.getElementById('hud-pov'); el.checked = on; el.dispatchEvent(new Event('change', {bubbles: true})); }", on)
            page.wait_for_timeout(600); ds = []
            for _ in range(12):
                v = page.evaluate(SAMPLE)
                if not v['st'].get('running'): page.keyboard.press('Enter'); page.wait_for_timeout(1500); continue
                d = dist(v['c'].get('eye'), v['c'].get('ball'))
                if on: e, bb = v['c'].get('eye'), v['c'].get('ball'); print('  eye-ball', [round(x - y, 2) for x, y in zip(e, bb)] if e and bb else None, 'x', bb and bb[0], 'vel', v['t'] and page.evaluate('SlopeMod.track().vel'), flush=True)
                if d is not None: ds.append(d)
                page.keyboard.press('ArrowLeft' if len(ds) % 2 else 'ArrowRight'); page.wait_for_timeout(120)
            page.screenshot(path=os.path.join(REPO, 'tools', 'probe_out', 'pov_%s_%d.png' % (on, len(ds))))
            med = sorted(ds)[len(ds) // 2] if ds else None
            print('pov %-5s camera-ball distance median %s (n=%d)' % (on, None if med is None else round(med, 2), len(ds)), flush=True)
            if med is None or (on and med > 0.6) or (not on and med < 1.5): ok = False
        print('log tail:', page.evaluate('SlopeMod.log().slice(-8)'))
        if errs: print('page errors:', errs[:3]); ok = False
        b.close()
finally:
    srv.terminate()
print('OK' if ok else 'FAIL'); sys.exit(0 if ok else 1)
