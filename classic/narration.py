"""Ground short Japanese voice directions in timed speech, independently of visual shot labels."""
import re
import unicodedata

SOUND = '自然日语旁白，按分镜顺序说标出的台词，留出原片停顿。不要模仿原声，不加字幕。'
# Only intents and product terms, never the competitor's copy, enter the local
# rewrite. Long/short realizations share a meaning and fit different shot spans.
CUES = (
    (r'待って|ちょっと見|ちょっと聞|wait a|hold on|看这里|等一下', '开场招呼', 'ねえ、ちょっと待って。', 'ここ見て。'),
    (r'両(方|側).*(引|サイド)|左右.*引|both sides|两侧.*拉', '两侧调节', '左右を一緒に引くよ。', '左右一緒に。'),
    (r'(サイド|ベルト|ひも|ストラップ).*(引|締)|pull.*strap|引っ張|拉紧', '拉动', '横のベルトを引いて。', '横を引いて。'),
    (r'装着|身に[つ付]け|つけ方|付け方|着け方|put it on|穿戴|佩戴', '穿戴', 'つけ方はこんな感じ。', 'つけ方はね、'),
    (r'シャツ|上着|羽織|はお[るれっ]|under.*shirt|外套|衬衫', '外搭', '上に一枚重ねると？', '上に一枚。'),
    (r'後ろ姿|背中|back view|背面', '背面展示', '後ろはこんな感じ。', '後ろも。'),
    (r'横から|横向き|side view|侧面', '侧面展示', '横からも見てね。', '横から。'),
    (r'使い方|使ってみ|使ってい|使うとき|how to use|怎么用|用法', '用法', '使い方はこう。', 'こう使うよ。'),
    (r'取り付け|取りつけ|取り付ける|set it up|安装', '安装', 'ここに取り付けて。', 'ここにつけるよ。'),
    (r'外し|外す|取り外|take it off|取下', '取下', '外すときはこう。', 'こう外すよ。'),
    (r'ボタン|スイッチ|press the button|按键', '按键', 'このボタンに注目。', 'このボタン。'),
    (r'折りたた|折り畳|fold it|折叠', '折叠', 'こうやってたたむよ。', 'たたむとね、'),
    (r'収納|しまえ|片付け|收纳|store it', '收纳', 'しまうときはこう。', '収納はね、'),
    (r'洗[ういえっ]|水洗い|wash|清洗', '清洗', '洗い方も確認してね。', '洗い方も。'),
    (r'セット内容|付属品|同梱|付いてくる|comes with|配件', '配件', '何が入ってるかな？', '中身は？'),
    (r'向き|向け[てま]|方向|which way', '方向', '向きはこうだよ。', 'この向き。'),
    (r'取り出|出してみ|take out|取出', '取出', '取り出してみるね。', '出すとね、'),
    (r'片手|one hand|单手', '手持', '手に持つとこのくらい。', '手に取ると？'),
    (r'開け[てまる]|開くと|open it|打开', '打开', '開けてみるね。', '開けるよ。'),
    (r'手触り|触って|さわって|触り心地|texture|手感', '触感', 'この手触りに注目。', 'この質感。'),
    (r'サイズ|大きさ|どれくらい|how big|尺寸|大小', '尺寸', 'サイズ感はこんな感じ。', 'この大きさ。'),
    (r'高さ|height of|高度', '高度', '高さはこのくらい。', 'この高さ。'),
    (r'厚み|厚さ|thickness|厚度', '厚度', '横から厚みも見てね。', 'この厚み。'),
    (r'中央|真ん中|in the middle|中间', '中心结构', '真ん中に注目してね。', '真ん中を見て。'),
    (r'履く|履いて|履き方|穿上', '穿着', '履くとこんな感じ。', '履いてみるね。'),
    (r'たたんで|コンパクト|持ち運び|持ち歩|携带|carry it', '携带', '持ち歩くときはどう？', '持ち歩くなら？'),
    (r'使い終わ|使った後|使用後|after use|用完', '用后', '使った後はこう。', '使った後は？'),
    (r'ダスト(ケース|ボックス)|集じん|集塵|集尘', '集尘', 'ゴミが集まるのはここ。', 'ここに集まるよ。'),
    (r'スチーム|蒸気|steam|蒸汽', '蒸汽', 'スチームにも注目。', 'スチームは？'),
    (r'見つから|どこに置いた|なくしがち|找不到', '寻找', 'どこに置いたっけ？', 'どこだっけ？'),
    (r'色味|カラー|色違い|色は|colors?|颜色', '颜色', '実物の色はこんな感じ。', 'この色味。'),
    (r'寝[こコ]ぜ|猫背|姿勢|立ち姿|posture|体态', '姿态', '立ったときの見え方は？', '立つと？'),
    (r'見比べ|比べ[てる]|違[いうっ]|変わる|difference|变化|对比', '对照', '見比べてどうかな？', 'どうかな？'),
    (r'チェックして|商品ページ|リンク|カート|詳しく|ゲット|詳細|shop now|check.*out|详情|链接|购物车', '引导查看', '気になったら詳細を見てね。', '詳細も見てね。'),
)
PROMO = re.compile(r'円|[%％]|セール|最安|限定|今だけ|割引|治[る療]|完治|絶対|保証|改善|痩|ナンバー|[一1]位|ランキング|即効|無料|半額|discount|sale|价格|促销|治疗')
CONTEXT = re.compile(r'ベルト|姿勢|装着|シャツ|サイド|引っ張|商品|使い|つけ方|購入|買え|価格|セール|カート|サイズ|取り付け|スイッチ|ボタン|収納|[0-9]円|リンク|詳細|チェックして|着け|実物|使って|素材|便利|おすすめ|こちらの|この[ァ-ヶ]{2}|product|strap|shirt|size|use it|shop|link|wear|产品|商品|穿戴|使用|收纳|按键|购买', re.I)
BELT = re.compile('ベルト|バックル|ストラップ|コルセット|腰带|肩带|背带|矫姿|护腰|束腰|绑带|背背佳')
HUMAN = re.compile(r'歌詞だけ|歌声のみ|純音楽|纯音乐|仅有歌词|仅有音乐|仅有背景音乐|仅背景音乐|无商品讲解|没有商品解说')
ITEMS = (
    ('枕|まくら|ピロー', '枕|まくら|ピロー|pillow', '枕'),
    ('袜|ソックス|靴下', '靴下|ソックス|socks|袜子', '靴下'),
    ('打底裤|压力裤|レギンス', 'レギンス|スパッツ|leggings|打底裤', 'レギンス'),
    ('熨|挂烫|スチーマー', 'スチーマー|衣類スチーム|garment steamer|挂烫机', 'スチーマー'),
    ('除螨|クリーナー|吸尘', 'クリーナー|掃除機|vacuum|吸尘器', 'クリーナー'),
    ('追踪|防丢|タグ', 'スマートタグ|紛失防止タグ|smart tag|防丢器', 'タグ'),
)
DETAIL = re.compile(r'ファスナー|ストラップ|ポケット|取り外|取り出|洗い方|付属品|チャック|取っ手|パーツ|ハンドル|キャップ|カバー|蓋を|ふたを|フタを|スチーム|厚み|履き方|使った後|持ち運び|ダストボックス')
NEGATIVE = re.compile(r'ないで|てはいけ|しない|らない|ません|ダメ|禁止|注意|危険|ずに|なく|不要|never|do not|don.t', re.I)


