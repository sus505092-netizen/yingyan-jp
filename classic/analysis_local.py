from PIL import Image,ImageChops,ImageStat
from pathlib import Path
import wave,math,array
notes={}
def timeline(v,sec):
 img=Image.open('data/'+v+'sheet.jpg').convert('L')
 frames=[img.crop((i%6*180,i//6*320,i%6*180+180,i//6*320+320)).resize((36,64)) for i in range(12)]
 motion=[round(ImageStat.Stat(ImageChops.difference(a,b)).mean[0],1) for a,b in zip(frames,frames[1:])]
 data={'相邻采样帧亮度差均值（非语义）':motion,'最大变化区间秒':[round((motion.index(max(motion))+x)*sec/12,2) for x in [.5,1.5]]}
 wav=Path('data/'+v+'.wav')
 if wav.exists():
  with wave.open(str(wav)) as f:
   amp=[]
   while block:=f.readframes(f.getframerate()):
    x=array.array('h',block)
    amp.append(round(20*math.log10(max(1,max(map(abs,x)))/32768),1))
   data['每秒音频峰值 dBFS']=amp
 if v in notes:
  t,a,h=notes[v]
  data.update({'时间轴':t,'音频复核':a,'首秒与前三秒设计':h,'转化逻辑推断':'完整动作降低穿戴理解门槛，多角度展示便于核对。无留存或转化实测数据。','状态':'本次模型抽帧及音轨复核'})
 return data
def parse_metrics(info):
 lines=info.get('原文','').splitlines()
 from app import num
 for i,x in enumerate(lines):
  if i>=5 and x.endswith('%') and info.get('播放')!=None and num(lines[i-4])==info['播放']:
   for key,val in zip(['点赞','播放','评论','收藏数','分享'],lines[i-5:i]):
    if num(val)!=None:info[key]=num(val)
   if info['播放'] and info.get('点赞')!=None:info['点赞率']=round(100*info['点赞']/info['播放'],3)
   info['口径']='可见卡片，k/M/万为简写换算。评分为第三方指标，交易数据未提供'
   break
 return info

# Source coordinates always refer to the actual continuous upload clip.
BEATS=(0,2,4,7,10,13,15)
def direction(source,index):
 import clips,json
 meta=clips.probe(source)
 start=clips.window(source,meta['seconds'],index)
 span=min(14.9,meta['seconds']-start) if meta['seconds']>15 else meta['seconds']
 raw=clips.run('ffmpeg','-v','error','-ss',str(start),'-i',str(source),'-t',str(span),'-an','-vf','fps=8,scale=72:96,format=gray','-f','rawvideo','-')
 frames=[Image.frombytes('L',(72,96),raw[i:i+6912]) for i in range(0,len(raw),6912)]
 if len(frames)<2:raise ValueError('可分析的连续画面不足')
 changes=[]
 for x,y in zip(frames,frames[1:]):
  delta=ImageChops.difference(x,y)
  zones=[ImageStat.Stat(delta.crop((j%3*24,j//3*32,j%3*24+24,j//3*32+32))).mean[0] for j in range(9)]
  changes.append((sum(zones)/9,zones))
 review=Path('data')/(clips.digest(source)+'.review.json')
 notes=json.loads(review.read_text('utf-8-sig')).get(str(index),{}) if review.exists() else {}
 cues=[]
 for k,(lo,hi) in enumerate(zip(BEATS,BEATS[1:])):
  a,b=lo*span/15,hi*span/15
  section=changes[int(len(changes)*lo/15):max(int(len(changes)*lo/15)+1,int(len(changes)*hi/15))]
  peak,z=max(section,key=lambda c:c[0])
  zone=['左上','上方','右上','左侧','中央','右侧','左下','下方','右下'][z.index(max(z))]
  camera='延续上一构图，保留原有留白' if peak<5 else '对齐主体占比和视角，跟随参考移动，不额外推拉'
  if peak>26 and min(z)>10:camera='画面整体变化明显，按原片核对切点，不额外加转场'
  action='保留停顿与细小姿态变化，不补动作' if peak<5 else f'以画面{zone}的变化为动作重点，按参考中起势、方向及落点展开'
  sound='保留动作同期声和自然停顿，不复制原声'
  if notes:camera,action,sound=notes['shots'][k]
  cues.append((round(a,2),round(b,2),camera,action,sound))
 return start,span,cues,notes.get('sound','无音轨' if not meta['audio'] else '有音轨，未核实商品讲解，按无口播处理')

def local_parts(row,product,items):
 from app import D,lock,db,sql
 name=product['name']
 roles={x['role'] for x in items}
 person='采用人物图中的成年人物，保持妆发服装' if '人物图' in roles else '重新设计成年日本达人，保持自然肤质与日常穿着'
 scene='以场景图为准，固定空间与光线方向' if '场景图' in roles else '沿用参考2的明暗关系和空间层次，另选同类生活环境'
 import clips
 source=D/row['media']
 parts=[];summary=[]
 total=math.ceil(clips.probe(source)['seconds']/15)
 for index in range(total):
  start,span,cues,voice=direction(source,index)
  tag=chr(65+index)
  summary.append(f'{tag} 原片 {start:.2f}–{start+span:.2f}s · {voice}，不加口播')
  lines=[name+'｜日本TikTok Shop 15秒 Seedance广告指令'+(' '+tag+'段' if total>1 else ''),
   '【任务】9:16竖屏，严格15秒。只借参考2的动作顺序、景别和停顿，不复制身份、文案及音轨。',
   '【人物与环境】'+person+'。'+scene+'。',
   '【商品真实还原】'+product['rule']+' 外观只认参考1，原片未出现的使用步骤不强插。',
   '【声音设计】无口播。'+('使用原创节奏配乐配合动作重拍，不含歌词。' if '音乐' in voice else '只保留环境声和动作声。'),
   '【核心创意】以参考2的首个可见动作开场，跟随其动作转折和结束姿态。短片用动作细节与停顿延展，不循环倒放。',
   '【分镜与执行】']
  for k,(a,b,camera,action,sound) in enumerate(cues):
   if index and not k:action='先承接上段末帧的手势、站位与商品位置，再'+action
   summary.append(f'{start+a:.2f}–{start+b:.2f}s {camera}，{action}')
   lines.extend([f'{BEATS[k]}–{BEATS[k+1]}秒',f'镜头：参考2片内 {a:.2f}–{b:.2f}s，{camera}','表现：'+action,'口播：无','环境：'+scene,'声音：'+sound,
    '要求：'+('保留末帧姿态和商品位置，便于衔接' if k==5 else '保持手部接触点和商品结构连续，不增添道具')])
  lines.append('【全片生成要求】参考1决定商品结构、颜色与比例。禁止变形、穿模、功能夸大、医疗暗示、字幕、贴纸及水印。')
  parts.append('\n'.join(lines))
 with lock,db:sql("update video set info=json_set(info,'$.复刻依据',?) where id=?",('\n'.join(summary),row['id']))
 return parts

