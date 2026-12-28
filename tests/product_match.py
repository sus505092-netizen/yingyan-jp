"""Exercise the local photo matcher with a disposable profile. Run this file directly."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image, ImageDraw, ImageOps


def setUpModule():
    global app, matcher
    home = tempfile.TemporaryDirectory()
    unittest.addModuleCleanup(home.cleanup)
    unittest.addModuleCleanup(os.chdir, Path.cwd())
    env = patch.dict(os.environ, JP_HOME=home.name, JP_PRODUCT_LIBRARY='')
    env.start()
    unittest.addModuleCleanup(env.stop)
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'classic'))
    unittest.addModuleCleanup(sys.path.pop, 0)
    import app, product_match as matcher
    unittest.addModuleCleanup(app.db.close)


def fixture(color='#4792c7'):
    image = Image.new('RGB', (840, 632), 'white')
    draw = ImageDraw.Draw(image)
    draw.ellipse((120, 56, 532, 468), fill=color)
    draw.rectangle((87, 380, 664, 410), fill='#171b26')
    return image


class LocalCatalog(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        os.environ['JP_PRODUCT_LIBRARY'] = tmp.name
        self.gallery = self.root/'电脑支架'/'详细图'
        self.gallery.mkdir(parents=True)
        self.path = self.gallery/'slippers.png'
        self.image = fixture()
        self.image.save(self.path)
        self.addCleanup(app.db.rollback)

    def test_scaled_photo_fills_six_fields_and_rejects_unrelated_or_blank_input(self):
        small = self.image.resize((420, 316))
        candidate = matcher.match(small)
        self.assertEqual(candidate['name'], '电脑支架')
        for field in ('name', 'category', 'selling', 'prohibited', 'rule', 'kw'):
            self.assertTrue(candidate[field].strip(), field)
        self.assertIn('パソコンスタンド', candidate['terms']['日语'])
        self.assertIsNone(matcher.match(fixture('red')))
        self.assertIsNone(matcher.match(Image.new('RGB', self.image.size, 'white')))

    def test_multiple_products_must_not_share_a_match(self):
        (self.root/'拖鞋').mkdir()
        self.image.save(self.root/'拖鞋'/'same.png')
        self.assertIsNone(matcher.match(self.image))

    def test_failed_decode_skipped_and_cache_refreshes_when_file_changes(self):
        (self.gallery/'broken.jpg').write_bytes(b'not an image')
        self.assertEqual(matcher.match(self.image)['name'], '电脑支架')
        fixture('red').save(self.path)
        os.utime(self.path, (1000, 1000))
        self.assertIsNone(matcher.match(self.image))
        self.assertEqual(matcher.match(fixture('red'))['name'], '电脑支架')

    def test_profile_precedence_and_term_isolation(self):
        f = app.D/'catalog.jpg'
        self.image.save(f, quality=95)
        self.addCleanup(f.unlink)
        app.sql('update products set img=?, rule=? where id=1', (f.name, '已核对的穿戴方式'))
        app.put('terms1', app.dump({'日语': ['手动检索词']}))
        terms = list(matcher.terms[1]['日语'])
        item = matcher.match(self.image)
        self.assertEqual(item['name'], '矫姿带')
        self.assertEqual(item['rule'], '已核对的穿戴方式')
        self.assertEqual(item['terms']['日语'], ['手动检索词'])
        self.assertEqual(matcher.terms[1]['日语'], terms)
        app.sql('update products set img=? where id=2', (f.name,))
        self.assertIsNone(matcher.match(self.image))

    def test_rotation_alpha_and_disabled_gallery(self):
        # Orientation is interpreted on read. Input to match has already been oriented.
        image = self.image.convert('RGBA')
        image.putpixel((300, 250), (50, 30, 20, 0))
        exif = Image.Exif()
        exif[274] = 6
        image.save(self.path, exif=exif)
        with Image.open(self.path) as stored:
            target = ImageOps.exif_transpose(stored).convert('RGB')
        self.assertEqual(matcher.match(target)['name'], '电脑支架')
        os.environ['JP_PRODUCT_LIBRARY'] = ''
        self.assertIsNone(matcher.match(target))

    def test_unknown_name_does_not_manufacture_attributes(self):
        item = matcher.describe('待确认的新品')
        self.assertEqual(item['rule'], '')
        self.assertEqual(item['selling'], '')
        self.assertEqual(item['kw'], '待确认的新品')

    def test_every_visual_class_has_a_complete_multilingual_profile(self):
        self.assertEqual(matcher.VISUAL_LABELS.keys(), matcher._CATEGORIES.keys())
        self.assertEqual(len(set(matcher.VISUAL_LABELS.values())), len(matcher.VISUAL_LABELS))
        for label, text in matcher.VISUAL_LABELS.items():
            self.assertRegex(text, r'^[a-zA-Z ]+$')
            item = matcher.describe(label)
            for field in ('name', 'category', 'selling', 'prohibited', 'rule', 'kw'):
                self.assertTrue(item[field].strip(), (label, field))
            for lang in ('中文', '日语', '英语', '韩语'):
                self.assertTrue(item['terms'][lang], (label, lang))


if __name__ == '__main__':
    unittest.main()
