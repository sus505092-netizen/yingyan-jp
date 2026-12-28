"""Conservative local recognition for a saved, resized or re-encoded catalog photo.

Only the small RGB signatures live in memory. No inference from the upload name,
no face/scene references, and no outbound requests or changes to the library.
"""
import json
import os
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageChops, ImageOps, ImageStat
from terms import terms


VISUAL_LABELS = {
    '矫姿带': 'a posture corrector brace with shoulder straps',
    '蝴蝶枕': 'a butterfly shaped pillow with center depression',
    '除螨仪': 'a handheld mattress vacuum cleaner',
    '压力袜': 'knee high compression socks',
    '挂烫机': 'a handheld garment steamer',
    '追踪器': 'a keychain item tracker tag',
    '压力裤': 'tight compression leggings',
    '鼻毛修剪器': 'an electric nose hair trimmer',
    '电脑支架': 'a laptop stand',
    '电热毯': 'an electric heated blanket with controller',
    '卡片式防丢器': 'a flat card shaped wallet tracker',
    '纽扣式防丢器': 'a small round coin shaped tracker tag',
    '氛围灯': 'decorative ambient mood lighting',
    '护颈枕': 'a neck support pillow',
    '护腰带': 'a wide waist support belt',
    '空气炸锅': 'a countertop air fryer',
    '出风口香薰夹': 'a car air vent fragrance clip',
    '收纳篓': 'a storage basket',
    '拖鞋': 'a pair of slippers',
    '袜子': 'a pair of ankle socks',
    '车载飞机摆件': 'a miniature airplane car dashboard ornament',
    '音箱': 'a portable audio speaker',
    '云朵枕': 'a fluffy cloud shaped pillow',
    '水杯': 'a drinking cup or mug',
    '牙刷': 'a toothbrush with bristles',
    '运动鞋': 'a pair of athletic sneakers',
    '双肩背包': 'a backpack with two shoulder straps',
    '头戴式耳机': 'over ear headphones',
    '雨伞': 'an umbrella with a handle',
    '平底锅': 'a frying pan with a handle',
    '充电器': 'a wall plug phone charger',
    '手机支架': 'a smartphone holder stand',
    '台灯': 'a desk lamp',
    '吹风机': 'a handheld hair dryer',
    '眼镜': 'a pair of eyeglasses',
    'T恤': 'a short sleeved tee shirt',
    '外套': 'a jacket with long sleeves',
    '连衣裙': 'a dress with a skirt',
    '口红': 'a lipstick in a tube',
    '面膜': 'a facial sheet mask',
    '菜刀': 'a kitchen knife',
    '锅铲': 'a cooking spatula',
    '砧板': 'a kitchen cutting board',
    '电热水壶': 'an electric water kettle',
    '手表': 'a wristwatch with a band',
    '手提包': 'a handbag with handles',
    '发梳': 'a hair brush or comb',
    '手机壳': 'a smartphone case with camera cutouts',
    '剪刀': 'a pair of scissors',
    '毛巾': 'a folded towel',
    '棒球帽': 'a baseball cap',
    '电饭煲': 'an electric rice cooker',
    '入耳式耳机': 'a pair of earbuds',
    '桌面风扇': 'a small desk fan',
    '化妆刷': 'a makeup brush',
}