def _item(text, product):
    for category, spoken, noun in ITEMS:
        if re.search(category, product) and re.search(spoken, text, re.I):
            return noun


def _intents(text, product):
    text = unicodedata.normalize('NFKC', text).lower()
    belt = BELT.search(product)
    # Recognize the product separately from surrounding rankings/prices.
    if belt and re.search('姿勢.{0,5}ベルト|姿勢サポーター|posture corrector|矫姿带', text):
        yield '商品登场', 'この姿勢サポーター。', 'このベルト。'
    item = _item(text, product)
    if item and not NEGATIVE.search(text):
        yield '商品登场', '見て、この'+item+'。', 'この'+item+'。'
    if NEGATIVE.search(text):
        return
    if 'シャツ' in text or 'shirt' in text:
        yield '外搭', 'シャツを重ねるとこんな感じ。', 'シャツを重ねると？'
    if not PROMO.search(text):
        # Preserve the actual object of the spoken action, e.g. a zipper,
        # instead of substituting a generic line for every product.
        noun = r'(ファスナー|ストラップ|フタ|ふた|蓋|ケース|ポケット|取っ手|カバー|ハンドル|ボタン|ベルト|キャップ|ブラシ|スイッチ|パーツ|タグ|コード|チャック)'
        actions = {'開け':'開けて','閉め':'閉めて','外':'外して','持':'持って',
                   '押':'押して','入れ':'入れて','回':'回して','引':'引いて','出':'出して'}
        match = re.search(noun + r'を(?:そっと|軽く|ゆっくり)?(開け|閉め|外|持|押|入れ|回|引|出)', text)
        if match and not re.search('ない|ません|ダメ|禁止|注意|危険|ずに|なく|サイド|横', text):
            obj, action = match.groups()
            yield obj+action, obj+'を'+actions[action]+'ね。', obj+'を'+actions[action]+'。'
        feature = re.search(noun + r'(?:が|も|の|は)', text)
        if feature and not re.search('ない|なし|無い|ません',text):
            obj = feature[1]
            yield obj, 'この'+obj+'に注目。', obj+'を見て。'
    for pattern, intent, long, short in CUES:
        if not re.search(pattern, text, re.I):
            continue
        if intent == '姿态' and not belt:
            continue
        if intent in ('拉动','两侧调节','安装','打开','折叠','取下','取出') and re.search('ない|ません|ダメ|禁止|注意|危険|ずに|なく|不要|never|do not',text):
            continue
        if intent == '拉动' and (not belt or not re.search('サイド|横|side|侧', text)):
            long, short = 'ここを引いてみて。', '引いてみて。'
        yield intent, long, short
    # An unsupported offer can motivate a neutral invitation only, never a price.
    if re.search(r'セール|期間限定|割引|リンク|discount|促销', text):
        yield '引导查看', '気になったら詳細を見てね。', '詳細も見てね。'


