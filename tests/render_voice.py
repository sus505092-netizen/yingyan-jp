"""Offline checks for spoken lines in the retimed script and the Symphony request."""
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import patch


def setUpModule():
    global app, render, sym_json
    home = tempfile.TemporaryDirectory()
    unittest.addModuleCleanup(home.cleanup)
    unittest.addModuleCleanup(os.chdir, Path.cwd())
    env = patch.dict(os.environ, JP_HOME=home.name)
    env.start()
    unittest.addModuleCleanup(env.stop)
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'classic'))
    unittest.addModuleCleanup(sys.path.pop, 0)
    import app, render, sym_json, services
    unittest.addModuleCleanup(app.db.close)
    services.init()


def draft(edges, lines, design='自然日语旁白。'):
    parts = ['【任务目标】9:16手机拍摄。', '【导演构想】测试分镜。', '参考1：商品图', '参考2：原片',
             '【声音设计】' + design]
    assert len(edges) == len(lines) + 1
    for a, b, line in zip(edges, edges[1:], lines):
        parts += [f'{a}–{b}秒', f'镜头：参考2片内{a}–{b}s，保持机位', '表现：展示',
                  '口播：' + line, '环境：室内', '声音：环境声', '要求：保留动作']
    return '\n'.join(parts)


class RenderVoice(unittest.TestCase):
    options = dict(model='test', seconds=4, ratio='9:16', resolution='720p', audio=True)
    refs = [dict(role='主商品图'), dict(role='原片')]

    def encode(self, text, **changes):
        params = dict(self.options, **changes)
        timed = render.adapt(text, params)
        self.assertEqual(timed, render.jm_adapt(text, params))
        obj = json.loads(sym_json.encode(timed, params, self.refs))
        pos = 0
        for shot in obj['分镜']:
            self.assertEqual(shot['起始秒'], pos)
            width = shot['结束秒'] - pos
            self.assertGreater(width, 0)
            if shot['口播'] != '无':
                self.assertGreaterEqual(width + 1e-8, .55)
                self.assertLessEqual(len(shot['口播']), max(5, width*8 + 1e-8))
            pos = shot['结束秒']
        self.assertEqual(pos, params['seconds'])
        self.assertEqual(re.findall(r'^镜头：(.+)$', text, re.M), [s['镜头'] for s in obj['分镜']])
        return obj

    def test_reflow_preserves_order_and_does_not_steal_time_from_later_lines(self):
        lines = ['ここを見て。', '无', 'この部分です。', '无', 'ほら。']
        text = draft([0, 1.1, 5, 5.9, 11, 11.4], lines)
        result = self.encode(text)
        self.assertEqual([s['口播'] for s in result['分镜']], lines)
        self.assertNotIn('无口播', str(result['任务']))

    def test_terminal_punctuation_only_if_needed(self):
        text = draft([0, 1, 7, 8], ['ここを見て。', '无', 'この部分です。'])
        obj = self.encode(text, seconds=1.7)
        self.assertEqual([s['口播'] for s in obj['分镜']], ['ここを見て。', '无', 'この部分です'])
        self.assertIn('口播：この部分です。', text)

    def test_exact_fit_preserves_full_line(self):
        text = draft([0, 10], ['こっちを見てね。'])
        obj = self.encode(text, seconds=1)
        self.assertEqual(obj['分镜'][0]['口播'], 'こっちを見てね。')

    def test_infeasible_timeline_is_not_silently_muted(self):
        text = draft([0, 8], ['ここを見てください。'])
        with self.assertRaisesRegex(ValueError, '加长视频或精简台词'):
            self.encode(text, seconds=1)
        muted = self.encode(text, seconds=1, audio=False)
        self.assertEqual(muted['分镜'][0]['口播'], '无')
        self.assertEqual(muted['分镜'][0]['声音'], '静音')
        self.assertFalse(muted['参数']['音频'])

    def test_manual_narration_overrides_stale_negative_sound_direction(self):
        text = draft([0, 4], ['こちら。'], design='不配旁白或对白。').replace('声音：环境声', '声音：无台词。')
        obj = self.encode(text)
        self.assertEqual(obj['分镜'][0]['口播'], 'こちら。')
        self.assertNotIn('不配旁白', str(obj))
        self.assertNotIn('无台词', str(obj))
        empty = self.encode(draft([0, 4], ['无'], design='全片静音。'))
        self.assertEqual(empty['分镜'][0]['口播'], '无')

    def test_preview_and_queued_request_are_identical(self):
        # The worker boundary is stubbed, no browser session, credit use or network.
        text = draft([0, 1, 8], ['見てください。', '无'])
        with app.lock, app.db:
            app.sql("insert into drafts(id,v,p,doc) values(1,'fixture',1,?)", (json.dumps([text]),))
            app.sql("insert into video(id,media) values('fixture','fixture.mp4')")
            app.sql("insert into hit(v,p,q) values('fixture',1,'fixture')")
            app.put('studioOptions', app.dump(dict(values=self.options, cost='1 积分')))
        params = dict(doc=1, text=text, i=0, values=self.options)
        preview = render.action('/symphonyJSON', params)['prompt']
        with patch.object(render.threading, 'Thread') as worker:
            try:
                render.action('/prepare', dict(params, direct=True, preview=preview, maxCredits=1))
                worker.return_value.start.assert_called_once()
                queued = json.loads(worker.call_args.kwargs['args'][1]['prompt'])
            finally:
                if render.guard.locked():
                    render.guard.release()
        self.assertTrue(queued.pop('任务编号'))
        self.assertEqual(queued, json.loads(preview))
        self.assertEqual(queued['分镜'][0]['口播'], '見てください。')


if __name__ == '__main__':
    unittest.main(verbosity=2)
