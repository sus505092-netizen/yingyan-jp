from app import *
import materials,services,search,math,collector
from analysis_local import timeline,local_parts
import hashlib
from zipfile import ZipFile,ZIP_DEFLATED
from PIL import Image,ImageStat
def inspect(v,src,auto_product=None):
 try:
  def run(*a):return subprocess.check_output(a,creationflags=0x08000000,stderr=subprocess.PIPE,timeout=600)
  meta=json.loads(run('ffprobe','-v','error','-show_streams','-show_format','-of','json',str(src)))
  if not {'mov','mp4','matroska','webm','avi','mpeg','mpegts'}.intersection(meta['format']['format_name'].split(',')):raise ValueError('原片必须为视频文件，不能使用封面或 GIF')
  first=next((t for t in meta['streams'] if t['codec_type']=='video'),None)
  if not first or first.get('disposition',{}).get('attached_pic') or int(first.get('nb_frames',2))<2:raise ValueError('原片没有有效视频流')
  duration=float(meta['format']['duration'])
  if v.isdigit():
   with lock:expected=one('select sec from video where id=?',v)
   if not expected or abs(duration-expected)>1.25:raise ValueError('原片时长与卡片不符，拒绝绑定')
  audio=any(x['codec_type']=='audio' for x in meta['streams'])
  out=D/(v+'play.mp4')
  import assets
  from_library=src==assets.LIBRARY/(v+'.mp4')
  if from_library:
   import shutil
   shutil.copyfile(src,out)
  else:
   run('ffmpeg','-y','-i',str(src),'-map','0:v:0','-map','0:a?','-vf','scale=trunc(iw/2)*2:trunc(ih/2)*2','-c:v','libx264','-preset','veryfast','-pix_fmt','yuv420p','-c:a','aac','-movflags','+faststart',str(out))
  run('ffmpeg','-y','-i',str(out),'-vf',f'fps={12/duration},scale=180:320:force_original_aspect_ratio=decrease,pad=180:320:(ow-iw)/2:(oh-ih)/2,tile=6x2','-frames:v','1',str(D/(v+'sheet.jpg')))
  for ratio in (.12,.35,.55,.75):
   run('ffmpeg','-y','-ss',str(duration*ratio),'-i',str(out),'-frames:v','1',str(D/(v+'.jpg')))
   if max(ImageStat.Stat(Image.open(D/(v+'.jpg'))).stddev)>4:break
  else:raise ValueError('无法提取有效原片画面')
  if audio:run('ffmpeg','-y','-i',str(out),'-ac','1','-ar','16000',str(D/(v+'.wav')))
  import clips
  clips.probe(out)
  if v.isdigit() and not from_library:assets.archive(v,out)
  info={'来源':'用户本地视频','音轨':'已提取' if audio else '无','关键帧秒':[round((i+.5)*duration/12,2) for i in range(12)],'字幕轨':sum(x['codec_type']=='subtitle' for x in meta['streams']),'状态':'已抽帧，语义待分析'}
  info.update(timeline(v,duration))
  with lock,db:
   old=json.loads(one('select info from video where id=?',v))
   if v.isdigit():
    info['来源']=old['来源'];info['原片文件']=src.name;info['实测时长']=duration
    duration=one('select sec from video where id=?',v)
    sql("update assets set state='已缓存' where v=?",(v,))
   sql('update video set kind=?,sec=?,media=?,cover=?,info=?,updated=? where id=?',('视频',duration,out.name,v+'.jpg',dump({**old,**info}),now(),v))
 except Exception as e:
  with lock,db:
   sql("update assets set state=? where v=?",('媒体失败 '+str(e)[:140],v))
   sql("update video set info=json_set(info,'$.状态',?) where id=?",('媒体处理失败 '+str(e)[:160],v))
   if not v.isdigit():sql("update video set kind='导入失败' where id=?",(v,))
  return
 if auto_product:
  import creation
  with lock,db:
   try:creation.start(v,auto_product)
   except Exception as e:sql("insert or replace into creation values(?,?,'需重试',null,?)",(v,auto_product,str(e)))
