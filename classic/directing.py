"""Choose a treatment from measured rhythm, reviewed shots and reference roles.

The sampling pass observes pixel changes and sound level only. It cannot label
gestures, camera moves, people or speech. Those require a reviewed shot list.
"""
from collections import Counter
import math
import re
import subprocess

from PIL import Image, ImageChops, ImageStat
import clips
import materials
import narration


def _mean(im):
    return ImageStat.Stat(im).mean[0]


def _drift(prev, curr):
    # Only accept a displacement if it explains substantially more of the
    # central field than zero shift. Never interpret this as camera movement.
    base = prev.crop((2, 2, 46, 78))
    def error(x, y):
        patch = curr.crop((2+x, 2+y, 46+x, 78+y))
        return _mean(ImageChops.difference(base, patch))
    original = error(0, 0)
    if original < 3:
        return ''
    best, direction = min((error(x, y), direction) for x, y, direction in
                          [(1, 0, '右'), (-1, 0, '左'), (0, 1, '下'), (0, -1, '上')])
    return direction if best < original * .67 else ''


def measure(file, meta):
    rate = min(8, 2400/meta['seconds'])
    raw = clips.run('ffmpeg', '-v', 'error', '-i', str(file), '-an', '-vf',
                    f'fps={rate},scale=48:80,format=gray', '-f', 'rawvideo', '-')
    signals = []
    prev = None
    size = 48*80
    for n in range(len(raw)//size):
        curr = Image.frombytes('L', (48, 80), raw[n*size:(n+1)*size])
        if prev is not None:
            delta = ImageChops.difference(prev, curr)
            bands = [_mean(delta.crop((0, y, 48, y+26))) for y in (0, 27, 54)]
            signals.append((n/rate, _mean(delta), bands, _drift(prev, curr), _mean(curr)))
        prev = curr
    peak = None
    if meta.get('audio'):
        audio = subprocess.run(['ffmpeg', '-hide_banner', '-nostats', '-i', str(file),
                                '-map', '0:a:0', '-af', 'volumedetect', '-f', 'null', '-'],
                               capture_output=True, timeout=180, creationflags=0x08000000, check=True)
        match = re.search(rb'max_volume:\s*(-?[0-9.]+) dB', audio.stderr)
        if match:
            peak = float(match[1])
    return signals, rate, peak


def rhythm(signals, a, b):
    samples = [s for s in signals if a < s[0] < b]
    if not samples:
        return {}
    strongest = max(samples, key=lambda x:x[1])
    zones = [sum(s[2][i] for s in samples) for i in range(3)]
    mean = sum(s[1] for s in samples)/len(samples)
    zone = ('上部', '中部', '下部')[zones.index(max(zones))] if mean > 2 and max(zones) > .46*sum(zones) else ''
    drift = Counter(s[3] for s in samples if s[3]).most_common(1)
    direction = drift[0][0] if drift and drift[0][1] >= max(2, len(samples)*.4) else ''
    light = sum(s[4] for s in samples)/len(samples)
    return dict(均差=round(mean, 2), 峰值秒=round(strongest[0], 4) if strongest[1] > 3 else None,
                变化区=zone, 位移=direction, 亮度=round(light, 2))


def _spans(signals, cuts, start, end):
    # Prefer the strongest well-separated edit candidates, not just the
    # earliest few. A beat inside an uncut take never orders a new cut.
    cap = min(7, max(1, math.ceil((end-start)/1.2)))
    peaks = sorted(((s[1], s[0]) for s in signals if start < s[0] < end), reverse=True)
    candidates = [t for t in cuts if start < t < end]
    points = [start, end]
    for c in sorted(candidates, key=lambda t:max((v for v, x in peaks if abs(t-x)<.23), default=0), reverse=True):
        if len(points) > cap:
            break
        if min(abs(c-e) for e in points) >= .55:
            points.append(c)
    while len(points) <= cap:
        points.sort()
        a, b = max(zip(points, points[1:]), key=lambda pair:pair[1]-pair[0])
        if b-a < 3.2:
            break
        middle = (a+b)/2
        split = next((x for v, x in peaks if v>3 and abs(x-middle) < (b-a)*.23), middle)
        points.append(round(split, 4))
    points.sort()
    return [dict(起点=a, 终点=b, **rhythm(signals, a, b)) for a, b in zip(points, points[1:])]


def _features(prod):
    # Only take short positive appearance details from the product's own
    # description. Instructions and exclusions stay intact in 商品结构.
    head = re.split(r'[。；;\n]', prod.get('rule') or '')[0]
    return [x.strip() for x in re.split('[、，,]', head) if 1 < len(x.strip()) <= 16 and
            not re.search('禁止|不|勿|避免|忽略|先|再|仅|未|无|效果|功效|宣称|改善|治疗|[0-9]%|参考', x)]


def _roles(items):
    grouped = {}
    for n, item in enumerate(items[2:], 3):
        grouped.setdefault(item['role'], []).append(f'参考{n}')
    def refs(role):
        return '、'.join(grouped.get(role, []))
    person, scene = refs('人物图'), refs('场景图')
    cast = f'有出镜时依{person}统一成年人物与衣着' if person else '有人时采用原创成年人物并固定衣着'
    room = f'{scene}只取空间和光向' if scene else '沿用首帧空间关系与光向'
    detail = refs('商品图')
    return cast+'，'+room+'。'+(f'{detail}仅补足参考1可兼容细节。' if detail else '')


def _handling(features):
    # Direction for *visible* parts of the user's SKU. These cues are
    # conditional and never used to infer what happens in the source video.
    cues = (
        ('肩带', '肩带出现时保留肩线转折，带边贴合，别切入皮肤'),
        ('交叉编织背片', '交叉处清楚区分上下层，若有转身，交点随背部移动'),
        ('腰带', '腰带若受力，变化沿着带身传递，收紧时不改变人体轮廓'),
        ('中央圆孔', '借孔内阴影交代深度，侧面可见时保留边缘厚度'),
        ('两侧隆起', '保留两侧高低起伏，受力时远侧轮廓保持稳定'),
        ('手柄', '若有握持，拇指与其余手指分处手柄两侧，握点随手同步'),
        ('集尘仓', '用窄亮边交代仓体外缘，禁止凭空增加内容物'),
        ('底板', '保留底板与背景的间隙，不让轮廓融进衣物'),
        ('露趾', '脚口边缘沿脚背贴合，运动中保持脚趾和织物分离'),
        ('挂孔', '借透出的背景辨认挂孔，边缘保持连续'),
        ('腰边', '腰边若随身体转动，纹理和色块一起转，不在皮肤表面滑移'),
    )
    details = '、'.join(features)
    return [cue+'。' for feature, cue in cues if feature in details]


def _concept(index, features):
    detail = features[0] if features else '商品外轮廓'
    finish = features[-1] if len(features)>1 else '商品与周围的比例'
    return (
        f'视线接力｜第一次露出就让{detail}清晰，用动作方向引向{finish}，收在完整轮廓上。',
        f'留白见细节｜开头保留动作前的蓄势，最快处跟住主体，利用自然停顿读清{detail}，结尾放松构图。',
        f'首尾呼应｜让{detail}成为视觉锚点，借已有的遮挡或位移交代空间，最后一次可见时呼应开场。',
        f'由整体到触点｜先交代商品和环境的尺度，让视线随原动作靠近{finish}，以受力解除或动作落定收束。'
    )[index]


def _accent(window, beats, plan, features, index):
    """Pair an observed change with a quiet interval on the same reference clip."""
    offset, start, end = window
    key = max(beats, key=lambda b:b.get('均差', 0))
    peak = key.get('峰值秒')
    focus = features[(index+1)%len(features)] if features else '商品轮廓'
    if not peak:
        return f'不靠快切制造变化。{focus}入画时，从接触阴影交代尺度。'
    shot = next((s for s in plan['镜头'] if s['起点'] <= peak < s['终点']), None)
    at = f'参考2片内{peak-offset:.3f}s'
    if shot and plan['来源'] != '技术检测':
        at += '（'+shot['编号']+'）'
    side = key.get('变化区')
    drift = key.get('位移')
    space = '给画面'+side+'留出活动空间' if side else '守住取景边界'
    if drift:
        space = '沿画面向'+drift+'的位移留出余量'
    direction = ('顺势转移视线', '把速度反差留给动作本身', '让落点呼应起幅', '让重心转移交代前后距离')[index]
    highlight = f'{at}变化最集中，{space}，{direction}。'
    quiet = min(beats, key=lambda b:b.get('均差', 0))
    if quiet is key or quiet.get('均差', 0) > key['均差']*.78:
        return highlight+f'{focus}若入画，运动中也要辨清边缘。'
    mark = f"片内{quiet['起点']-offset:.2f}–{quiet['终点']-offset:.2f}s"
    detail = mark+f'相对平稳，若能看见{focus}，借这一拍看清纹理。'
    return detail+highlight if quiet['终点']<=peak else highlight+detail


def describe(file, meta, plan, prod, items, previous):
    signals, rate, peak = measure(file, meta)
    beats = [_spans(signals, plan.get('切点', []), a, b) for _, a, b in plan['分段']]
    first = rhythm(signals, 0, min(meta['seconds'], 1.5))
    total = rhythm(signals, 0, meta['seconds'])
    initial = 0 if first.get('均差', 0) > total.get('均差', 0) else 1
    if len(plan.get('切点', [])) >= meta['seconds']*.6:
        initial = 2
    index = (previous+1)%4 if isinstance(previous, int) else initial
    features = _features(prod)
    accents = [_accent(window, group, plan, features, index) for window, group in zip(plan['分段'], beats)]
    silent = not meta.get('audio') or (peak is not None and peak <= -70)
    reviewed = plan['来源'] != '技术检测'
    speech = plan.get('语音识别', {})
    voiced = False
    if silent:
        reason = '没有音轨' if not meta.get('audio') else f'音轨峰值 {peak:g} dB，按静音处理'
        plan.update(允许口播=False, 声音设计='全片静音。')
        for shot in plan['镜头']:
            shot.update(日语='无', 拟音='静音')
    elif reviewed and plan.get('允许口播') is True and any(s['日语'] != '无' for s in plan['镜头']):
        reason = '逐镜资料支持讲解，短句落在对应动作上'
        voiced = True
    else:
        groups = beats if not reviewed else [
            [s for s in plan['镜头'] if a <= s['起点'] < b] for _, a, b in plan['分段']]
        matches = narration.assign(plan, groups, prod)
        plan['话术对应'] = matches
        voiced = bool(matches)
        if voiced:
            reason = f"根据{speech['来源']}的原声时间轴改写 {len(matches)} 句日语，未沿用竞品价格和功效承诺。"
            plan['声音设计'] = narration.SOUND
        else:
            reason = speech.get('说明') or '逐镜资料未给出可使用的日语讲解，请核对原声。'
            if speech.get('片段'):
                reason += ' 尚未确认可用的商品说明，未自动编造台词。'
            plan['声音设计'] = '仅保留同步动作与环境声。'
    plan['允许口播'] = voiced
    uncertain = speech.get('状态') in ('待核实', '转写失败', '已转写') or (not reviewed and not speech)
    return dict(版本='节奏导演 1', 构想=_concept(index, features), 索引=index,
                口播='全片静音' if silent else '按镜日语' if voiced else '口播待核实' if uncertain else '无口播',
                依据=reason, 取样频率=round(rate, 3), 音轨峰值=peak, 节奏=beats,
                角色=_roles(items), 细节=features, 拍法=_handling(features), 重拍=accents)


def note(d, k, count, first, last, emphasis=False):
    focus = d['细节']
    motif = focus[(k+d['索引'])%len(focus)] if focus else '商品边缘'
    if first and last:
        return '起势、接触和落点一气呵成，留出看清商品的瞬间。'
    if first:
        return ('直接从动作起势入画，保留进入方向。', '从动作前的停顿起拍，让主体先被看清。',
                '记住商品初次出现的位置和大小。', '先交代主体尺度，再让视线落在商品上。')[d['索引']]
    if last:
        return ('收势时别裁掉商品边缘。', '借落点留半拍，不添摆拍。', '末次露出照应初次构图。',
                '动作落稳再停，保留真实重量感。')[d['索引']]
    if k == count-1:
        return '记住动作方向和主体位置，供下一段接续。'
    if k == 0:
        return '从本段起点继续动作，不重演起势。'
    cues = d.get('拍法', [])
    if cues and k <= len(cues):
        return cues[k-1]
    if emphasis or k == count//2:
        return f'{motif}可见时优先保留边缘与层次，禁止替换结构。'
    return ('顺着上一拍的动势接，不改变运动轴。','保留遮挡先后，避免接触点滑动。',
            '沿原速度完成动作，别用变焦制造节奏。','视线随动作落点移动，避免光向跳变。')[(d['索引']+k)%4]


def _beat_action(d, beat, k, count, first, last):
    focus = d['细节']
    motif = focus[min(len(focus)-1, int(k*len(focus)/count))] if focus else '外轮廓'
    if first:
        action = '从原起始位置进入，第一次出现商品时交代它与周围的比例'
    elif last:
        action = '顺原片收势，保留惯性和停顿，不补指向镜头的促销动作'
    elif beat.get('均差', 0) < 3:
        action = '让商品停留在原位置，保留细小位移与光影，不额外摆动'
    else:
        action = ('保留进入与离开画面的先后，商品随接触点运动',
                  '依原轨迹交代前后层次，遇遮挡时维持商品轮廓连续',
                  '沿用原速度变化和重心转移，动作到位后自然减速',
                  '保留原停顿与转折方向，接触时让支撑位置稳定')[(k+d['索引'])%4]
    if first or last or not d.get('拍法'):
        return action+f'。若露出{motif}，按参考1还原。'
    return action+'。'


def _environment(beat, k):
    light = beat.get('亮度', 128)
    zone = beat.get('变化区')
    if zone:
        return f'留足画面{zone}的活动空间，固定背景透视。'
    if light < 80:
        return '暗部留层次，商品轮廓与背景分开。'
    if light > 180:
        return '压住高光，浅色边缘仍能看清。'
    return ('建立主光方向，保留接触阴影。', '沿前一拍光向，避免自动曝光跳动。',
            '亮暗交界处保留实物纹理。', '背景保持安静，光线只随真实位移变化。')[k%4]


def reference_parts(plan, prod, items):
    d = plan.get('导演')
    if not d:
        # Legacy drafts can be previewed without decoding any new media.
        features = _features(prod)
        d = dict(索引=0, 构想=_concept(0, features), 细节=features, 角色=_roles(items), 拍法=_handling(features),
                 口播='无口播' if plan.get('元数据', {}).get('audio') else '全片静音',
                 节奏=[_spans([], plan.get('切点', []), a, b) for _, a, b in plan['分段']])
    parts = []
    for i, (offset, a, b) in enumerate(plan['分段']):
        beats = d['节奏'][i]
        silent = d['口播'] == '全片静音'
        spoken = any(beat.get('日语','无') != '无' for beat in beats) and not silent
        lines = [f"{prod['name']}｜日本 TikTok Shop · 影像脚本 {chr(65+i)}段",
                 f"【任务】9:16手机实拍，取原片{a:.4f}–{b:.4f}s。按参考2的姿态、机位与节奏重演。下列节拍不强制切镜，原片未出现的动作不添加。",
                 '【导演构想】'+d['构想']+(d['重拍'][i] if d.get('重拍') else ''),
                 '【商品结构】'+(prod.get('rule') or '以参考1为准。')+'只演示商品资料支持的用法，冲突处保留构图并停止操作。',
                 '【人物与环境】'+d['角色']+'原片无人则不加人。',
                 '【声音设计】'+('全片静音。' if silent else narration.SOUND if spoken else '仅给可见接触配轻拟音，间隙留环境底声，不复用原声。')]
        if i:
            lines.append('承接上一段末帧中的动作、光线和人物位置。')
        strongest = max(beats, key=lambda beat:beat.get('均差', 0))
        for k, beat in enumerate(beats):
            l, h = beat['起点'], beat['终点']
            first = i == 0 and k == 0
            last = i == len(plan['分段'])-1 and k == len(beats)-1
            direction = beat.get('位移')
            peak = beat.get('峰值秒')
            framing = f'保留向{direction}的画面位移' if direction else (
                '按原景别确定主体占幅与视线高度', '沿参考轨迹运动，原机位固定时不推镜',
                '跟随原取景边界，保留景深关系', '维持原运动轴，过渡顺着主体的位移')[k%4]
            if peak is not None and (beat is strongest or l+.18 < peak < h-.18):
                framing += f'，对齐片内{peak-offset:.3f}s的动作节奏'
            sound = '静音' if silent else '随可见接触起落，脱离即收。' if beat is strongest else (
                '轻环境底声。', '动作间留白。', '若有摩擦，轻声贴近动作。', '保持同一空间的底声。')[k%4]
            lines.extend([f'{l-a:.4f}–{h-a:.4f}秒',
                          f'镜头：参考2片内{l-offset:.4f}–{h-offset:.4f}s，{framing}。',
                          '表现：'+_beat_action(d, beat, k, len(beats), first, last),
                          '口播：'+('无' if silent else beat.get('日语','无')), '环境：'+_environment(beat, k),
                          '声音：'+('日语旁白贴合动作，保留环境底声。' if spoken and beat.get('日语','无')!='无' else sound),
                          '要求：'+note(d, k, len(beats), first, last, beat is strongest)])
        parts.append(materials.bind('\n'.join(lines), items).replace('【任务】', '【任务目标】'))
    return parts