def assign(plan, groups, prod):
    """Each ASR cue is assigned at most once on the original, non-overlapping timeline."""
    evidence = plan.get('语音识别', {})
    rows = evidence.get('片段', [])
    if not rows or HUMAN.search(plan.get('音频', '')):
        return []
    body = ' '.join(row['文本'] for row in rows)
    product = ' '.join(str(prod.get(k) or '') for k in ('name','rule','selling','kw'))
    keywords = (prod.get('kw') or '').split('、')
    if not (CONTEXT.search(body) or DETAIL.search(body) or _item(body, product)
            or any(len(w) >= 3 and w in body for w in keywords)):
        return []
    used = set()
    result = []
    for index, (_, start, end) in enumerate(plan['分段']):
        shots = groups[index]
        for row in rows:
            a, b = row['起点'], row['终点']
            # Assign by greatest overlap at an A/B seam. Never use the upload
            # window's start as the boundary; adjacent upload windows overlap.
            owner = max(range(len(plan['分段'])), key=lambda i:
                        min(b, plan['分段'][i][2]) - max(a, plan['分段'][i][1]))
            if owner != index:
                continue
            options = []
            for j,shot in enumerate(shots):
                l,h = max(start,shot['起点']), min(end,shot['终点'])
                overlap = min(h,b)-max(l,a)
                if overlap <= .05 or h-l < .55 or shot.get('日语','无') != '无':
                    continue
                options.append((overlap, j, int((h-l)*8 + .001)))
            if not options:
                continue
            for intent, long, short in _intents(row['文本'], product):
                if intent in used:
                    continue
                if intent == '引导查看' and a < plan['时长'] * .6:
                    continue
                choice = next(((j,line) for _,j,limit in sorted(options,reverse=True)
                               for line in (long,short) if len(line) <= limit), None)
                if not choice:
                    continue
                j,line = choice
                shots[j]['日语'] = line
                used.add(intent)
                result.append(dict(段=chr(65+index), 镜=j+1, 起点=a, 终点=b, 意图=intent, 日语=line))
                break
    return result
