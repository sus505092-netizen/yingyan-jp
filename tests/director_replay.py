"""Offline smoke test. Run with the path of a backup's data folder and draft IDs.

Example: python -B tests/director_replay.py PATH_TO_DATA 72 63 44 30
The test opens the source read-only and copies only selected assets, product
metadata, shot records and generation options into a disposable workspace.
"""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import sys
import tempfile


def no_network(event, args):
    if event in ('socket.connect', 'socket.getaddrinfo'):
        raise AssertionError('Offline regression attempted network access')


def replay(src, doc, show):
    import app, creation, director, render, sym_json
    v, p, old = src.execute('SELECT v,p,doc FROM drafts WHERE id=?', (doc,)).fetchone()
    def setting(key):
        return json.loads(src.execute('SELECT val FROM settings WHERE k=?', (key,)).fetchone()[0])
    items = setting('refsDoc'+str(doc))
    report = setting('direction'+str(doc))
    values = setting('studioOptions')['values']
    with app.db:
        app.migrate('products', dict(selling='text',prohibited='text'))
        app.sql('UPDATE products SET name=?,rule=?,img=?,selling=?,prohibited=? WHERE id=?',
                (*src.execute('SELECT name,rule,img,selling,prohibited FROM products WHERE id=?', (p,)).fetchone(), p))
        if not app.one('SELECT count(*) FROM products WHERE id=?', p):
            raise ValueError('Provide a draft from the built-in product catalog')
        app.sql('INSERT INTO drafts(id,v,p,doc) VALUES(?,?,?,?)', (doc, v, p, old))
        app.put('direction'+str(doc), app.dump(report))
        app.put('refsDoc'+str(doc), app.dump(items))
    folder = Path(src.execute('PRAGMA database_list').fetchone()[2]).parent
    for item in items:
        name = item.get('video') or item['file']
        assert Path(name).name == name and (folder/name).resolve().parent == folder
        shutil.copyfile(folder/name, app.D/name)
    if report['来源'] != '技术检测':
        cache = app.D/'direction'
        cache.mkdir(exist_ok=True)
        assert re.fullmatch('[0-9a-f]{64}', report['签名'])
        (cache/(report['签名']+'.json')).write_text(app.dump(report), encoding='utf-8')
    prior = None
    for attempt in range(2):
        plan, versions = director.build(v, p, items)
        treatment = plan['导演']
        assert plan['来源'] == report['来源'], (plan['签名'], report['签名'])
        assert treatment['构想'] != prior
        previous = prior
        prior = treatment['构想']
        assert plan['分段'] and len(plan['分段']) == len(report['分段'])
        lengths = []
        for mode, parts in versions.items():
            creation.validate(parts)
            assert len(plan['审核'][mode]) == 2, plan['审核'][mode]
            for i, text in enumerate(parts):
                assert '【导演构想】'+prior in text and treatment['重拍'][i] in text
                if previous:
                    assert previous not in text
                assert all(f"参考{j}：{item['role']}" in text for j,item in enumerate(items,1))
                if not report.get('允许口播'):
                    assert set(re.findall('^口播：(.+)$', text, re.M)) == {'无'}
                elif any(s.get('日语', '无') != '无' for s in report['镜头']):
                    assert any(re.search('^口播：.*[ぁ-んァ-ン]', t, re.M) for t in parts)
                offset, start, end = plan['分段'][i]
                ranges = re.findall(r'参考2片内([\d.]+)–([\d.]+)s', text)
                assert len(ranges) == text.count('镜头：')
                pos = start-offset
                for l,h in ranges:
                    assert abs(float(l)-pos) < .006 and float(l) < float(h) <= 15
                    pos = float(h)
                assert abs(end-offset-pos) < .006
                # Exercise shortened, extended and silent timelines offline.
                # Alternate specs below are test inputs, not claims about
                # which options any particular account currently offers.
                for options in (values, dict(values, seconds=4), dict(values, seconds=10, audio=False, ratio='16:9')):
                    for linked in ((False, True) if i else (False,)):
                        refs = items+([dict(role='衔接帧')] if linked else [])
                        segment = render.segment_text(text, i, refs)
                        adapted = render.adapt(segment, options)
                        assert render.jm_adapt(segment, options) == adapted
                        assert re.findall(r'参考2片内([\d.]+)–([\d.]+)s', adapted) == ranges
                        assert '保持末帧静止' not in adapted
                        encoded = sym_json.encode(adapted, options, refs)
                        obj = json.loads(encoded)
                        assert obj['参数']['成片秒'] == options['seconds']
                        assert obj['参数']['画幅'] == options['ratio']
                        assert obj['参数']['音频'] == options['audio']
                        assert len(obj['素材']) == len(refs) and obj['素材']['参考2'] == '@video 1'
                        assert ('上段真实末帧' in adapted) == linked
                        pos = 0
                        for shot in obj['分镜']:
                            assert shot['起始秒'] == pos and shot['结束秒'] > pos
                            pos = shot['结束秒']
                            if not options['audio']:
                                assert shot['口播'] == '无' and shot['声音'] == '静音'
                            if shot['口播'] != '无':
                                assert pos-shot['起始秒'] >= .55
                                assert len(shot['口播']) <= max(5, (pos-shot['起始秒'])*8)
                        assert pos == options['seconds']
                        unit_count = len(encoded.encode('utf-16-le'))//2
                        assert unit_count <= 3450, 'reserve room for callback id'
                        lengths.append(unit_count)
                if show and not attempt:
                    print(text)
        with app.db:
            new = director.store(v, p, items, plan, versions)
        assert director.report_for(dict(doc=new, v=v, p=p))['一致']
        assert app.one('SELECT doc FROM drafts WHERE id=?', doc) == old
        print(f'#{doc} pass {attempt+1}', report['来源'], treatment['构想'].split('｜')[0],
              treatment['口播'], treatment['音轨峰值'], list(versions),
              f'{len(lengths)} encodings · UTF16 {min(lengths)}–{max(lengths)}')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('backup', type=Path)
    parser.add_argument('docs', nargs='+', type=int)
    parser.add_argument('--show', action='store_true')
    args = parser.parse_args()
    sys.addaudithook(no_network)
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'classic'))
    src = sqlite3.connect((args.backup.resolve()/'research.sqlite3').as_uri()+'?mode=ro', uri=True)
    cwd = Path.cwd()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            os.environ['JP_HOME'] = tmp
            import app
            try:
                # Generated rowids must stay above all imported draft ids.
                for selected in sorted(set(args.docs), reverse=True):
                    replay(src, selected, args.show)
            finally:
                app.db.close()
                os.chdir(cwd)
    finally:
        src.close()


if __name__ == '__main__':
    main()