# These are category-level descriptions, not SKU specifications. Keep unsupported
# quantities, finishes, certifications and performance claims out of the draft.
_CATEGORIES = {
    # 类目、可展示的特征、禁用表述、结构与用途、日语/英语/韩语检索词
    '矫姿带': ('穿戴配件', '通过肩带和背部连接处展示穿戴方式', '不承诺矫正骨骼或治疗疼痛',
            '按图核对肩带走向和固定位置，演示穿戴与整理。'),
    '蝴蝶枕': ('家居寝具', '蝶形轮廓，两侧与中央的枕面形状可对照展示', '不承诺改善睡眠或治疗颈椎疾病',
            '展示枕面起伏及平放姿态，尺寸、填充物和软硬度以实物为准。'),
    '除螨仪': ('清洁电器', '展示机身握持与床面清洁路径', '不承诺除螨率、杀菌效果或吸力数值',
            '展示底部清洁面与床铺接触的方式，工作模式按说明书核对。'),
    '压力袜': ('服饰袜类', '袜筒与脚部的衔接便于展示穿戴方式', '不承诺瘦腿、治疗或具体压力值',
            '核对袜口、脚跟和袜筒形状，演示穿戴与整理。'),
    '挂烫机': ('衣物护理', '手持操作，可展示衣物平整过程', '不承诺除菌率、升温速度或适用所有面料',
            '展示握柄、熨烫面与衣物的位置关系，使用方式依说明书确认。'),
    '追踪器': ('数码配件', '展示随身物品的标记和放置方式', '不宣称实时定位、覆盖距离或可跟踪他人',
            '用于本人随身物品查找，连接方式和兼容设备待核实。'),
    '压力裤': ('服饰裤装', '腰部到裤腿的版型适合整体展示', '不承诺瘦身、治疗或具体压力值',
            '展示腰口、裤腿轮廓与穿着状态，尺码按实物核对。'),
    '鼻毛修剪器': ('个人护理', '修剪头与手持部位可分开特写', '不承诺绝对安全、无痛或防水等级',
              '用于鼻毛日常修整，清洁与供电方式需核对说明书。', '鼻毛カッター', 'nose hair trimmer', '코털 제거기'),
    '电脑支架': ('电脑配件', '展示承托面与桌面之间的支撑结构', '不承诺承重数值、散热效果或缓解颈痛',
             '用于桌面承托电脑，按实物核对支点、可调范围及适配尺寸。', 'パソコンスタンド', 'laptop stand', '노트북 거치대'),
    '电热毯': ('家居寝具', '毯面可铺展，便于展示使用范围', '不承诺治疗效果、功耗或整夜使用安全',
            '按说明书确认铺设方向、温控方式与清洗条件。', '電気毛布', 'electric blanket', '전기담요'),
    '卡片式防丢器': ('数码配件', '卡片造型，可展示随身收纳方式', '不承诺实时定位、覆盖距离或续航',
               '用于本人随身物品查找，厚度、连接方式及兼容设备待核实。', 'カード型紛失防止タグ', 'wallet tracker card', '카드형 분실방지 태그'),
    '纽扣式防丢器': ('数码配件', '纽扣造型，可展示物品标记方式', '不承诺实时定位、覆盖距离或续航',
               '用于本人随身物品查找，固定方式和兼容设备待核实。', '丸型紛失防止タグ', 'round item tracker', '원형 분실방지 태그'),
    '氛围灯': ('家居照明', '展示灯具外形与环境光线的搭配', '不承诺护眼或改善睡眠',
            '用于环境装饰，供电方式、亮度和可调颜色需核实。', '間接照明', 'ambient light', '무드등'),
    '护颈枕': ('家居寝具', '展示头颈接触区域的轮廓', '不承诺治疗颈痛或改善睡眠',
            '用于头颈部承托，使用方向、枕高和填充物按实物核对。', 'ネックピロー', 'neck pillow', '목베개'),
    '护腰带': ('穿戴配件', '围绕腰部展示包覆区域与固定方式', '不承诺治疗腰痛、瘦腰或矫正骨骼',
            '用于腰部穿戴，核实固定位置、尺码及松紧调节方式。', '腰サポーター', 'waist support belt', '허리 보호대'),
    '空气炸锅': ('厨房电器', '展示烹饪容器和机身的配合方式', '不承诺减脂比例、无油效果或烹饪时间',
             '用于热风烹饪，核对容器容量、温度和操作说明。', 'ノンフライヤー', 'air fryer', '에어프라이어'),
    '出风口香薰夹': ('车内用品', '夹持式造型，便于展示安装位置', '不承诺净化空气、除菌率或留香时间',
              '用于车内香氛装饰，核实夹具、香片及出风口适配方式。', 'エアコン用芳香剤', 'car vent air freshener', '송풍구 방향제'),
    '收纳篓': ('家居收纳', '开口与篓身可展示物品归置过程', '不承诺容量、承重或防水性',
            '用于分类放置物品，尺寸、材质与提拿方式按实物核对。', '収納バスケット', 'storage basket', '수납바구니'),
    '拖鞋': ('鞋履', '展示鞋面轮廓和脚部穿入方式', '不承诺绝对防滑、抗菌或矫形',
           '核对鞋底、鞋面与脚部接触区域，展示日常穿脱。', 'スリッパ', 'slippers', '슬리퍼'),
    '袜子': ('服饰袜类', '展示袜口和脚部的穿着细节', '不承诺除臭、抗菌或瘦腿',
           '展示袜身轮廓和穿戴方式，纤维成分、尺码待核实。', '靴下', 'socks', '양말'),
    '车载飞机摆件': ('车内用品', '飞机外形，适合近景展示机翼和底座', '不承诺旋转速度、供电性能或适配所有车型',
              '用于车内装饰，核实底座固定方式，摆放不得遮挡视线。', '飛行機型カーアクセサリー', 'airplane dashboard ornament', '비행기 차량 장식'),
    '音箱': ('影音设备', '机身轮廓与操控位置可近距离展示', '不承诺音质等级、续航或助眠效果',
           '用于音频播放，按实物核对连接方式、按键和供电接口。', 'スピーカー', 'speaker', '스피커'),
    '云朵枕': ('家居寝具', '展示云朵造型和枕面轮廓', '不承诺助眠或治疗颈痛',
            '展示枕面与侧边形状，核对枕高和填充材质。', '雲型枕', 'cloud pillow', '구름 베개'),
    '水杯': ('餐饮器具', '杯口与杯身轮廓，手持时的大小对照', '不宣称保温时长、耐热等级或材质认证',
           '用于盛放饮品，展示杯口、握持位置和杯底。容量、材质需核对。', 'コップ', 'drinking cup', '컵'),
    '牙刷': ('个人护理', '刷头轮廓和刷柄的握持方式', '不宣称美白、抗菌率或治疗牙龈问题',
           '用于日常口腔清洁，核对刷毛排列、软硬度和适用年龄。', '歯ブラシ', 'toothbrush', '칫솔'),
    '运动鞋': ('鞋履', '展示鞋头轮廓、鞋面与鞋底的搭配', '不承诺专业运动性能、防滑等级或增高幅度',
            '展示鞋口、后跟及穿着侧面，鞋码和适合的运动类型需核实。', 'スニーカー', 'sneakers', '운동화'),
    '双肩背包': ('箱包', '双肩背负方式和包身轮廓', '不承诺防水等级、容量或最大承重',
             '用于随身收纳，展示肩带位置、开口与物品放入方式。', 'リュックサック', 'backpack', '백팩'),
    '头戴式耳机': ('影音设备', '头梁与耳罩的佩戴方式', '不承诺降噪效果、音质等级或续航',
              '用于个人音频收听，核实连接方式、头梁调节及耳罩材质。', 'ヘッドホン', 'headphones', '헤드폰'),
    '雨伞': ('出行用品', '展开伞面的轮廓与握持细节', '不承诺抗风等级、防晒指数或绝对防漏',
           '用于日常遮雨，核对伞柄、伞骨结构及开合方式。', '雨傘', 'umbrella', '우산'),
    '平底锅': ('厨房用具', '平底锅面和锅柄的连接位置', '不承诺不粘、无涂层或适配所有炉具',
            '用于日常煎炒，展示锅底、锅沿与握柄，核对口径和炉具要求。', 'フライパン', 'frying pan', '프라이팬'),
    '充电器': ('数码配件', '插头与输出接口的位置关系', '不承诺快充功率、认证或适配所有设备',
            '用于设备供电，按铭牌确认输入输出、接口、插脚规格与兼容设备。', '充電器', 'wall charger', '충전기'),
    '手机支架': ('数码配件', '手机与支架接触位置便于特写', '不承诺任意角度固定、承重或全机型兼容',
             '用于支撑手机，核实固定方式、可调范围与适配尺寸。', 'スマホスタンド', 'phone stand', '휴대폰 거치대'),
    '台灯': ('家居照明', '灯头轮廓与桌面照射位置', '不宣称护眼、预防近视或无频闪',
           '用于桌面照明，展示灯头与支撑部位，亮度和供电方式以实物为准。', 'デスクライト', 'desk lamp', '책상 조명'),
    '吹风机': ('个人护理', '展示出风口与握柄的方向', '不承诺速干时间、养发效果或功率数值',
            '用于头发吹干，核对进出风口、操作方式、温度和风量设置。', 'ヘアドライヤー', 'hair dryer', '헤어드라이어'),
    '眼镜': ('穿戴配件', '镜框形状与上脸效果', '不宣称矫正度数、防蓝光或防紫外线等级',
           '展示镜框正侧面、鼻梁处和镜腿，镜片用途及规格待核实。', 'メガネ', 'eyeglasses', '안경'),
    'T恤': ('服饰上装', '领口、袖口与衣身线条', '不承诺面料成分、速干或抗菌效果',
           '用于日常穿搭，展示上身轮廓和下摆，核对尺码与洗护标签。', 'Tシャツ', 'T shirt', '티셔츠'),
    '外套': ('服饰上装', '衣身廓形与叠穿搭配', '不承诺保暖温度、防水或防风等级',
           '用于外层穿搭，展示领口、袖型和下摆，核对尺码及材质。', 'ジャケット', 'jacket', '재킷'),
    '连衣裙': ('服饰裙装', '上身至裙摆的整体线条', '不承诺显瘦幅度、面料成分或不透光',
            '展示领口、腰部和裙摆在走动时的状态，尺码与裙长待核实。', 'ワンピース', 'dress', '원피스'),
    '口红': ('美妆用品', '展示膏体和包装外观，可补充真实试色', '不承诺全天持妆、无刺激或治疗效果',
           '用于唇部上妆，核实色号和使用说明，显色以真实试色为准。', '口紅', 'lipstick', '립스틱'),
    '面膜': ('美妆用品', '展示膜布外形及展开方式', '不承诺祛斑、抗衰、治疗或即时效果',
           '用于面部护理，核对包装、膜布剪裁与使用说明，成分以标签为准。', 'シートマスク', 'sheet mask', '시트 마스크'),
    '菜刀': ('厨房用具', '刀身轮廓与握柄衔接细节', '不承诺永不生锈、耐用年限或绝对安全',
           '用于食材切配，核实刀型、刀刃长度和适用食材。', '包丁', 'kitchen knife', '주방칼'),
    '锅铲': ('厨房用具', '铲面形状和手柄长度可直观展示', '不宣称耐热温度或适合所有锅面',
           '用于翻动食材，核实铲头形状、材质和耐热要求。', 'フライ返し', 'cooking spatula', '뒤집개'),
    '砧板': ('厨房用具', '板面与边缘细节，便于展示备菜区域', '不承诺抗菌率、绝对防滑或不留刀痕',
           '用于食材切配，核对板面尺寸、材质和清洁方式。', 'まな板', 'cutting board', '도마'),
    '电热水壶': ('厨房电器', '展示壶嘴、壶身与提手位置', '不承诺烧水时间、保温时长或安全认证',
             '用于加热饮用水，核对容量、液位和操作说明。', '電気ケトル', 'electric kettle', '전기주전자'),
    '手表': ('穿戴配件', '表盘轮廓与表带佩戴效果', '不承诺防水深度、计时精度或健康监测效果',
           '用于腕部佩戴和查看时间，核对表盘尺寸、扣合方式和功能。', '腕時計', 'wristwatch', '손목시계'),
    '手提包': ('箱包', '提手造型与包身比例', '不宣称真皮材质、品牌归属或承重上限',
            '用于随身收纳，展示提拿和开合方式，核实内部结构。', 'ハンドバッグ', 'handbag', '핸드백'),
    '发梳': ('个人护理', '展示梳齿排列和梳理方向', '不承诺防脱、生发或治疗头皮问题',
           '用于整理头发，展示梳齿间距与握持位置，材质需核实。', 'ヘアブラシ', 'hair brush', '머리빗'),
    '手机壳': ('数码配件', '镜头开孔、边框和背面设计', '不承诺防摔高度、防水等级或全机型通用',
            '用于手机外部包覆，核对机型、开孔位置和按键区域。', 'スマホケース', 'phone case', '휴대폰 케이스'),
    '剪刀': ('日用工具', '双刃与指环的开合结构', '不承诺可剪所有材料或儿童使用绝对安全',
           '用于裁剪，核实刃部形状、握持方式及适用材料。', 'はさみ', 'scissors', '가위'),
    '毛巾': ('家居日用', '布面纹理和边缘收口', '不宣称吸水倍率、抗菌率或纤维成分',
           '用于擦拭，展示展开和折叠状态，尺寸及洗护方式待核实。', 'タオル', 'towel', '수건'),
    '棒球帽': ('穿戴配件', '帽冠与帽檐比例，展示正侧面造型', '不承诺防晒指数或适用所有头围',
            '用于日常佩戴，核对帽围、调节方式和面料。', 'キャップ', 'baseball cap', '볼캡'),
    '电饭煲': ('厨房电器', '展示锅盖与锅体的开合方式', '不承诺烹饪时间、营养保留或保温时长',
            '用于煮饭，核实内胆、容量和可用烹饪模式。', '炊飯器', 'rice cooker', '전기밥솥'),
    '入耳式耳机': ('影音设备', '耳机本体与入耳部位的外形', '不承诺主动降噪、音质等级或续航',
              '用于个人音频收听，核实连接方式、佩戴方向及配件清单。', 'イヤホン', 'earbuds', '이어폰'),
    '桌面风扇': ('生活电器', '展示桌面占用空间和送风方向', '不承诺静音、续航、风速或降温幅度',
             '用于桌面送风，核对支撑结构、调节方式与供电要求。', '卓上扇風機', 'desk fan', '탁상용 선풍기'),
    '化妆刷': ('美妆用品', '刷头形状、刷毛排列与握柄比例', '不承诺零刺激、不掉毛或特定毛料',
            '用于上妆，展示刷头轮廓与握持方式，核实适用部位及清洁要求。', 'メイクブラシ', 'makeup brush', '메이크업 브러시'),
}
_SEED = ('矫姿带', '蝴蝶枕', '除螨仪', '压力袜', '挂烫机', '追踪器', '压力裤')
_ALIASES = {
    '背背佳': '矫姿带', '姿势矫正带': '矫姿带', '鼻毛器': '鼻毛修剪器', '笔记本支架': '电脑支架',
    '定位卡片': '卡片式防丢器', '定位小纽扣': '纽扣式防丢器', '护腰': '护腰带',
    '内饰小转盘': '出风口香薰夹', '小飞机': '车载飞机摆件', '音响': '音箱',
    '背包': '双肩背包', '双肩包': '双肩背包', '吹风筒': '吹风机', '电吹风': '吹风机',
    'T恤衫': 'T恤', '炒铲': '锅铲', '菜板': '砧板', '梳子': '发梳',
}


