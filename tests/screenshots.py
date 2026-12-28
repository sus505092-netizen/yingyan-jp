"""Capture the classic desktop from an isolated clean install, never the active profile.

Run with the installed distribution's Python 3.12 runtime (use -B).
Optional argument: path to the app folder containing node.exe, runtime and seed.
"""
import hashlib
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
from contextlib import closing

ROOT = Path(__file__).resolve().parents[1]
PKG = (Path(sys.argv[1]) if len(sys.argv) > 1 else
       Path(os.environ['LOCALAPPDATA']) / 'Programs/YingyanJP3/resources/app').resolve()
SCRIPT = ROOT / 'tests/screenshots.cjs'
SEED = {
    'research.sqlite3': 'fdc8210c3c949835727e92d3f861663f7fcc31974b33e1548b3b0509a5b4d8f3',
    '1.jpg': '71857092db0d25d141bc2bd4e2f94b17d23c221fa07b1289200269c4d13a3bfd',
    '2.png': '5a79e48881c4ee660eabcdcdcde554cab409686241692c5f810060ce2888df57',
    '3.jpg': 'ac87907ba1f80898c6ad338dfb20aab37da9d2c5e7f9183ddf8cff10736a8042',
    '4.jpg': '435169ce912d6a9244baa02b2c8619c18e29df9d9245dec4d6e0e974b7dae307',
    '5.jpg': 'd3fa5d76a22dd8b3684d7663678f75ec2b3eb0251058c053cebc74274d25fb87',
    '6.jpg': '32918a2cd88d3aaa22cc24aeba0b3276a7b3bf03e96c8a506b39a732679a1632',
    '7.png': '006a52b75fb4d50a86f12877b03f169fd7647d201b561e72aeffc1502b9b658b',
    '7side.png': 'deeeac25306c4c2e811fb0317d7102c5a87b39c7583811b9fe4168dfab0ed9ab',
}


def prepare(dest):
    dest.mkdir()
    for name, expected in SEED.items():
        data = (PKG / 'seed' / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError('Unapproved seed file: ' + name)
        (dest / name).write_bytes(data)
    db = dest / 'research.sqlite3'
    with closing(sqlite3.connect(db.as_uri() + '?mode=ro', uri=True)) as conn:
        tables = conn.execute("select name from sqlite_master where type='table' and name not like 'sqlite_%'")
        for name, in tables:
            rows = conn.execute('select count(*) from "' + name + '"').fetchone()[0]
            if rows != (7 if name == 'products' else 0):
                raise ValueError('Unexpected seed data')


def guard(event, args):
    if event == 'socket.connect' and args[1][0] != '127.0.0.1':
        raise RuntimeError('External connection refused')
    if event == 'subprocess.Popen' and str(SCRIPT) not in str(args[1]):
        raise RuntimeError('Unexpected subprocess')


def run(home):
    prepare(home / 'data')
    os.environ['JP_HOME'] = str(home)
    sys.path.insert(0, str(ROOT / 'classic'))
    sys.addaudithook(guard)
    import app, server, work, services, assets, creation, posters
    if Path.cwd().resolve() != home:
        raise RuntimeError('Incorrect profile')
    services.init()
    assets.stop.set()
    assets.init().join()
    creation.stop.set()
    creation.init()

    class Handler(server.H):
        def do_POST(self):
            if self.path not in ('/state', '/progress', '/records', '/deliveries'):
                return self.send_error(403)
            super().do_POST()

    with server.ThreadingHTTPServer(('127.0.0.1', 0), Handler) as http:
        os.environ['JP_PORT'] = str(http.server_port)
        threading.Thread(target=http.serve_forever, daemon=True).start()
        try:
            subprocess.run([PKG / 'node.exe', SCRIPT, PKG, home], check=True, timeout=60, cwd=ROOT)
            output = ROOT / 'docs/screenshots'
            output.mkdir(exist_ok=True, parents=True)
            for file in home.glob('*.png'):
                shutil.copyfile(file, output / file.name)
        finally:
            http.shutdown()
            app.pool.shutdown()
            app.db.close()


if __name__ == '__main__':
    with tempfile.TemporaryDirectory(prefix='jp-clean-') as temp:
        try:
            run(Path(temp).resolve())
        finally:
            os.chdir(ROOT)
