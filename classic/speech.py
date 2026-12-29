"""Read speech evidence from the selected full original, never a poster or a clipped upload."""
from collections import OrderedDict
from copy import deepcopy
import json
from pathlib import Path
import re
import subprocess
import tempfile
import threading

import clips

ENGINE = Path(__file__).resolve().parent / 'voice'
_GATE = threading.Lock()
_CACHE = OrderedDict()
_LOCAL = '本机 Silero VAD + Whisper small'
_BAD = re.compile(r'音楽|拍手|ご視聴ありがとう|字幕制作|ご清聴|チャンネル登録|thanks for watching|subtitles by|[♪♫]', re.I)


def result(status, reason, segments=(), language='', source=_LOCAL):
    return dict(状态=status, 说明=reason, 片段=list(segments), 语言=language, 来源=source)


def _run(executable, *args, timeout):
    return subprocess.run([str(ENGINE / executable), *map(str, args)], cwd=ENGINE, check=True,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout,
                          creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)).stdout


def parse(payload, seconds, regions):
    language = payload['result']['language']
    rows = []
    previous = -1
    duplicates = {}
    for item in payload['transcription']:
        text = ' '.join(item['text'].split())
        if not text or '\ufffd' in text or _BAD.search(text):
            continue
        start = max(0., item['offsets']['from'] / 1000)
        end = min(seconds, item['offsets']['to'] / 1000)
        if end <= start or start < previous or not any(start < b+.45 and end > a-.45 for a,b in regions):
            continue
        probs = [t['p'] for t in item.get('tokens',[]) if t.get('text') and not t['text'].startswith('[')]
        if probs and sum(probs) / len(probs) < .37:
            continue
        if len(text) > 300 or re.search(r'(.{2,16})\1{3,}', text):
            continue
        key = re.sub(r'\W', '', text)
        duplicates[key] = duplicates.get(key, 0) + 1
        if not key or duplicates[key] > 2:
            continue
        rows.append(dict(起点=start, 终点=end, 文本=text))
        previous = start
    if not rows:
        return result('待核实', '检测到疑似人声，未能提取可靠话术。请试听原片。')
    return result('已转写', f'原声语言 {language}，{len(rows)} 个时间片。自动转写可能有同音字错误，原话仅供核对。', rows, language)


def _offline(source, seconds):
    with tempfile.TemporaryDirectory(prefix='jp-voice-') as tmp:
        wav = Path(tmp) / 'source.wav'
        clips.run('ffmpeg', '-v', 'error', '-i', str(source.resolve()), '-map', '0:a:0',
                  '-vn', '-ac', '1', '-ar', '16000', '-c:a', 'pcm_s16le', str(wav))
        raw = _run('vad-speech-segments.exe', '-vm', 'vad.bin', '-f', wav, '-vt', '.34',
                   '-vsd', '350', '-vp', '120', '-np', timeout=90).decode('utf8', 'replace')
        # In this pinned CLI these offsets are centiseconds.
        regions = [(float(a)/100, float(b)/100) for a,b in re.findall(
            r'Speech segment \d+: start = ([\d.]+), end = ([\d.]+)', raw)]
        if not regions:
            if re.search(r'Detected 0 speech segments?|No speech segments', raw, re.I):
                return result('未检出语音', '人声检测未发现连续讲话。可试听原片后补充。')
            return result('转写失败', '无法读取本机人声检测结果，请检查语音组件。')
        # Decode the full waveform. Cutting to VAD boundaries can lose the opening
        # words and shift phrases onto the wrong side of a video edit.
        out = Path(tmp) / 'timed'
        _run('whisper-cli.exe', '-m', 'ggml-small-q5_1.bin', '-l', 'auto', '-ml', '48',
             '-t', '4', '-ojf', '-of', out, '-f', wav, timeout=max(150, int(seconds * 5)))
        # Byte tokens can individually split UTF-8. Reject broken full phrases.
        payload = json.loads(out.with_suffix('.json').read_text('utf8', errors='replace'))
        return parse(payload, seconds, regions)


def _service(source, seconds):
    import models
    rows = []
    with tempfile.TemporaryDirectory(prefix='jp-transcript-') as tmp:
        for i in range(0, int(seconds+.99999), 6):
            span = min(6, seconds-i)
            if span < .05:
                break
            wav = Path(tmp) / f'{i}.wav'
            clips.run('ffmpeg','-v','error','-ss',str(i),'-i',str(source),'-t',str(span),
                      '-ac','1','-ar','16000',str(wav))
            text = ' '.join(models.transcript(wav).split())
            if text and text not in ('未配置转写','无音轨') and not _BAD.search(text):
                rows.append(dict(起点=i, 终点=i+span, 文本=text[:300]))
    if rows:
        return result('已转写', '按原片时间分窗转写，请核实语句边界和专有名词。', rows, source='已授权转写服务')
    return result('待核实', '转写服务没有返回可靠话术。', source='已授权转写服务')


def recognize(source, meta, digest, use_service=False):
    if not meta.get('audio'):
        return result('无音轨', '原片没有音频流。', source='FFprobe')
    if use_service:
        try:
            transcript = _service(source, meta['seconds'])
            if transcript['片段']:
                return transcript
        except (OSError, TypeError, AttributeError, KeyError, ValueError, subprocess.SubprocessError):
            pass
    # Hold successful offline results in memory only. Failed calls remain retryable.
    with _GATE:
        key = (str(ENGINE), digest)
        if key not in _CACHE:
            try:
                transcript = _offline(source, meta['seconds'])
            except FileNotFoundError:
                return result('转写失败', '缺少本机语音组件，请检查安装包或配置转写服务。')
            except subprocess.TimeoutExpired:
                return result('转写失败', '原片转写超时，可重新识别。')
            except (ValueError, OSError, TypeError, KeyError, AttributeError, subprocess.SubprocessError):
                return result('转写失败', '原片音频解码或本机转写失败，请检查原片和语音组件后重试。')
            if transcript['状态'] not in ('已转写', '未检出语音'):
                return transcript
            _CACHE[key] = transcript
            if len(_CACHE) > 32:
                _CACHE.popitem(last=False)
        _CACHE.move_to_end(key)
        value = deepcopy(_CACHE[key])
    if use_service:
        value['说明'] = '已授权服务未返回有效话术，已改用本机转写。' + value['说明']
    return value
