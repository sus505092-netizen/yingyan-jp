"""Prepare an optional offline CPU classifier from hash-pinned public artifacts.

The two encoder models are used separately. Only the image encoder and category
vectors go to customers. No shop data, reference photos or training set needed.
"""
from pathlib import Path
import hashlib
import json
import os
import re
import shutil
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / '.p1-local' / 'product-304'
VISION = 'vision_model_quantized.onnx'
TEXT = 'text_model_quantized.onnx'
INPUTS = {
    VISION: '583fd1110a514667812fee7d684952aaf82a99b959760c8d7dca7e0ab9839299',
    TEXT: '73baab855d406190da9faa498cfedf65f15cf309f4cc7385b7b032e6d08e5c3a',
    'tokenizer.json': 'f7f3b7af117d467b58374797691a6438d3e6b9e9cef800dfd5dced7f697a90cd',
    'CLIP-LICENSE': '987e63b32f6c89ff5160e429458a872ff048e6860b590a3912e938f9da8f14db',
    'numpy.whl': '08beddf13648eb95f8d867350f6a018a4be2e5ad54c8d8caed89ebca558b2818',
    'onnxruntime.whl': '7f801318476cd7003d636a5b392f7a37c08b6c8d2f829773f3c3887029e03f32',
}
NEGATIVES = [
    'a landscape', 'a pet', 'a person posing for a portrait', 'a screen full of text',
    'a screenshot of a software application', 'food and drinks', 'an empty room',
    'a product label or packaging', 'an abstract graphic design', 'an unrelated object',
    'a group of people', 'a car', 'a phone', 'a laptop', 'a piece of furniture',
    'a child', 'a book', 'a bottle of cosmetics', 'a camera', 'a flower', 'a plush toy',
    'a washing machine', 'a cooking pot', 'a bed with sheets', 'a necklace', 'a cardboard box',
]


def verify():
    for name, digest in INPUTS.items():
        with (CACHE / name).open('rb') as fp:
            if hashlib.file_digest(fp, 'sha256').hexdigest() != digest:
                raise ValueError('Offline classifier input mismatch: ' + name)


def text_encoder():
    model = json.loads((CACHE / 'tokenizer.json').read_text('utf-8'))['model']
    ranks = {tuple(pair.split()): i for i, pair in enumerate(model['merges'])}
    vocab = model['vocab']

    def encode(sentence):
        # Only our curated, lowercase ASCII label phrases are accepted here.
        if not re.fullmatch('[a-z ]+', sentence):
            raise ValueError(sentence)
        ids = [vocab['<|startoftext|>']]
        for word in sentence.split():
            parts = [*word[:-1], word[-1] + '</w>']
            while len(parts) > 1:
                pair = min(zip(parts, parts[1:]), key=lambda p: ranks.get(p, float('inf')))
                if pair not in ranks:
                    break
                merged = []
                index = 0
                while index < len(parts):
                    if tuple(parts[index:index + 2]) == pair:
                        merged.append(''.join(pair))
                        index += 2
                    else:
                        merged.append(parts[index])
                        index += 1
                parts = merged
            ids.extend(vocab[part] for part in parts)
        return ids + [vocab['<|endoftext|>']]
    return encode


def extract(dest):
    for whl in ('numpy.whl', 'onnxruntime.whl'):
        with ZipFile(CACHE / whl) as archive:
            for name in archive.namelist():
                if '/tests/' in name or '/test/' in name:
                    continue
                runtime = name.startswith(('numpy/', 'numpy.libs/', 'onnxruntime/capi/'))
                if ((runtime and name.endswith(('.py', '.pyd', '.dll')))
                        or name in ('onnxruntime/__init__.py', 'onnxruntime/LICENSE',
                                    'onnxruntime/ThirdPartyNotices.txt', 'onnxruntime/Privacy.md',
                                    'numpy-1.26.4.dist-info/LICENSE.txt')):
                    archive.extract(name, dest)


def build(dest):
    verify()
    dest.mkdir(parents=True, exist_ok=False)
    extract(dest)
    for name in ('CLIP-LICENSE', VISION):
        shutil.copyfile(CACHE / name, dest / name)
    sys.path[:0] = [str(dest), str(ROOT / 'classic')]
    import numpy as np
    import onnxruntime as ort
    from product_match import VISUAL_LABELS
    encode = text_encoder()
    phrases = list(VISUAL_LABELS.values()) + NEGATIVES
    templates = ('a photo of {}', 'a product photo of {}', 'a close up of {}')
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 2
    session = ort.InferenceSession(str(CACHE / TEXT), sess_options=opts, providers=['CPUExecutionProvider'])
    vectors = []
    for template in templates:
        tokens = [encode(template.format(p)) for p in phrases]
        length = max(map(len, tokens))
        # The CLIP text encoder pools at the first EOS token behind a causal mask.
        rows = np.array([t + [0] * (length - len(t)) for t in tokens], dtype=np.int64)
        batch = np.concatenate([session.run(None, {'input_ids': rows[i:i+8]})[0]
                                for i in range(0, len(rows), 8)])
        vectors.append(batch / np.linalg.norm(batch, axis=1, keepdims=True))
    bank = np.mean(vectors, axis=0)
    bank /= np.linalg.norm(bank, axis=1, keepdims=True)
    np.save(dest / 'labels.npy', bank, allow_pickle=False)
    (dest / 'labels.json').write_text(json.dumps(VISUAL_LABELS, ensure_ascii=False), 'utf8')
    print('Prepared offline recognition for', len(VISUAL_LABELS), 'categories', flush=True)


if __name__ == '__main__':
    build(Path(sys.argv[1]).resolve())