def add(v,p,src,name,auto=False):
 with lock,db:
  sql("insert or ignore into video(id,title,kind,created,updated,info) values(?,?,'处理中',?,?,'{}')",(v,name,now(),now()))
  sql("update video set kind='处理中' where id=? and kind='导入失败'",(v,))
  if not v.isdigit():
   sql("insert or ignore into hit(v,p,q) values(?,?,'本地导入')",(v,p))
   sql("insert or ignore into matches values(?,?,'本地导入','未提供')",(v,p))
 pool.submit(inspect,v,src,p if auto else None)
def draft(v,p,items=None):
 a=allq('select * from video where id=?',v)[0];prod=allq('select * from products where id=?',p)[0]
 if not a['media'] or not prod['img'] or not one('select count(*) from hit where v=? and p=?',v,p):raise ValueError('需绑定本商品的原片和商品图')
 return local_parts(a,prod,items or materials.active(v,p)['items'])
def save(v,p,parts,items=None):
 sql('insert into drafts(v,p,at,doc) values(?,?,?,?)',(v,p,now(),dump(parts)))
 doc=one('select last_insert_rowid()')
 put('refsDoc'+str(doc),dump(items or materials.active(v,p)['items']))
 return doc
def delivery(doc,stream):
 import clips
 rows=allq('select d.doc,p.name from drafts d join products p on p.id=d.p where d.id=?',doc)
 if not rows:raise ValueError('无法识别指令版本')
 expected=len(json.loads(rows[0]['doc']))
 ids=[r['i'] for r in allq("select i from renders where doc=? and status='已校验' and file is not null order by i",doc)]
 if ids!=list(range(expected)):raise ValueError('本版本还有未校验分段')
 digest=stream_digest(stream)
 day=time.strftime('%Y-%m-%d')
 dest=Path('D:/TikTok成品')/day/'01_最终成品'
 dest.mkdir(parents=True,exist_ok=True)
 temp=dest/(uuid.uuid4().hex+'.mp4')
 try:
  save_stream(stream,temp)
  info=clips.probe(temp)
  if info['codec']!='h264' or info['audio']!='aac' or abs(info['width']/info['height']-9/16)>.02:raise ValueError('请使用 9:16、H.264 和 AAC 的 MP4 整片')
  clips.run('ffmpeg','-v','error','-xerror','-i',str(temp),'-f','null','-')
  name=re.sub(r'[^\w.-]','_',rows[0]['name'])[:48]
  with lock,db:
   if one('select count(*) from deliveries where id=? or doc=?',digest,doc):raise ValueError('该成片或版本已归档，未重复计算')
   target=dest/f'{name}_V{doc:02d}_{day}.mp4'
   if target.exists():raise ValueError('成品文件已存在，未覆盖')
   sql('insert into deliveries values(?,?,?,?,?)',(digest,doc,dump(ids),now(),str(target)))
   temp.rename(target)
  return dict(file=str(target))
 finally:temp.unlink(missing_ok=True)

