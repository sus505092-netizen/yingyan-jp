"""Replay a cached, Japanese-speaking draft offline, without touching its history.

python -B tests/voice_replay.py DATA_FOLDER DRAFT_ID ENGINE_FOLDER [--app APP_FOLDER]
Use a draft with audible Japanese speech in all three sections and saved model
settings. Only the selected draft, attached assets and product are copied.
"""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import sys
import tempfile
from time import perf_counter
from unittest.mock import patch


def install_guard():
    launches = []

    def guard(event, args):
        if event in ('socket.getaddrinfo', 'socket.connect', 'socket.bind'):
            raise RuntimeError('Offline replay cannot use the network')
        if event == 'subprocess.Popen':
            # Windows reports a command line and may omit the executable.
            command = args[1]
            if isinstance(command, str):
                command = re.match(r'(?:"[^"]+"|\S+)', command).group(0).strip('"')
            else:
                command = command[0]
            exe = Path(args[0] or command).stem.lower()
            if exe not in ('ffprobe', 'ffmpeg', 'whisper-cli', 'vad-speech-segments'):
                raise RuntimeError('Unexpected process: ' + exe)
            if exe == 'whisper-cli':
                launches.append(exe)

    sys.addaudithook(guard)
    return launches


def import_draft(data, doc):
    import app, services
    with closing(sqlite3.connect((data / 'research.sqlite3').as_uri() + '?mode=ro', uri=True)) as source:
        source.execute('BEGIN')

        def setting(key):
            return source.execute('SELECT val FROM settings WHERE k=?', (key,)).fetchone()[0]

        row = source.execute('SELECT v,p,at,doc FROM drafts WHERE id=?', (doc,)).fetchone()
        v, p, _, _ = row
        options = json.loads(setting('studioOptions'))['values']
        refs = setting('refsDoc' + str(doc))
        evidence = setting('direction' + str(doc))
        items = json.loads(refs)
        product = source.execute('SELECT id,name,rule,img,selling,prohibited FROM products WHERE id=?',
                                 (p,)).fetchone()
        media = source.execute('SELECT id,cover,media FROM video WHERE id=?', (v,)).fetchone()
        assert media[2] == items[1]['video']
        assert source.execute('SELECT 1 FROM hit WHERE v=? AND p=?', (v, p)).fetchone()
    for item in items:
        name = item.get('video') or item['file']
        photo = data / name
        if Path(name).name != name or photo.is_symlink() or photo.resolve().parent != data:
            raise ValueError('Unexpected asset path')
        shutil.copyfile(photo, app.D / name)
    services.init()
    with app.db:
        app.sql('INSERT OR REPLACE INTO products(id,name,rule,img,selling,prohibited) VALUES(?,?,?,?,?,?)',
                product)
        app.sql('INSERT INTO video(id,cover,media) VALUES(?,?,?)', media)
        app.sql('INSERT INTO hit(v,p) VALUES(?,?)', (v, p))
        app.sql('INSERT INTO drafts(id,v,p,at,doc) VALUES(?,?,?,?,?)', (doc, *row))
        app.put('refsDoc' + str(doc), refs)
        app.put('direction' + str(doc), evidence)
        app.put('studioOptions', app.dump(dict(values=options)))
    return v, p, items, options


def snapshot(doc):
    import app
    return (app.allq('SELECT * FROM drafts WHERE id=?', doc),
            app.setting('refsDoc' + str(doc)), app.setting('direction' + str(doc)))


def check_prepared(doc, segment, options, preview):
    """Inspect the actual worker envelope, never start a browser or transmit it."""
    import app, render, work
    local = dict(doc=doc, i=segment, values=options, direct=False, linked=False)
    with patch.object(render, 'threading') as worker, patch.object(render, 'guard') as gate:
        thread = worker.Thread
        gate.acquire.return_value = True
        work.handle('/prepare', json.dumps(local).encode())
        thread.return_value.start.assert_called_once()
        assert thread.call_args.kwargs['target'] is render.execute
        key, task = thread.call_args.kwargs['args']
        assert key == (doc, segment) and task['direct'] is False
        assert task['prompt'] == app.setting('sentPrompt' + str(key))
        assert len(task['prompt'].encode('utf-16-le')) // 2 <= 3500
        actual = json.loads(task['prompt'])
        assert actual.pop('任务编号') == task['attempt']
        assert actual == preview