def describe(name):
    """Draft only category-level details. Never infer a brand, model or measurement."""
    name = name.strip()
    name = _ALIASES.get(name, name)
    category, selling, prohibited, rule, *translations = _CATEGORIES.get(
        name, ('其他', '', '不得宣传未经证实的功能、参数或效果', ''))
    if name in _SEED:
        vocab = {lang: list(words) for lang, words in terms[_SEED.index(name) + 1].items()}
    else:
        vocab = dict(zip(('中文', '日语', '英语', '韩语'), [[name]] + [[word] for word in translations]))
    words = [name] + [w for lang in ('中文', '日语', '英语') for w in vocab.get(lang, [])[:2]]
    return dict(name=name, category=category, selling=selling, prohibited=prohibited, rule=rule,
                kw='、'.join(dict.fromkeys(words)), terms=vocab)


def _signature(image):
    # Compare both colour and spatial structure, not just luminance or aspect ratio.
    tiny = image.resize((40, 40), Image.Resampling.BILINEAR, reducing_gap=2.0)
    if max(ImageStat.Stat(tiny).stddev) < 4:
        return None   # A blank thumbnail is not an identifying photo.
    return image.width / image.height, tiny


def read_photo(path):
    try:
        with Image.open(path, formats=('PNG', 'JPEG', 'WEBP')) as image:
            if (image.width * image.height > 30_000_000 or max(image.size) > 16000
                    or getattr(image, 'is_animated', False)):
                return None
            ImageOps.exif_transpose(image, in_place=True)
            if image.has_transparency_data:
                rgba = image.convert('RGBA')
                image = Image.new('RGB', rgba.size, 'white')
                image.paste(rgba, mask=rgba.getchannel('A'))
            return image if image.mode == 'RGB' else image.convert('RGB')
    except (OSError, ValueError, SyntaxError, EOFError, OverflowError, Image.DecompressionBombError):
        return None


