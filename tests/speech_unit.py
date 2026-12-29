"""Focused speech evidence and script tests. No service or private assets needed."""
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch


def setUpModule():
    global app, speech, narration, director
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'classic'))
    tmp = tempfile.TemporaryDirectory()
    unittest.addModuleCleanup(tmp.cleanup)
    unittest.addModuleCleanup(os.chdir, Path.cwd())
    os.environ['JP_HOME'] = tmp.name
    import app, speech, narration, director
    unittest.addModuleCleanup(app.db.close)


def cue(a, b, phrase):
    return dict(起点=a, 终点=b, 文本=phrase)


class VoiceEvidence(unittest.TestCase):
    def setUp(self):
        speech._CACHE.clear()

    def test_audio_missing_is_distinct_from_a_failed_model(self):
        with patch.object(speech, '_offline', side_effect=FileNotFoundError) as engine:
            self.assertEqual(speech.recognize(None, {}, 'a')['状态'], '无音轨')
            engine.assert_not_called()
            for _ in range(2):
                self.assertEqual(speech.recognize(None, dict(audio=True, seconds=1), 'a')['状态'], '转写失败')
            self.assertEqual(engine.call_count, 2)

    def test_fallback_is_cached_per_original_and_copied(self):
        result = speech.result('已转写', 'ok', [cue(0, 2, '使い方')])
        meta = dict(audio=True, seconds=2)
        with patch.object(speech, '_service', side_effect=ValueError), patch.object(
                speech, '_offline', return_value=result) as engine:
            first = speech.recognize(None, meta, 'a', True)
            self.assertIn('改用本机', first['说明'])
            first['片段'].clear()
            second = speech.recognize(None, meta, 'a')
            self.assertEqual(second, result)
            self.assertEqual(len(second['片段']), 1)
            speech.recognize(None, meta, 'b')
            self.assertEqual(engine.call_count, 2)

    def test_timing_confidence_and_music(self):
        def row(a, b, phrase, probability):
            return dict(offsets={'from':a, 'to':b}, text=phrase, tokens=[dict(text=phrase, p=probability)])
        rows = [row(0, 900, '音楽', 1), row(1000, 1600, 'タグ', .03),
                row(4500, 4900, 'こんにちは', .98)]
        payload = dict(result=dict(language='ja'), transcription=rows)
        self.assertEqual(speech.parse(payload, 6, [(0, 2)])['状态'], '待核实')
        rows.append(row(1600, 2600, '使い方を見て', .9))
        self.assertEqual(speech.parse(payload, 2.2, [(0, 2)])['片段'], [cue(1.6, 2.2, '使い方を見て')])

    def test_one_speech_cue_crossing_boundary(self):
        plan = dict(时长=10, 分段=[(0, 0, 5), (2, 5, 10)],
                    语音识别=dict(片段=[cue(4.9, 6, 'ファスナーを閉めて')]))
        groups = [[dict(起点=0, 终点=5)], [dict(起点=5, 终点=10)]]
        matched = narration.assign(plan, groups, dict(name='包'))
        self.assertEqual([(s['段'], s['日语']) for s in matched], [('B', 'ファスナーを閉めてね。')])
        self.assertNotIn('日语', groups[0][0])

    def test_confirmed_music_and_unsafe_actions(self):
        plan = dict(时长=4, 分段=[(0, 0, 4)], 语音识别=dict(片段=[cue(0, 3, 'ボタンを押して')]))
        group = [[dict(起点=0, 终点=4)]]
        self.assertFalse(narration.assign(dict(plan, 音频='仅有歌词'), group, {}))
        plan['语音识别']['片段'][0]['文本'] = 'ボタンを押さないでください'
        self.assertFalse(narration.assign(plan, group, {}))

    def test_matching_product_terms_and_no_prices(self):
        plan = dict(时长=6, 分段=[(0, 0, 6)], 语音识别=dict(片段=[
            cue(0, 1.9, 'この枕、今だけ1000円'), cue(2.1, 4, '厚みはここを見て')]))
        group = [[dict(起点=0, 终点=2), dict(起点=2, 终点=6)]]
        lines = [x['日语'] for x in narration.assign(plan, group, dict(name='蝴蝶枕'))]
        self.assertEqual(len(lines), 2)
        self.assertIn('枕', lines[0])
        self.assertIn('厚み', lines[1])
        self.assertNotRegex(''.join(lines), '円|1000|改善')

    def test_legacy_speech_unknown_after_product_detail_rebound(self):
        # Old review has no speech configuration. Adding a product still must
        # not lock in that decision or require repeating visual model calls.
        product = dict(id=13, name='枕', rule='枕')
        hashes = [['主商品图','a'], ['原片','b'], ['商品图','c']]
        prior = dict(来源='多模态分析', 允许口播=False, 音频='未配置转写',
                     商品='枕', 结构='细节', 人物环境='室内', 声音设计='无口播',
                     镜头=[dict({k:'无' for k in director.FIELDS}, 起点=0)])
        base = director.signature_for(hashes[:2], product)
        path = app.D/'direction'/(base+'.json')
        path.parent.mkdir(exist_ok=True)
        path.write_text(app.dump(prior), 'utf8')
        info = speech.result('已转写', 'ok', [cue(0, 2, 'この枕を見て')])
        refs = [dict(role=x, video=y) for x,y in hashes]
        with patch.object(director,'allq',side_effect=[[product],[]]), \
                patch.object(director,'identity',return_value=('new',hashes)), \
                patch.object(director,'scan',return_value=({'audio':True,'seconds':2},[])), \
                patch.object(director,'partitions',return_value=[(0,0,2)]), \
                patch.object(director.directing,'measure',return_value=([],8,-3)), \
                patch.object(speech,'recognize',return_value=info) as listen:
            plan, versions = director.build('video',13,refs)
        listen.assert_called_once()
        self.assertEqual(plan['来源'], '复用已核对分镜')
        self.assertTrue(plan['允许口播'])
        self.assertTrue(all('口播：見て、この枕。' in parts[0] for parts in versions.values()))
        self.assertEqual(path.read_text('utf8'), app.dump(prior))


if __name__ == '__main__':
    unittest.main()