def check_json(doc, segment, text, options, items):
    import work
    voices = re.findall(r'^口播：(.+)$', text, re.M)
    assert len(voices) == text.count('镜头：')
    spoken = [line for line in voices if line != '无']
    assert spoken and all(re.search('[ぁ-んァ-ン]', line) for line in spoken)
    assert not re.search('全片静音|无口播|不配旁白|不加人声', text)
    for linked in ((False, True) if segment else (False,)):
        for enabled in (True, False):
            request = dict(doc=doc, i=segment, text=text, linked=linked,
                           values=dict(options, audio=enabled))
            result = work.handle('/symphonyJSON', json.dumps(request).encode())
            payload = result['prompt']
            assert len(payload.encode('utf-16-le')) // 2 <= 3450
            obj = json.loads(payload)
            assert obj['参数']['音频'] is enabled
            assert obj['参数']['成片秒'] == options['seconds']
            assert obj['素材']['参考2'] == '@video 1' and len(obj['素材']) == len(items) + linked
            assert len(obj['分镜']) == len(voices)
            start = 0
            for shot, line in zip(obj['分镜'], voices):
                assert start == shot['起始秒'] < shot['结束秒']
                start = shot['结束秒']
                if enabled:
                    assert shot['口播'] == line
                else:
                    assert shot['口播'] == '无' and shot['声音'] == '静音'
            assert start == options['seconds']
            if not linked and enabled:
                check_prepared(doc, segment, request['values'], obj)
    return len(spoken)


def check_assignments(plan, parts):
    """Words must come from the same section as the supporting speech cue."""
    windows = plan['分段']
    sources = {(item['起点'], item['终点']) for item in plan['语音识别']['片段']}
    claimed = set()
    used = set()
    for match in plan['话术对应']:
        a, b = match['起点'], match['终点']
        assert (a, b) in sources and (a, b) not in used
        used.add((a, b))
        owner = max(range(len(windows)), key=lambda i:
                    min(b, windows[i][2]) - max(a, windows[i][1]))
        assert match['段'] == chr(65 + owner)
        index = match['镜'] - 1
        beat = plan['导演']['节奏'][owner][index]
        assert min(b, beat['终点']) > max(a, beat['起点'])
        assert match['日语'] == beat['日语']
        claimed.add((owner, index, match['日语']))
    scripted = {(i, j, line) for i, text in enumerate(parts)
                for j, line in enumerate(re.findall(r'^口播：(.+)$', text, re.M)) if line != '无'}
    assert scripted == claimed


def replay(data, doc, launches):
    import app, creation, director
    v, p, items, options = import_draft(data, doc)
    initial = snapshot(doc)
    previous = None
    for attempt in range(2):
        before = len(launches)
        started = perf_counter()
        plan, versions = director.build(v, p, items)
        speech = plan['语音识别']
        assert speech['状态'] == '已转写', speech['状态']
        assert plan['导演']['口播'] == '按镜日语'
        rows = speech['片段']
        assert rows and len(plan['分段']) == 3
        for row in rows:
            assert 0 <= row['起点'] < row['终点'] <= plan['时长'] + .01
            assert row['文本'].strip() and '\ufffd' not in row['文本']
        for _, a, b in plan['分段']:
            assert any(row['起点'] < b and row['终点'] > a for row in rows)
        if previous is None:
            assert len(launches) > before, 'No offline recognizer executed'
        else:
            assert len(launches) == before, 'Recognition reran on unchanged source'
            assert rows == previous
        previous = rows
        with app.db:
            first = director.store(v, p, items, plan, versions)
        assert first != doc and snapshot(doc) == initial
        report = director.report_for(dict(doc=first, v=v, p=p))
        assert report['一致'] and report['语音识别']['片段'] == rows
        for mode, parts in versions.items():
            assert len(parts) == 3
            creation.validate(parts)
            if plan['来源'] == '技术检测':
                check_assignments(plan, parts)
            saved = report['版本'][mode]
            assert json.loads(app.one('SELECT doc FROM drafts WHERE id=?', saved)) == parts
            assert report['审核'][mode] == director.audit(parts, report, mode, items)
            assert not any('口播与已核对的镜头不符' in note for note in report['审核'][mode])
            counts = [check_json(saved, i, text, options, items) for i, text in enumerate(parts)]
            print('Pass', attempt + 1, mode, 'ASR launches', len(launches) - before,
                  'transcript segments', len(rows), 'lines per part', counts,
                  'elapsed', round(perf_counter() - started, 2), 's')
    assert snapshot(doc) == initial


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('data', type=Path)
    parser.add_argument('doc', type=int)
    parser.add_argument('engine', type=Path)
    parser.add_argument('--app', type=Path, default=Path(__file__).resolve().parents[1] / 'classic')
    args = parser.parse_args()
    data, engine, app_dir = args.data.resolve(), args.engine.resolve(), args.app.resolve()
    launches = install_guard()
    cwd = Path.cwd()
    sys.path.insert(0, str(app_dir))
    with tempfile.TemporaryDirectory(prefix='voice-regression-') as folder:
        os.environ['JP_HOME'] = folder
        import app
        try:
            assert Path.cwd().resolve() == Path(folder).resolve()
            import speech
            speech.ENGINE = engine
            replay(data, args.doc, launches)
        finally:
            app.db.close()
            os.chdir(cwd)


if __name__ == '__main__':
    main()