@lru_cache(maxsize=1024)
def _read(path, size, mtime):
    photo = read_photo(path)
    return _signature(photo) if photo is not None else None


def _similar(target, path):
    try:
        if path.is_symlink() or not path.is_file():
            return False
        st = path.stat()
        if st.st_size > 24 * 1024 * 1024:
            return False
        candidate = _read(path, st.st_size, st.st_mtime_ns)
    except OSError:
        return False
    if not candidate or abs(candidate[0] / target[0] - 1) > .008:
        return False
    difference = ImageChops.difference(target[1], candidate[1])
    if not difference.getbbox():
        return True
    stats = ImageStat.Stat(difference)
    return max(stats.mean) <= 1.6 and max(stats.rms) <= 3 and max(v for _, v in stats.extrema) <= 24


def library_files(root):
    """A category is the first directory under root. Do not follow directory links."""
    if not root:
        return
    root = Path(root)
    for folder, subdirs, files in os.walk(root):
        folder = Path(folder)
        subdirs[:] = [d for d in subdirs if not d.startswith('.') and not (folder/d).is_symlink()
                      and not (folder/d).is_junction()]
        if folder == root:
            continue
        label = folder.relative_to(root).parts[0]
        for f in files:
            if Path(f).suffix.lower() in ('.jpg', '.jpeg', '.png', '.webp'):
                yield folder/f, _ALIASES.get(label, label)


