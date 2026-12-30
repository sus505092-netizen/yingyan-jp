"""Build the classic Windows app and verify a private extraction (Python 3.12)."""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import tempfile
import sys

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
APP = 'resources/app/'
VERSION = '3.0.5'
INSTALLER = 'release/Codex工作台.exe'
# Source is always taken from this checkout. Never copy app code from an installation.
SOURCES = """
    analysis_local.py app.py assets.py astral.png bench.css board.js clips.py collector.py
    creation.py desktop.cjs directing.py director.py dragon.ico DTK-LICENSE DTK-NOTICE
    flow.js index.html jimeng_catalog.json jimeng_web.cjs jimeng.py materials.py models.py
    package.json parameters.cjs posters.py product_intake.py product_match.py
    product_classifier.py product_form.js product_form.css render.py results.cjs search.py server.py
    services.py speech.py narration.py style.css sym_access.cjs sym_input.cjs sym_json.py symphony.cjs terms.py
    ui.js work.py workspace.js bridge/download.js bridge/manifest.json bridge/worker.js
""".split()
BINARIES = """
    LICENSE LICENSES.chromium.html YingyanJP.exe chrome_100_percent.pak chrome_200_percent.pak
    d3dcompiler_47.dll dxcompiler.dll electron_wer.dll ffmpeg.dll icudtl.dat resources.pak
    snapshot_blob.bin v8_context_snapshot.bin version vk_swiftshader.dll vk_swiftshader_icd.json
    vulkan-1.dll resources/default_app.asar resources/app/node.exe resources/app/dtk.zip
""".split()
SEED = 'research.sqlite3 1.jpg 2.png 3.jpg 4.jpg 5.jpg 6.jpg 7.png 7side.png'.split()
# 971 files cross-checked against the clean 3.0.2 distribution, including the seed.
# Sorted relative POSIX names in UTF-8 + NUL + each raw SHA-256 digest.
DEPS_SHA = 'e7481d6e4192998ccfaf0e1dae038f45ed28947060307398fa01083c06826d86'


def sha(path):
    with path.open('rb') as fp:
        return hashlib.file_digest(fp, 'sha256').digest()


def manifest(files):
    result = hashlib.sha256()
    for name, digest in sorted(files.items()):
        result.update(name.encode('utf-8') + b'\0' + digest)
    return result.hexdigest()


def dependencies(base):
    names = BINARIES + [APP + 'seed/' + name for name in SEED]
    for folder in ['locales', APP + 'runtime', APP + 'node_modules/playwright-core']:
        for path in (base / folder).rglob('*'):
            if (path.is_file() and '__pycache__' not in path.parts
                    and path.suffix.lower() != '.pyc' and path.name != 'direct_url.json'):
                names.append(path.relative_to(base).as_posix())
    files = {name: sha(base / name) for name in names}
    if manifest(files) != DEPS_SHA:
        raise ValueError('Unexpected runtime or seed. Supply a clean 3.0.2 distribution with --base.')
    return files


def run(cwd, *args):
    subprocess.run(args, cwd=cwd, check=True, timeout=480,
                   creationflags=subprocess.CREATE_NO_WINDOW)


def check(app):
    if json.loads((app / 'package.json').read_text('utf-8-sig'))['version'] != VERSION:
        raise ValueError('Unexpected classic version')
    if "'X-Bridge':'PAIR_ON_INSTALL'" not in (app / 'bridge/worker.js').read_text('utf-8-sig'):
        raise ValueError('Only an unpaired browser bridge may be distributed')
    db = app / 'seed/research.sqlite3'
    with closing(sqlite3.connect(db.as_uri() + '?mode=ro&immutable=1', uri=True)) as con:
        if con.execute('pragma integrity_check').fetchall() != [('ok',)]:
            raise ValueError('Invalid seed')
        tables = con.execute("select name from sqlite_master where type='table' and name not like 'sqlite_%'")
        counts = {t: con.execute('select count(*) from "' + t + '"').fetchone()[0] for t, in tables}
        if counts.pop('products', None) != 7 or any(counts.values()):
            raise ValueError('Unexpected seed content')
    for name in SOURCES:
        path = app / name
        if path.suffix in ('.png', '.ico'):
            continue
        contents = path.read_text('utf-8-sig')
        if re.search(r'[a-z]:[\\/]+(?:Users|Documents)[\\/]', contents, re.I):
            raise ValueError('Personal path in ' + name)
        if path.suffix == '.py':
            compile(contents, name, 'exec')
        elif path.suffix in ('.js', '.cjs'):
            run(app, app / 'node.exe', '--check', name)
        elif path.suffix == '.json':
            json.loads(contents)


def write_recipe(lab, names):
    """Use exact file names in both sections so incidental files cannot enter the package."""
    shutil.copyfile(TOOLS / 'installer.nsi', lab / 'installer.nsi')
    (lab / 'version.nsh').write_text(f'!define VERSION "{VERSION}"\n', 'utf-8-sig')
    files, owned, folders = [], [], set()
    previous = None
    for path in sorted(map(Path, names), key=lambda f: (str(f.parent), f.name)):
        if path.parent != previous:
            previous = path.parent
            subdir = '' if previous == Path('.') else '\\' + str(previous)
            files.append(f'SetOutPath "$INSTDIR{subdir}"')
        files.append(f'File "YingyanJP\\{path}"')
        owned.append(f'Delete "$INSTDIR\\{path}"')
        folders.update(path.parents)
    for folder in sorted(folders - {Path('.')}, key=lambda d: (-len(d.parts), str(d))):
        owned.append(f'RMDir "$INSTDIR\\{folder}"')
    for filename, lines in [('files.nsh', files), ('owned.nsh', owned)]:
        (lab / filename).write_text('\n'.join(lines) + '\n', 'utf-8-sig')


