"""Run packaged modules on a disposable profile and an ephemeral loopback port."""
from contextlib import closing
import http.client
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import threading


def guard(event, args):
    if event == 'subprocess.Popen' or (
            event in ('socket.connect', 'socket.bind') and args[1][0] != '127.0.0.1'):
        raise RuntimeError('External operation blocked during smoke check')


def check(pkg, home):
    shutil.copytree(pkg / 'seed', home / 'data')
    os.environ.update(JP_PRODUCT_LIBRARY="", JP_HOME=str(home), JP_INSTANCE='verify', LOCALAPPDATA=str(home),
                      USERPROFILE=str(home), PATH=str(pkg / 'runtime') + ';' + os.environ['SystemRoot'] + r'\System32')
    sys.path.insert(0, str(pkg))
    sys.addaudithook(guard)
    import app, server, work, services, assets, creation, posters, directing, director, render
    import speech, narration
    for name in ('whisper-cli.exe', 'vad-speech-segments.exe', 'ggml-small-q5_1.bin', 'vad.bin'):
        if not (speech.ENGINE / name).is_file():
            raise ValueError('Missing voice component: ' + name)
    if app.ROOT != pkg or Path.cwd().resolve() != home:
        raise ValueError('Wrong source or profile')
    services.init()
    import product_classifier
    from PIL import Image
    with Image.open(pkg / 'seed' / '1.jpg') as src:
        vector = product_classifier._vector(src.convert('RGB'))
        if vector.shape != (512,) or not .99 <= float(vector @ vector) <= 1.01:
            raise ValueError('Packaged vision inference failed')

    assets.stop.set()
    assets.init().join()
    creation.stop.set()
    creation.init()

    class ReadOnly(server.H):
        def do_POST(self):
            if self.path != '/state':
                return self.send_error(403)
            super().do_POST()

    with server.ThreadingHTTPServer(('127.0.0.1', 0), ReadOnly) as httpd:
        port = httpd.server_port
        os.environ['JP_PORT'] = str(port)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        try:
            def fetch(url, method='GET'):
                with closing(http.client.HTTPConnection('127.0.0.1', port, timeout=10)) as conn:
                    conn.request(method, url, b'{}' if method == 'POST' else None,
                                 {'Origin': f'http://127.0.0.1:{port}', 'X-App': '1'})
                    reply = conn.getresponse()
                    if reply.status != 200 or (url == '/_ready' and reply.getheader('X-Instance') != 'verify'):
                        raise ValueError('Local request failed: ' + url)
                    return reply.read()

            fetch('/_ready')
            for name in ('index.html', 'style.css', 'bench.css', 'ui.js', 'board.js', 'flow.js', 'workspace.js','product_form.js','product_form.css'):
                if fetch('/' + name) != (pkg / name).read_bytes():
                    raise ValueError('Unexpected response for ' + name)
            state = json.loads(fetch('/state', 'POST'))
            if len(state['products']) != 7 or any(state[k] for k in ('videos','jobs','creation','docs')):
                raise ValueError('Unexpected first-launch contents')
            if not all((home / 'data' / p['img']).is_file() for p in state['products']):
                raise ValueError('Missing product image')
            print('Smoke OK: packaged imports, 9 static resources, isolated profile, 7 products', flush=True)
        finally:
            httpd.shutdown()
            app.pool.shutdown()
            app.db.close()


if __name__ == '__main__':
    with tempfile.TemporaryDirectory(dir=Path.cwd()) as temp:
        cwd = Path.cwd()
        try:
            check(Path(sys.argv[1]).resolve(), Path(temp).resolve())
        finally:
            os.chdir(cwd)
