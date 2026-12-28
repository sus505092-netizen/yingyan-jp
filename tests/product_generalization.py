"""Offline diagnostic for an extracted app and a read-only folder-per-product library.

Only prints aggregate counts; the folder label is a proxy, not a human adjudication.
Drop each query photo from the reference pool. Other views of the same SKU can
remain. The zero-shot pass never uses library vectors to propose a label.
"""
import os
from pathlib import Path
import sys
import time


def run(pkg, root):
    os.environ['JP_PRODUCT_LIBRARY'] = str(root)
    sys.path.insert(0, str(pkg))
    import product_classifier as classifier
    from product_match import library_files, read_photo, VISUAL_LABELS
    _, _, bank = classifier._model()
    samples = []
    start = time.perf_counter()
    for path, label in library_files(root):
        if label not in VISUAL_LABELS or path.is_symlink():
            continue
        image = read_photo(path)
        if image is not None and min(image.size) >= 48:
            samples.append((label, classifier._vector(image)))
    if not samples:
        raise ValueError('Expected labeled product photos')
    print('Photos', len(samples), 'categories', len(set(k for k, _ in samples)),
          'seconds', round(time.perf_counter()-start, 2))
    for use_refs in (False, True):
        proposals = matched = alternatives = 0
        for i, (truth, vector) in enumerate(samples):
            refs = {}
            count = 0
            if use_refs:
                for j, (name, other) in enumerate(samples):
                    if j != i and len(refs.get(name, [])) < 6:
                        refs.setdefault(name, []).append(other)
                        count += 1
                        if count == 128:
                            break
            label, choices = classifier.classify(vector, bank, refs)
            proposals += int(bool(label))
            matched += int(truth == label)
            alternatives += int(truth in choices)
        print('With other photos' if use_refs else 'Labels only', 'suggested', proposals,
              'same category', matched, 'different category', proposals-matched,
              'abstained', len(samples)-proposals, 'in shortlist', alternatives)


if __name__ == '__main__':
    run(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve())
