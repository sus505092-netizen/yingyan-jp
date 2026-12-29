"""Stage the verified Windows offline speech engine, model weights and notices."""
from hashlib import file_digest
from pathlib import Path
import shutil
import sys
from zipfile import ZipFile

INPUT = Path(__file__).resolve().parents[1] / '.p1-local' / 'voice-305'
DIGESTS = {
    'whisper.zip': 'b1514ebc099765e39fa37eb780b92a140a94c86bb0b3b3d98226b38825979732',
    'ggml-small-q5_1.bin': 'ae85e4a935d7a567bd102fe55afc16bb595bdb618e11b2fc7591bc08120411bb',
    'vad.bin': '2aa269b785eeb53a82983a20501ddf7c1d9c48e33ab63a41391ac6c9f7fb6987',
    'whisper-LICENSE': 'b5d65a59060e68c4ff940e1eddfa6f94b2d68fdf58ed7f4dd57721c997e35e9d',
    'whisper.cpp-LICENSE': 'e562a2ddfaf8280537795ac5ecd34e3012b6582a147ef69ba6a6a5c08c84757d',
    'silero-vad-LICENSE': '2e63e9a38b6e8fc0c7bc37ce174caca1862870856c6daf5697cfb785e925520b',
}
BINARIES = ('whisper-cli.exe', 'vad-speech-segments.exe', 'whisper.dll',
            'ggml.dll', 'ggml-cpu.dll', 'ggml-base.dll')


def stage(target):
    target.mkdir()
    for name, expected in DIGESTS.items():
        with (INPUT / name).open('rb') as handle:
            if file_digest(handle, 'sha256').hexdigest() != expected:
                raise ValueError('Unverified voice component: ' + name)
            handle.seek(0)
            if name == 'whisper.zip':
                with ZipFile(handle) as bundle:
                    for binary in BINARIES:
                        with bundle.open('Release/' + binary) as src, (target / binary).open('xb') as out:
                            shutil.copyfileobj(src, out)
            else:
                with (target / name).open('xb') as out:
                    shutil.copyfileobj(handle, out)


if __name__ == '__main__':
    stage(Path(sys.argv[1]))