def _record(row):
    from app import setting
    data = describe(row['name'])
    for field in ('name', 'category', 'selling', 'prohibited', 'rule', 'kw'):
        if row.get(field):
            data[field] = row[field]
    try:
        saved = json.loads(setting('terms' + str(row['id']), '{}'))
        if isinstance(saved, dict):
            data['terms'].update({lang: words for lang, words in saved.items() if isinstance(words, list)})
    except (ValueError, TypeError):
        pass
    return data


def match(image):
    """Match an already oriented RGB image, excluding ambiguous cross-product matches."""
    from app import D, ROOT, allq
    target = _signature(image)
    if target is None:
        return None
    # Only read the tiny SQL snapshot while holding app's lock. Decode files later.
    records = [row for row in allq("select * from products where img != ''")
               if Path(row['img']).name == row['img'] and _similar(target, D/row['img'])]
    if records:
        return _record(records[0]) if len(records) == 1 else None
    files = ('1.jpg', '2.png', '3.jpg', '4.jpg', '5.jpg', '6.jpg', '7.png', '7side.png')
    seeds = {_SEED[int(f[0]) - 1] for folder in (D, ROOT/'seed') for f in files
             if _similar(target, folder/f)}
    if seeds:
        return describe(seeds.pop()) if len(seeds) == 1 else None
    source = os.environ.get('JP_PRODUCT_LIBRARY', r'D:\产品图')
    labels = {name for path, name in library_files(source) if _similar(target, path)}
    return describe(labels.pop()) if len(labels) == 1 else None
