"""Isolated image intake regressions. Run: python -B tests/product_intake.py

The loopback HTTP fixture checks the compatible protocol and consent boundaries.
It is not a live multimodal model or an image-accuracy benchmark.
"""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest.mock import patch

from PIL import Image


def encode(data, fmt='PNG'):
    return f'data:image/{fmt.lower()};base64,' + base64.b64encode(data).decode()


def photo(fmt='PNG'):
    # Orientation 6 puts the red left half at the top. Transparent pixels must turn white.
    image = Image.new('RGBA', (80, 48), (0, 0, 0, 0))
    image.paste((241, 12, 30, 255), (0, 0, 40, 48))
    if fmt == 'JPEG':
        image.paste('white', (40, 0, 80, 48))
        image = image.convert('RGB')
    exif = Image.Exif()
    exif[274], exif[315] = 6, 'fixture-only'
    result = io.BytesIO()
    image.save(result, fmt, exif=exif, lossless=True)
    return result.getvalue()


class VisionFixture(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        self.server.received.append((self.path, body))
        reply = self.server.reply
        if isinstance(reply, int):
            return self.send_error(reply)
        text = reply if isinstance(reply, str) else json.dumps(reply, ensure_ascii=False)
        payload = json.dumps({'choices': [{'message': {'content': text}}]}).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


class Intake(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if 'app' in sys.modules:
            raise RuntimeError('Run in a clean process, isolated from other app instances')
        code = Path(__file__).resolve().parents[1] / 'classic'
        home = Path(cls.enterClassContext(tempfile.TemporaryDirectory(prefix='intake-'))).resolve()
        cls.addClassCleanup(os.chdir, Path.cwd())
        cls.enterClassContext(patch.dict(os.environ, JP_HOME=str(home), JP_PRODUCT_LIBRARY=''))
        sys.path.insert(0, str(code))
        cls.addClassCleanup(sys.path.remove, str(code))
        import app
        cls.addClassCleanup(app.db.close)
        cls.addClassCleanup(app.pool.shutdown)
        if Path.cwd() != home or app.D.resolve() != home / 'data':
            raise RuntimeError('Unexpected data directory')
        import product_intake, services
        services.init()
        cls.app, cls.intake, cls.services = app, product_intake, services
        cls.baseline = sqlite3.connect(':memory:')
        cls.addClassCleanup(cls.baseline.close)
        app.db.backup(cls.baseline)
        cls.http = HTTPServer(('127.0.0.1', 0), VisionFixture)
        cls.addClassCleanup(cls.http.server_close)
        worker = threading.Thread(target=cls.http.serve_forever, args=(0.05,), daemon=True)
        worker.start()
        cls.addClassCleanup(worker.join)
        cls.addClassCleanup(cls.http.shutdown)

    def setUp(self):
        self.baseline.backup(self.app.db)
        self.http.received = []
        self.http.reply = 503

    def configure(self, **extra):
        options = dict(base=f'http://127.0.0.1:{self.http.server_port}/v1',
                       vision='fixture', speech='', allowMedia=True, autoProduct=True)
        return self.services.config({**options, **extra})

    def snapshot(self):
        return (self.app.allq('select * from products order by id'),
                self.app.allq('select * from settings order by k'),
                set(self.app.D.glob('*.jpg')))

    def submission(self):
        data = photo()
        return dict(name='样例', image=encode(data), fingerprint=hashlib.sha256(data).hexdigest())

    def test_orientation_transparency_metadata_and_digest(self):
        for fmt in ('JPEG', 'PNG', 'WEBP'):
            with self.subTest(fmt=fmt):
                data = photo(fmt)
                image, digest = self.intake.decode(encode(data, fmt))
                self.assertEqual(digest, hashlib.sha256(data).hexdigest())
                self.assertEqual((image.size, image.mode), ((48, 80), 'RGB'))
                self.assertGreater(image.getpixel((20, 10))[0], 220)
                if fmt != 'JPEG':
                    self.assertEqual(image.getpixel((20, 70)), (255, 255, 255))
                self.assertFalse(image.info)
                self.assertNotIn(315, image.getexif())

    def test_invalid_inputs_are_rejected_before_any_upload(self):
        self.configure()
        panoramic = io.BytesIO()
        Image.new('L', (16001, 1)).save(panoramic, 'PNG')
        bad = [encode(b'not an image'), encode(photo(), 'JPEG'), encode(photo('JPEG')[:140], 'JPEG'),
               'data:image/png;base64,??', 'data:text/plain;base64,QQ==', encode(b''),
               encode(panoramic.getvalue()), encode(bytes(self.intake.LIMIT + 1))]
        for fmt in ('PNG', 'WEBP'):
            animation = io.BytesIO()
            Image.new('RGB', (16, 16), 'red').save(animation, fmt, save_all=True, duration=100,
                        append_images=[Image.new('RGB', (16, 16), 'blue')])
            bad.append(encode(animation.getvalue(), fmt))
        before = self.snapshot()
        for i, url in enumerate(bad):
            with self.subTest(case=i), self.assertRaises(ValueError):
                self.intake.scan({'image': url})
        self.assertEqual(self.http.received, [])
        self.assertEqual(before, self.snapshot())

    def test_changed_photo_and_duplicate_preserve_existing_data(self):
        body = self.submission()
        self.intake.create(body)
        before = self.snapshot()
        with self.assertRaisesRegex(ValueError, '更换'):
            self.intake.create({**body, 'name': '新图', 'image': encode(photo('JPEG'), 'JPEG')})
        with self.assertRaisesRegex(ValueError, '同名'):
            self.intake.create(body)
        self.assertEqual(before, self.snapshot())

    def test_partial_write_and_failed_terms_roll_back(self):
        def disk_full(image, stream, *args, **kwargs):
            stream.write(b'partial')
            raise OSError('fixture disk full')

        body = self.submission()
        before = self.snapshot()
        with patch.object(Image.Image, 'save', disk_full), self.assertRaisesRegex(ValueError, '保存失败'):
            self.intake.create(body)
        self.assertEqual(before, self.snapshot())
        with patch.object(self.intake, 'put', side_effect=sqlite3.OperationalError), \
                self.assertRaises(sqlite3.OperationalError):
            self.intake.create(body)
        self.assertEqual(before, self.snapshot())

    def test_library_has_priority_over_authorized_service(self):
        self.configure()
        with tempfile.TemporaryDirectory() as library, patch.dict(os.environ, JP_PRODUCT_LIBRARY=library):
            path = Path(library) / '电脑支架' / 'fixture.png'
            path.parent.mkdir()
            path.write_bytes(photo())
            result = self.intake.scan({'image': encode(path.read_bytes())})
            self.assertEqual(result['source'], 'library')
            self.assertEqual(result['fields']['name'], '电脑支架')
            self.assertTrue(all(result['fields'].values()))
            self.assertEqual(self.http.received, [])

    def test_explicit_authorization_is_required(self):
        with self.assertRaises(ValueError):
            self.configure(allowMedia=False)
        import product_classifier
        with patch.object(product_classifier, 'ROOT', Path.cwd() / 'without-model'):
            for opts in ({'autoProduct': False}, {'vision': ''}, {'base': ''}):
                with self.subTest(options=opts):
                    self.assertFalse(self.configure(**opts)['autoProduct'])
                    self.assertEqual(self.intake.scan(self.submission())['source'], 'manual')
        self.assertEqual(self.http.received, [])

    def test_loopback_protocol_edit_and_save(self):
        self.configure()
        self.http.reply = dict(name='样品收纳盒', category='收纳', selling='红色盒盖',
                               prohibited='不宣称容量', rule='确认尺寸后再使用',
                               kw=['收纳盒', '収納ケース'], terms={
                                   '日语': [' 収納ケース ', '収納ケース', 12, '収納箱'],
                                   '英语': ['storage box'], '无效语言': ['ignore']})
        before = self.snapshot()
        url = encode(photo('JPEG'), 'JPEG')
        draft = self.intake.scan({'image': url})
        self.assertEqual(before, self.snapshot())
        self.assertEqual(draft['source'], 'vision')
        self.assertEqual(len(self.http.received), 1)
        path, request = self.http.received[0]
        self.assertEqual((path, request['model']), ('/v1/chat/completions', 'fixture'))
        text, picture = request['messages'][0]['content']
        self.assertIn('terms', text['text'])
        image = picture['image_url']['url']
        self.assertTrue(image.startswith('data:image/jpeg;base64,'))
        with Image.open(io.BytesIO(base64.b64decode(image.split(',')[1]))) as sent:
            self.assertEqual(sent.size, (48, 80))
            self.assertFalse(sent.getexif())
        fields = draft['fields']
        self.assertEqual(fields['kw'], '收纳盒、収納ケース')
        self.assertEqual(set(fields), set(self.intake.FIELDS))
        self.assertTrue(all(fields.values()))
        fields['selling'] = '已人工核对'
        pid = self.intake.create(dict(**fields, image=url, fingerprint=draft['fingerprint'],
                                      terms=draft['terms']))['p']
        row = self.app.allq('select * from products where id=?', pid)[0]
        self.assertEqual({k: row[k] for k in fields}, fields)
        words = json.loads(self.app.setting('terms' + str(pid)))
        self.assertEqual(words['日语'], ['収納ケース', '収納箱'])
        self.assertEqual(words['英语'], ['storage box'])
        self.assertNotIn('无效语言', words)
        with Image.open(self.app.D / row['img']) as saved:
            self.assertEqual((saved.format, saved.size), ('JPEG', (48, 80)))
            self.assertFalse(saved.getexif())
            self.assertTrue(all(ch > 240 for ch in saved.getpixel((20, 70))))
        self.assertEqual(len(self.http.received), 1)

    def test_unreliable_replies_fall_back_without_fabrication(self):
        import product_classifier
        self.configure()
        before = self.snapshot()
        with patch.object(product_classifier, 'ROOT', Path.cwd() / 'without-model'):
            for reply in (503, 'not JSON', {'uncertain': True}, {'name': '未知商品'}):
                with self.subTest(reply=reply):
                    self.http.reply = reply
                    result = self.intake.scan(self.submission())
                    self.assertEqual(result['source'], 'manual')
                    self.assertFalse(any(result['fields'].values()))
                    self.assertIn('视觉服务', result['message'])
        self.assertEqual(len(self.http.received), 4)
        self.assertEqual(before, self.snapshot())

    def test_legacy_consent_and_model_name_change_do_not_send_photos(self):
        import product_classifier
        self.configure()
        with self.app.db:
            self.app.put('vision', 'changed-without-authorization')
        with patch.object(product_classifier, 'ROOT', Path.cwd() / 'without-model'):
            self.assertEqual(self.intake.scan(self.submission())['source'], 'manual')
        self.assertEqual(self.http.received, [])


if __name__ == '__main__':
    def local_only(event, args):
        if event in ('socket.getaddrinfo', 'socket.connect'):
            host = args[0] if event == 'socket.getaddrinfo' else args[1][0]
            if host != '127.0.0.1':
                raise RuntimeError('External connection refused')

    sys.addaudithook(local_only)
    unittest.main(verbosity=2)
