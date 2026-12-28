"""Run with Python, Pillow, ffmpeg and ffprobe. No saved user data required."""
from pathlib import Path
import os
import sys
import tempfile
import unittest


def setUpModule():
    global app, clips, directing, director, creation
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'classic'))
    home = tempfile.TemporaryDirectory()
    unittest.addModuleCleanup(home.cleanup)
    unittest.addModuleCleanup(os.chdir, Path.cwd())
    os.environ['JP_HOME'] = home.name
    import app, clips, directing, director, creation
    unittest.addModuleCleanup(app.db.close)


class DirectionTests(unittest.TestCase):
    refs = [dict(role='主商品图'), dict(role='原片'), dict(role='场景图'), dict(role='人物图')]
    product = dict(name='枕', rule='中央圆孔、两侧隆起，不承诺改善睡眠。')

    def test_legacy_references_are_relative_to_the_actual_clips(self):
        old = dict(分段=[(0, 0, 11), (8, 11, 22)], 切点=[n/10 for n in range(1, 220)],
                   元数据=dict(audio='aac'))
        parts = director.reference_parts(old, self.product, self.refs)
        creation.validate(parts)
        self.assertEqual(len(parts), 2)
        self.assertIn('参考2片内3.0000–', parts[1])
        self.assertIn('参考3只取空间和光向', parts[1])
        self.assertIn('依参考4统一成年人物与衣着', parts[0])
        self.assertIn('承接上一段末帧', parts[1])
        self.assertLessEqual(parts[0].count('镜头：'), 7)
        self.assertEqual(directing._features(self.product), ['中央圆孔', '两侧隆起'])

    def test_absent_track_and_actual_silence_override_a_stale_voice(self):
        for silent_aac in (False, True):
            with self.subTest(silent_aac=silent_aac):
                target = Path(f'clip-{silent_aac}.mp4')
                audio = ['-f', 'lavfi', '-i', 'anullsrc=r=16000:cl=mono', '-c:a', 'aac'] if silent_aac else []
                clips.run('ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=black:s=96x160:r=24',
                          *audio, '-t', '1', '-c:v', 'libx264', str(target))
                meta = clips.probe(target, strict=True)
                plan = dict(来源='逐片复核', 分段=[(0, 0, 1)], 允许口播=True,
                            镜头=[dict(起点=0, 终点=1, 日语='ほら。', 编号='Shot 01')])
                d = directing.describe(target, meta, plan, self.product, self.refs, None)
                self.assertEqual(d['口播'], '全片静音')
                self.assertFalse(plan['允许口播'])
                self.assertEqual(plan['镜头'][0]['日语'], '无')
                self.assertEqual(d['节奏'][0][0]['峰值秒'], None)
                if silent_aac:
                    self.assertLessEqual(d['音轨峰值'], -70)
                else:
                    self.assertIsNone(d['音轨峰值'])

    def test_sparse_product_and_no_extra_assets(self):
        old = dict(分段=[(0, 0, .3)], 切点=[], 元数据=dict(audio=None))
        parts = director.reference_parts(old, dict(name='未补充规格', rule=None), self.refs[:2])
        creation.validate(parts)
        self.assertNotIn('参考3', parts[0])
        self.assertIn('声音：静音', parts[0])
        self.assertIn('口播：无', parts[0])


if __name__ == '__main__':
    unittest.main()
