"""CPU-only category proposals. No network, runtime downloads or profile changes."""
from functools import lru_cache
from pathlib import Path
import os
import sys
import json
import threading

from PIL import Image, ImageOps, ImageStat
from product_match import VISUAL_LABELS, library_files, read_photo

ROOT = Path(__file__).resolve().parent / 'vision'
_gate = threading.Lock()


@lru_cache(maxsize=1)
def _model():
    if json.loads((ROOT / 'labels.json').read_text('utf8')) != VISUAL_LABELS:
        raise ValueError('Offline labels are out of date')
    if str(ROOT) not in sys.path:
        sys.path.append(str(ROOT))
    import numpy as np
    import onnxruntime as ort
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    options.inter_op_num_threads = 1
    options.add_session_config_entry('session.intra_op.allow_spinning', '0')
    options.add_session_config_entry('session.inter_op.allow_spinning', '0')
    session = ort.InferenceSession(str(ROOT / 'vision_model_quantized.onnx'),
                                   sess_options=options, providers=['CPUExecutionProvider'])
    bank = np.load(ROOT / 'labels.npy', allow_pickle=False)
    if bank.shape[0] <= len(VISUAL_LABELS) or bank.shape[1] != 512:
        raise ValueError('Unexpected classifier dimensions')
    return np, session, bank


def _vector(image):
    np, session, labels = _model()
    crops = [ImageOps.fit(image, (224, 224), method=Image.Resampling.BICUBIC)]
    if abs(image.width / image.height - 1) > .15:
        crops.append(ImageOps.pad(image, (224, 224), method=Image.Resampling.BICUBIC, color='white'))
    pixels = np.stack([np.asarray(crop) for crop in crops]).astype('float32') / 255
    pixels -= [.48145466, .4578275, .40821073]
    pixels /= [.26862954, .26130258, .27577711]
    features = session.run(['image_embeds'], {'pixel_values': pixels.transpose(0, 3, 1, 2)})[0]
    features /= np.linalg.norm(features, axis=1, keepdims=True).clip(min=1e-8)
    mean = features.mean(axis=0)
    return mean / max(float(np.linalg.norm(mean)), 1e-8)


@lru_cache(maxsize=512)
def _reference(path, size, modified):
    photo = read_photo(path)
    if photo is not None and min(photo.size) >= 48:
        return _vector(photo)


def _examples():
    """Sample only known local categories. Keep a bounded in-memory cache."""
    root = os.environ.get('JP_PRODUCT_LIBRARY', r'D:\产品图')
    groups = {}
    for path, label in library_files(root):
        if label not in VISUAL_LABELS or len(groups.get(label, [])) >= 6:
            continue
        try:
            if path.is_symlink() or not path.is_file():
                continue
            stat = path.stat()
            if stat.st_size > 24 * 1024 * 1024:
                continue
            vector = _reference(path, stat.st_size, stat.st_mtime_ns)
        except OSError:
            continue
        if vector is not None:
            groups.setdefault(label, []).append(vector)
        if sum(map(len, groups.values())) >= 128:
            break
    return groups


def classify(vector, bank, groups):
    """Combine nearest visual references with zero-shot category descriptions."""
    scores = (bank @ vector).tolist()
    order = sorted(range(len(scores)), key=scores.__getitem__, reverse=True)
    names = list(VISUAL_LABELS)
    best, runner = order[:2]
    choices = [names[i] for i in order if i < len(names)][:3]
    image_scores = {}
    for name, candidates in groups.items():
        near = sorted((float(vector @ item) for item in candidates), reverse=True)[:2]
        image_scores[name] = .72 * near[0] + .28 * sum(near) / len(near)
    if image_scores:
        closest = max(image_scores, key=image_scores.get)
        top = image_scores[closest]
        second = max((v for k, v in image_scores.items() if k != closest), default=0)
        if top >= .7:
            choices = list(dict.fromkeys([closest, *choices]))[:3]
        # A visually unrelated nearest neighbour is not positive evidence.
        consistent = scores[best] - scores[names.index(closest)] < .04 or top > .85
        if top >= .77 and top - second >= .05 and consistent:
            return closest, choices
        if top >= .7 and (best >= len(names) or closest != names[best]):
            return None, choices
    # Cosine similarities are not probabilities. Distractors and ambiguous photos
    # must not silently turn into product facts.
    if best >= len(names) or scores[best] < .28 or scores[best] - scores[runner] < .02:
        return None, choices if best < len(names) else []
    return names[best], choices


def predict(image):
    if (not (ROOT / 'labels.json').is_file() or min(image.size) < 48
            or max(ImageStat.Stat(image.resize((48, 48))).stddev) < 6):
        return None, []
    with _gate:
        try:
            return classify(_vector(image), _model()[2], _examples())
        except Exception as exc:
            raise RuntimeError('Local classifier unavailable') from exc
