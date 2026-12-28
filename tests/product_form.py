"""Chrome integration check against a disposable product library.

Run with the desktop runtime's Python: python -B tests/product_form.py [app_dir]
Append --capture to also write the reviewed seed-only screenshot.
"""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading

PACKAGED = '--packaged' in sys.argv
if PACKAGED:
    sys.argv.remove('--packaged')
CAPTURE = '--capture' in sys.argv
if CAPTURE:
    sys.argv.remove('--capture')
sys.path.insert(0, str(Path(__file__).resolve().parent))
import screenshots as clean

SCRIPT = Path(__file__).with_suffix('.cjs').resolve()
SCREENSHOT = '07-product.png'


def run(home):
    clean.prepare(home / 'data')
    library = home / 'library'
    library.mkdir()
    os.environ.update(JP_HOME=str(home), JP_PRODUCT_LIBRARY=str(library))
    sys.path.insert(0, str(clean.PKG if PACKAGED else clean.ROOT / 'classic'))
    clean.SCRIPT = SCRIPT
    sys.addaudithook(clean.guard)
    import app, assets, creation, posters, server, services, work
    from PIL import Image, ImageChops, ImageStat

    assert Path.cwd().resolve() == home
    services.init()
    assets.stop.set()
    assets.init().join()
    creation.stop.set()
    creation.init()
    allowed = {'/state', '/progress', '/records', '/deliveries', '/product-scan', '/product'}

    class Handler(server.H):
        def do_POST(self):
            if self.path not in allowed:
                return self.send_error(403)
            super().do_POST()

    def images():
        return {p.name for p in app.D.iterdir() if p.suffix in ('.jpg', '.jpeg', '.png', '.webp')}

    before = images()
    with server.ThreadingHTTPServer(('127.0.0.1', 0), Handler) as http:
        os.environ['JP_PORT'] = str(http.server_port)
        threading.Thread(target=http.serve_forever, daemon=True).start()
        try:
            subprocess.run([clean.PKG / 'node.exe', SCRIPT, clean.PKG, home], check=True,
                           timeout=90, cwd=clean.ROOT)
            assert app.one('select count(*) from products') == 8
            name = app.one('select img from products where id=8')
            assert images() == before | {name} and name not in before
            with Image.open(app.D / name) as saved, Image.open(app.D / '2.png') as ref:
                def thumbnail(photo):
                    bg = Image.new('RGB', photo.size, 'white')
                    rgba = photo.convert('RGBA')
                    bg.paste(rgba, mask=rgba.getchannel('A'))
                    return bg.resize((64, 64))
                delta = ImageChops.difference(thumbnail(saved), thumbnail(ref))
                assert max(ImageStat.Stat(delta).mean) < 5, 'Saved photo does not match the selected product'
            if CAPTURE:
                shutil.copyfile(home / SCREENSHOT, clean.ROOT / 'docs/screenshots' / SCREENSHOT)
            print('PASS: one saved product and one decodable new main photo')
        finally:
            http.shutdown()
            app.pool.shutdown()
            app.db.close()


if __name__ == '__main__':
    with tempfile.TemporaryDirectory(prefix='jp-product-') as temp:
        try:
            run(Path(temp).resolve())
        finally:
            os.chdir(clean.ROOT)