def handle(path,raw):
 if path.startswith('/delivery/'):return delivery(int(path.split('/')[-1]),raw)
 if path=='/deliveries':
  rows=allq('select archive from deliveries where checked like ?',time.strftime('%Y-%m-%d')+'%')
  return dict(count=sum(Path(x['archive']).is_file() for x in rows))

 if path.startswith('/material-upload/'):return materials.upload(path,raw)
 if path=='/clip':
  import clips
  return clips.api(json.loads(raw))
 if path=='/materials':
  with lock,db:return materials.action(json.loads(raw))
 if path.startswith('/upload/'):
  _,_,role,p,v=path.split('?')[0].split('/');p=int(p)
  ref=role=='reference'
  if ref:role='movie'
  auto=role=='draft'
  if auto:role='movie'
  if role=='movie':
   if v=='new':v='local'+stream_digest(raw)[:20]
   elif not re.fullmatch(r'\d+',v) or not allq('select v from hit where v=? and p=?',v,p):raise ValueError('商品不匹配')
   if v.isdigit():
    name=__import__('urllib.parse',fromlist=['unquote']).unquote(path.split('?')[-1])
    with lock:account=json.loads(one('select info from video where id=?',v))['账号']
    if not re.search(r'(?<!\d)'+v+r'(?!\d)',name):raise ValueError('文件名需包含对应视频 ID')

   with lock:
    if one("select count(*) from hit where v=?",v) and not one("select count(*) from hit where v=? and p=?",v,p):raise ValueError('该原片已绑定其他商品')
    if ref:
     with db:sql('update products set reference=? where id=?',(v,p))
    if allq('select * from video where id=? and media is not null',v):
     if v.isdigit():raise ValueError('该视频已绑定原片，保留历史文件')
     if not one('select count(*) from hit where v=? and p=?',v,p):raise ValueError('相同原片已绑定另一商品，未跨项目复用')
     if auto:
      import creation
      with db:creation.start(v,p)
     return dict(v=v)
    if one("select count(*) from video where id=? and kind='处理中'",v):raise ValueError('原片正在处理，请等待完成')
   f=D/(uuid.uuid4().hex+'.source')
   try:
    save_stream(raw,f)
    with lock,db:
     if allq("select v from assets where v=? and state in ('转码中','已缓存')",v) or allq("select id from video where id=? and (media is not null or kind='处理中')",v):raise ValueError('原片处理中或已绑定')
     if v.isdigit():sql("insert or replace into assets values(?,'','转码中',0)",(v,))
     add(v,p,f,'本地原片 '+v[-6:],auto)
   except Exception:
    f.unlink(missing_ok=True)
    raise
   return dict(v=v)
  img=Image.open(io.BytesIO(raw) if isinstance(raw,bytes) else raw);name=uuid.uuid4().hex+'.jpg';img.convert('RGB').save(D/name,quality=96)
  with lock,db:
   if role=='image': 
    old=one('select img from products where id=?',p)
    if old and len(old)>25:put('otherImages'+str(p),dump(list(dict.fromkeys(json.loads(setting('otherImages'+str(p),'[]'))+[old]))))
    sql('update products set img=? where id=?',(name,p))
   elif role in ('person','scene'):put(role+str(p),name)
   else:put('frame'+v+'_'+str(p),name)
  return
 b=json.loads(raw);p=int(b.get('p',0));v=b.get('v','')
 if path=='/product-scan' or (path=='/product' and not p and 'image' in b):
  import product_intake
  return product_intake.scan(b) if path=='/product-scan' else product_intake.create(b)
 if path=='/direction':
  import director
  return director.report_for(b)
 if path=='/config':return services.config(b)
 if path=='/probe':return services.probe(b['mode'])
 if path=='/deploy':return services.deploy()
 if path=='/parse':
  a=services.api('parse',{'url':b['url']})
  with lock,db:search.insert(a,p,'链接解析','未提供')
  return {}
 if path=='/comments':return services.api('tiktok/video/comments?aweme_id='+str(int(v)))
 if path=='/identify':
  import models
  return models.identify(p)
 if path=='/jimengModels':
  import jimeng
  return jimeng.models(refresh=b.get('refresh') is True,web=b.get('web') is True)
 if path in ('/symphonyJSON','/jimengWeb','/jimeng','/prepare','/records','/confirm','/parameters','/retrieve'):
  import render
  return render.action(path,b)
 if path=='/draft':
  import creation
  with lock,db:creation.start(v,p)
  return {}
 if path=='/state':
   vids=allq("select * from video")
   for a in vids:
    a['info']=json.loads(a['info'])
    if a['cover'] and not (D/a['cover']).is_file():a['cover']=''
    if a['media'] and not (D/a['media']).is_file():
     a['media']=None
    m=a['info']
    for k in ('原文','字段','封面预览','每秒音频峰值 dBFS'):m.pop(k,None)
    if m.get('发布时间'):m['发布时间']=m['发布时间'].replace('/','-')


   state_videos=vids
 if path=='/backup':
  folder=D/'backups';folder.mkdir(exist_ok=True)
  f=folder/(time.strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:6]+'.sqlite3')
  with sqlite3.connect(D/'research.sqlite3') as src,sqlite3.connect(f) as dst:src.backup(dst)
  if b.get('media') is True:
   from zipfile import ZIP_STORED
   import shutil
   files=[p for p in D.rglob('*') if p.is_file() and not p.is_symlink() and folder not in p.parents and p.suffix.lower() in {'.jpg','.jpeg','.webp','.png','.mp4','.wav','.json'}]
   if shutil.disk_usage(folder).free<sum(p.stat().st_size for p in files)+f.stat().st_size+100000000:raise ValueError('数据库已备份，媒体备份空间不足')
   target=f.with_suffix('.zip')
   temp=target.with_suffix('.part')
   with ZipFile(temp,'x',ZIP_STORED,allowZip64=True) as z:
    z.write(f,'research.sqlite3')
    for p in files:z.write(p,p.relative_to(D))
   os.replace(temp,target);f=target
  return dict(file=str(f.resolve()))
 with lock,db:
  import assets
  import posters,creation
  if path=='/create':creation.start(v,p);return {}
  if path=='/repair':
   if not v.isdigit():raise ValueError('仅支持线上视频封面')
   return dict(n=posters.queue([v],True))
  if path=='/asset':assets.enqueue_asset(v);return {}
  if path=='/plan':
   if setting('bridgeError'):raise ValueError(setting('bridgeError'))
   if setting('pause'):raise ValueError('请在并发采集任务中先恢复全部')
   for j in b['jobs']:
    if not one('select count(*) from products where id=?',j['p']):raise ValueError('无效商品')
    q=j['q'].strip()
    if not q:continue
    if not one("select count(*) from jobs where p=? and q=? and lang=? and state in ('等待','执行中','暂停')",j['p'],q,j['l']):
     sql("insert into jobs(p,q,lang,state,ts,added,dups) values(?,?,?,'等待',0,0,0)",(j['p'],q,j['l']))
   return {}
  if path=='/folder':
   if not Path(b['folder']).is_absolute() or not Path(b['folder']).is_dir():raise ValueError('请选择已存在的完整目录')
   put('folder',b['folder']);return {}
  if path=='/job':
   if b['state'] not in ('暂停','取消','等待'):raise ValueError('状态无效')
   if b['state']=='等待' and one('select state from jobs where id=?',b['id']) in ('取消','已采样'):
    j=allq('select * from jobs where id=?',b['id'])[0]
    sql("insert into jobs(p,q,lang,state,ts,added,dups) values(?,?,?,'等待',0,0,0)",(j['p'],j['q'],j['lang']));return {}
   put('lease'+str(b['id']),uuid.uuid4().hex)
   sql('update jobs set state=?,ts=0,tries=0,note=? where id=?',(b['state'],'',b['id']));return {}
  if path=='/progress':return dict(online=time.time()-setting('heartbeat',0)<70,badPair=time.time()-setting('badPair',0)<75,downloader=time.time()-setting('downloadBridge',0)<80,pause=setting('pause'),processing=one("select count(*) from video where kind='处理中'"),creation=allq('select * from creation'),poster=one('select count(*) from posters where status=?','可用'),jobs=allq('select id,n,state from jobs order by id desc limit 300'),assets=allq('select v,state from assets'),count=one('select count(*) from video'),changes=db.total_changes)
  if path=='/state':
   vids=state_videos
   import shutil
   local=Path(os.getenv('LOCALAPPDATA',str(Path.home())))
   exts=[]
   chrome=any((Path(os.getenv(k,'.'))/'Google/Chrome/Application/chrome.exe').is_file() for k in ['LOCALAPPDATA','ProgramFiles','ProgramFiles(x86)'])
   diag=dict(library=str(assets.LIBRARY.resolve()),folder=setting('folder',str(Path.home()/'Downloads')),data=str(D.resolve()),pluginDir=str(Path('bridge').resolve()),health='SQLite 已连接',chrome='已安装' if chrome else '未检测到',plugin='检测到 '+exts[-1].parent.name+'，权限以页面为准' if exts else '未检测到',ff='媒体组件就绪' if all(shutil.which(x) for x in ['ffmpeg','ffprobe']) else '缺少媒体组件',missing=sum(1 for a in vids if not a['cover'] and a['kind']=='视频'))
   prods=allq('select * from products')
   for prod in prods:
    i=prod['id']
    saved=json.loads(setting('terms'+str(i),'{}'))
    mapped={lang:saved.get(lang,saved.get(str(n)) or terms.get(i,{}).get(lang,[])) for n,lang in enumerate(languages)}
    prod.update(person=setting('person'+str(i)),scene=setting('scene'+str(i)),terms=mapped)
   return dict(health=collector.status()+' · '+('模型已配置' if setting('vision') else '模型未配置'),badPair=time.time()-setting("badPair",0)<75,diag=diag,languages=languages,poster={a['v']:a['status'] for a in allq('select v,status from posters')},creation=allq('select * from creation'),downloader=time.time()-setting('downloadBridge',0)<80,resources={a['v']:a['state'] for a in allq('select * from assets')},products=prods,videos=vids,hits=allq('select m.*,h.rel from matches m join hit h using(v,p,q)'),jobs=allq('select * from jobs order by id desc limit 300'),docs=allq('select * from drafts order by id desc'),online=time.time()-setting('heartbeat',0)<70,chat=setting('chat'),hour=setting('hour'),pause=setting('pause'),cap=setting('cap',4))
  elif path=='/product':
   if p:
    sql('update products set name=?,kw=?,rule=? where id=?',(b['name'],b['kw'],b['rule'],p));put('terms'+str(p),dump(b['terms']))
   else:sql("insert into products(name,kw,rule,img) values(?,?,?,'')",(b['name'],b['kw'],b['rule']))
   if not p:p=one('select last_insert_rowid()')
   sql('update products set category=?,selling=?,prohibited=? where id=?',(b.get('category'),b.get('selling'),b.get('prohibited'),p))
   return dict(p=p)
  elif path=='/pause':
   put('pause','用户暂停' if not setting('pause') else '')
   if setting('pause'):sql("update jobs set state='全局暂停' where state in ('等待','执行中','暂停')")
   else:sql("update jobs set state='等待',ts=0 where state='全局暂停'")

  elif path=='/cap':put('cap',max(1,min(5,int(b['cap']))))
  elif path=='/fav':sql('update video set fav=1-fav where id=?',(v,))
  elif path=='/rel':sql('update hit set rel=? where v=? and p=?',(b['rel'],v,p))
  elif path=='/save':
   if not one('select count(*) from hit where v=? and p=?',v,p):raise ValueError('商品不匹配')
   if not setting("direction"+str(b.get("doc"))) and len(b['parts'])!=math.ceil(one("select coalesce(json_extract(info,'$.实测时长'),sec) from video where id=?",v)/15):raise ValueError('段数错误')
   materials.action(b)
   items=json.loads(setting('refsDoc'+str(b['doc']),'null')) or materials.active(v,p)['items']
   creation.validate(b['parts'])
   if any(re.findall(r'参考(\d+)：',part)!=[str(i+1) for i in range(len(items))] for part in b['parts']):raise ValueError('编号与素材顺序不一致')
   import director
   doc=save(v,p,b['parts'],items)
   director.inherit(b['doc'],doc,b['parts'],items)
   return dict(doc=doc)
  elif path=='/history':return allq('select * from snap where v=?',v)
  else:raise ValueError(path)