def verify(lab, exe, files):
    dest = lab / 'Extracted'
    if dest.exists():
        raise FileExistsError('Extraction directory must be new')
    run(lab, exe, '/S', '/D=' + str(dest))
    found = {p.relative_to(dest).as_posix() for p in dest.rglob('*') if p.is_file()}
    if found != set(files) | {'Uninstall.exe'}:
        raise ValueError('Unexpected extracted files')
    for name, digest in files.items():
        if sha(dest / name) != digest:
            raise ValueError('Extraction mismatch in ' + name)
    app = dest / APP
    run(lab, app / 'runtime/python.exe', '-I', '-B', '-X', 'utf8', TOOLS / 'smoke.py', app)


def stage_desktop(lab, target):
    """Recheck one local build, then test its new installation before the switch."""
    lab, target = lab.resolve(), target.resolve()
    if lab.parent != (ROOT / '.p1-local').resolve() or not lab.name.startswith(f'classic-{VERSION}-'):
        raise ValueError('Expected a local build of the current version')
    receipt = json.loads((lab / 'verified.json').read_text('utf-8'))
    exe = lab / INSTALLER
    if (receipt['version'] != VERSION or receipt['smoke'] != 'passed'
            or receipt['file'] != INSTALLER or receipt['dependencies_sha256'] != DEPS_SHA
            or receipt['bytes'] != exe.stat().st_size or receipt['sha256'] != sha(exe).hex()
            or receipt['sources'] != {name: sha(ROOT / 'classic' / name).hex() for name in SOURCES}):
        raise ValueError('Installer or source does not match this verified build')
    stage = lab / 'YingyanJP'
    files = {p.relative_to(stage).as_posix(): sha(p) for p in stage.rglob('*') if p.is_file()}
    if (len(files) != receipt['verified_files'] or manifest(files) != receipt['files_sha256']
            or any(files[APP + name].hex() != receipt['sources'][name] for name in SOURCES)):
        raise ValueError('Staged files do not match this verified build')
    target.mkdir()
    copy = target / 'installer.exe'
    shutil.copyfile(exe, copy)
    if sha(copy).hex() != receipt['sha256']:
        raise ValueError('Installer copy failed')
    verify(target, copy, files)
    (target / 'verified.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2), 'utf-8')


def main():
    local = Path(os.environ['LOCALAPPDATA'])
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path, default=local / 'Programs/YingyanJP3',
                        help='Clean distribution root containing YingyanJP.exe')
    parser.add_argument('--nsis', type=Path, help='Path to makensis.exe')
    parser.add_argument('--desktop-stage', type=Path, help='New staging directory for update-desktop.ps1')
    parser.add_argument('--verified-build', type=Path, help='Use an existing verified build for staging')
    args = parser.parse_args()
    if args.verified_build:
        if not args.desktop_stage:
            parser.error('--verified-build requires --desktop-stage')
        return stage_desktop(args.verified_build, args.desktop_stage)
    nsis = args.nsis or next(local.glob('electron-builder/Cache/nsis-3*/*/makensis.exe'), None)
    if not nsis or not nsis.is_file():
        parser.error('Cannot find NSIS 3. Specify --nsis.')
    files = dependencies(args.base)
    out = ROOT / '.p1-local'
    out.mkdir(exist_ok=True)
    lab = Path(tempfile.mkdtemp(prefix=f'classic-{VERSION}-', dir=out))
    print('Building', lab.relative_to(ROOT), flush=True)
    stage = lab / 'YingyanJP'
    for name in files:
        (stage / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(args.base / name, stage / name)
    app = stage / APP
    (app / 'bridge').mkdir()
    for name in SOURCES:
        shutil.copyfile(ROOT / 'classic' / name, app / name)
        files[APP + name] = sha(app / name)
    # Prepare model assets in a separate interpreter so native DLLs are released
    # before packaging. Only the verified encoders and generated data enter the stage.
    run(ROOT, sys.executable, '-I', '-B', '-X', 'utf8', TOOLS / 'product_model.py', app / 'vision')
    run(ROOT, sys.executable, '-I', '-B', '-X', 'utf8', TOOLS / 'voice_model.py', app / 'voice')
    for path in [*(app / 'vision').rglob('*'), *(app / 'voice').rglob('*')]:
        if path.is_file():
            files[path.relative_to(stage).as_posix()] = sha(path)
    check(app)
    write_recipe(lab, files)
    (lab / 'release').mkdir()
    run(lab, nsis.resolve(), '/INPUTCHARSET', 'UTF8', '/V2', 'installer.nsi')
    exe = lab / INSTALLER
    print('Verifying extraction', flush=True)
    verify(lab, exe, files)
    if any(sha(ROOT / 'classic' / name) != files[APP + name] for name in SOURCES):
        raise ValueError('Source changed during build. Rebuild from a stable checkout.')
    receipt = dict(version=VERSION, file=INSTALLER, sha256=sha(exe).hex(),
                   bytes=exe.stat().st_size, verified_files=len(files), smoke='passed',
                   files_sha256=manifest(files), dependencies_sha256=DEPS_SHA,
                   sources={name: files[APP + name].hex() for name in SOURCES})
    (lab / 'verified.json').write_text(json.dumps(receipt, ensure_ascii=False, indent=2), 'utf-8')
    print('Verified', exe.relative_to(ROOT), receipt['sha256'], flush=True)
    if args.desktop_stage:
        stage_desktop(lab, args.desktop_stage)


if __name__ == '__main__':
    main()
