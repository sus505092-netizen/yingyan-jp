from app import *
from PIL import Image,ImageOps
from urllib.parse import unquote

roles={'主商品图':'仅锁定商品结构、颜色和比例，不引用背景文字','原片':'仅借鉴镜头、动作与节奏，不复制人物、品牌、文案及声音','商品图':'补充实物细节，忽略背景文字','人物图':'仅参考成年人物、服装与妆发，不引用商品','场景图':'仅参考环境与光线，不引用人物或商品','参考视频':'仅参考动作分镜，不继承身份、品牌或字幕'}
def key(v,p):return f'materials:{p}:{v}'
def assert_hit(v,p):
 if not one('select count(*) from hit where v=? and p=?',v,p):raise ValueError('原片与商品不匹配')
def active(v,p):
 assert_hit(v,p)
 a=allq('select * from products where id=?',p)[0]
 r=allq('select cover,media from video where id=?',v)[0]
 items=[dict(role='主商品图',file=a['img']),dict(role='原片',file=r['cover'],video=r['media'])]
 default=[dict(role='商品图',file=x) for x in json.loads(setting('otherImages'+str(p),'[]')) if (D/x).is_file()]
 for field,role in [('person','人物图'),('scene','场景图')]:
  f=setting(field+str(p))
  if f:default.append(dict(role=role,file=f))
 if a['reference']:
  ref=allq('select media from video where id=?',a['reference'])
  if ref and ref[0]['media']:default.append(dict(role='参考视频',file=a['reference']+'sheet.jpg',video=ref[0]['media']))
 if p==7 and a['img']=='7.png' and (D/'7side.png').exists():default.append(dict(role='商品图',file='7side.png'))
 cfg=json.loads(setting(key(v,p),'{}'))
 extras=cfg.get('items',[])
 for item in default:
  if item['file'] not in cfg.get('hidden',[]) and not any(x['file']==item['file'] for x in extras):extras.append(item)
 return dict(items=items+extras,rev=cfg.get('rev',0),defaults=default)
def action(b):
 v,p=b['v'],int(b['p'])
 state=active(v,p)
 if b.get('doc'):
  doc=allq('select * from drafts where id=? and v=? and p=?',b['doc'],v,p)
  if not doc:raise ValueError('指令与原片不匹配')
  saved=setting('refsDoc'+str(b['doc']))
  if saved:state['items']=json.loads(saved)
 if 'items' not in b:
  source=one('select media from video where id=?',v)
  for idx,item in enumerate(state['items']):
   if idx==1:
    item['video']=source
    item['poster']=item.pop('file',None)
   item['type']='video' if idx==1 or item.get('video') else 'image'
  return state
 if b['rev']!=state['rev']:raise ValueError('参考素材已变化，请刷新')
 clean=[]
 for item in b['items']:
  if item['role'] not in ('人物图','场景图','商品图','参考视频'):raise ValueError('素材类型无效')
  match=next((x for x in state['items'][2:] if x['file']==item['file']),None)
  if not match:match=json.loads(setting(key(v,p)+':'+item['file'],'null'))
  if not match or bool(match.get('video'))!=(item['role']=='参考视频'):raise ValueError('素材来源不匹配')
  clean.append(dict(match,role=item['role']))
 put(key(v,p),dump(dict(rev=state['rev']+1,items=clean,hidden=[x['file'] for x in state['defaults']])))
 return active(v,p)
def upload(path,raw):
 _,_,p,v,role=path.split('/');p=int(p);role=unquote(role)
 with lock:assert_hit(v,p)
 if role not in ('商品图','场景图','人物图','参考视频'):raise ValueError('素材角色无效')
 uid=uuid.uuid4().hex
 item=dict(role=role,file=uid+'.jpg')
 if role=='参考视频':
  src=D/(uid+'.source');save_stream(raw,src)
  item['video']=uid+'.mp4'
  try:
   def run(*args):return subprocess.check_output(args,creationflags=0x08000000,stderr=subprocess.PIPE,timeout=240)
   run('ffmpeg','-v','error','-protocol_whitelist','file,pipe','-f','mov','-i',str(src),'-map','0:v:0','-map','0:a:0?','-c:a','aac','-vf','scale=trunc(iw/2)*2:trunc(ih/2)*2','-pix_fmt','yuv420p','-c:v','libx264','-preset','veryfast',str(D/item['video']))
   sec=float(run('ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',str(D/item['video'])))
   run('ffmpeg','-v','error','-i',str(D/item['video']),'-vf',f'fps={6/sec},scale=240:-2,tile=3x2','-frames:v','1',str(D/item['file']))
  except Exception:raise ValueError('参考视频读取失败，请使用可播放的 MP4 或 MOV')
 else:
  try:ImageOps.exif_transpose(Image.open(io.BytesIO(raw) if isinstance(raw,bytes) else raw)).convert('RGB').save(D/item['file'],quality=95)
  except Exception:raise ValueError('请选择可读取的图片或将角色设为参考视频')
 with lock,db:put(key(v,p)+':'+item['file'],dump(item))
 return item
def binding(items):
 return '【用户参考素材与绑定规则】\n'+'\n'.join(f"参考{i}：{x['role']}，{roles[x['role']]}。" for i,x in enumerate(items,1))
def bind(s,items):
 s=re.sub(r'【用户参考素材与绑定规则】.*?(?=【(?:人物|商品真实|核心创意|分镜|任务))','',s,flags=re.S)
 s=re.sub(r'(?m)^参考\d+：.*\n?','',s)
 s=s.replace('【任务】',binding(items)+'\n【任务】',1)
 if '【用户参考素材与绑定规则】' not in s:s=binding(items)+'\n'+s
 return s+'\n【连续性】同一人物、服装、场景、光线与声音。商品以参考1为准，保持前后动作连续。禁止字幕、促销UI、商品卡与未经证实的功效。'

