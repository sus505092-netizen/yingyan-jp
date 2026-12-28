from app import *
from PIL import Image,ImageStat
import shutil,urllib.request,urllib.parse
covers=ThreadPoolExecutor(4)
pending=set()
LIBRARY=D/'collected'
def archive(v,source):
 if not re.fullmatch(r'\d{16,22}',v):raise ValueError('原片 ID 无效')
 LIBRARY.mkdir(exist_ok=True)
 dest=LIBRARY/(v+'.mp4')
 tmp=LIBRARY/(uuid.uuid4().hex+'.part')
 try:
  shutil.copyfile(source,tmp)
  if tmp.stat().st_size!=source.stat().st_size:raise ValueError('归档不完整')
  os.replace(tmp,dest)
 finally:tmp.unlink(missing_ok=True)
def backfill():
 import clips
 for row in allq("select id,media from video where media is not null and kind='视频'"):
  v=row['id']
  if not v.isdigit():continue
  try:
   src=D/row['media']
   saved=LIBRARY/(v+'.mp4')
   if src.is_file() and not saved.exists():
    clips.probe(src)
    archive(v,src)
   elif saved.exists() and not src.exists() and row['media']==v+'play.mp4':
    clips.probe(saved)
    shutil.copyfile(saved,src)
    with lock,db:
     sql("update video set media=? where id=? and media is null",(src.name,v))
  except Exception:traceback.print_exc()
def init():
 LIBRARY.mkdir(exist_ok=True)
 pool.submit(backfill)
 with lock,db:
  sql('create table if not exists assets(v text primary key,token,state,ts)')
  sql("update assets set state='中断，请手动重试',token='',ts=0 where state in ('等待','下载中','转码中','DTK获取中') or state like '等待达人%'")
 watcher=threading.Thread(target=watch,daemon=True)
 watcher.start()
 return watcher
def enqueue_asset(v):
 a=allq('select * from video where id=?',v)[0]
 if not v.isdigit() or a['kind']!='视频' or not a['url'].endswith('/video/'+v):raise ValueError('不是有效的 TikTok 视频')
 if a['media'] and (D/a['media']).exists():return
 sql("""insert into assets values(?,'','等待',?) on conflict(v) do update set state='等待',token='',ts=excluded.ts where state not in ('等待','下载中','转码中','DTK获取中') and state not like '等待达人%'""",(v,time.time()+6))
def chrome_dirs():
 # Read local save locations only. No browser data is sent to the server.
 pref=Path(os.environ.get('LOCALAPPDATA',''))/'Google/Chrome/User Data/Default/Preferences'
 try:
  data=json.loads(pref.read_text('utf8'))
  for key in ('download','savefile'):
   path=Path(data.get(key,{}).get('default_directory') or '.')
   if path.is_absolute() and path.drive and not path.drive.startswith('\\\\') and path!=Path(path.anchor):yield path
 except (OSError,ValueError,TypeError):return
def folders():
 import winreg
 dirs=[LIBRARY,Path(setting('folder',str(Path.home()/'Downloads'))),Path.home()/'Downloads',D/'incoming',*chrome_dirs()]
 try:
  with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders') as k:
   dirs.append(Path(os.path.expandvars(winreg.QueryValueEx(k,'{374DE290-123F-4565-9164-39C4925E467B}')[0])))
 except OSError:pass
 return list(dict.fromkeys(dirs))
def command(b):
 if b.get('take'):
  put('downloadBridge',time.time())
  if setting('pause'):return {}
  jobs=allq("select v,url from assets join video on v=id where state='等待' and ts<=? order by assets.rowid limit 1",time.time())
  if not jobs:return {}
  x=jobs[0];x['token']=uuid.uuid4().hex
  sql("update assets set token=?,state='下载中',ts=? where v=?",(x['token'],time.time(),x['v']))
  return x
 if 'poll'in b:return dict(end=not one("select count(*) from assets where v=? and token=? and state like '等待达人%'",b['poll'],b['token']))
 if b.get('blocked'):put('pause',b['asset'])
 if b['asset']=='达人精灵未提供可识别的下载控件' and time.time()-setting('retryMedia'+b['v'],0)>180:
  put('retryMedia'+b['v'],time.time())
  sql("update assets set state='等待',ts=?,token='' where v=? and token=? and state='下载中'",(time.time()+5,b['v'],b['token']))
  return {}
 if b.get('sent'):b['asset']='等待达人精灵自动保存'
 sql("update assets set state=?,ts=? where v=? and token=? and state='下载中'",(b['asset'],time.time(),b['v'],b['token']))
 return {}
stop=threading.Event()
def watch():
 while not stop.wait(2):
  try:
   with lock,db:
    sql("update assets set state='未收到同 ID 文件，请确认达人精灵已完成保存，或检查连接与部署中的接收目录' where (state like '等待达人%' or state='下载中') and ts<?",(time.time()-124,))
    for row in allq("select * from assets where (state='等待' and ts<?) or (state like '未收到%' and ts>?) or state like '达人精灵未提供%'",time.time()-45,time.time()-180):
     v=row['v']
     if row['state']=='等待' and one("select count(*) from assets where state='下载中' or state like '等待达人%'"):continue
     if setting('dtkey') and not setting('pause') and row['state']!='下载中':
      sql("update assets set state='DTK获取中',ts=? where v=?",(time.time(),v))
      import search
      pool.submit(search.download,v)
     elif row['state']=='等待':
      sql("update assets set state=? where v=?",(setting('pause') or '研究桥未接收任务，请检查 Chrome、扩展与下载队列',v))
    jobs={r['v']:r for r in allq("""select v,token,info from assets join video on v=id where state in ('等待','下载中') or state like '等待达人%' or (state like '未收到%' and ts>?)""",time.time()-86400)}
   if not jobs:continue
   for d in folders():
    if not jobs:break
    for f in (d.glob('*.mp4') if d!=LIBRARY else [d/(v+'.mp4') for v in jobs]):
     if d==LIBRARY:
      v=f.stem
      if v not in jobs or not f.is_file():continue
     else:
      m=re.match(r'^\d{8}_(.+?)_(\d{16,22})(?:_|\.mp4$)',f.name,re.I)
      if not m or m[2] not in jobs:continue
      v=m[2]
      account=json.loads(jobs[v]['info']).get('账号') or ''
      if not account or account.lstrip('@').casefold()!=m[1].lstrip('@').casefold():continue
     j=jobs[v]
     try:stat=f.stat()
     except OSError:continue
     if not 0<stat.st_size<=536870912 or time.time()-stat.st_mtime<1:continue
     with lock,db:
      if sql("update assets set state='转码中' where v=? and token=? and (state in ('等待','下载中') or state like '等待达人%' or state like '未收到%')",(v,j['token'])).rowcount:
       jobs.pop(v,None)
       import work
       pool.submit(work.inspect,v,f)
       sql("update creation set state='等待',note='' where v=? and state='需重试' and note like '未收到%'",(v,))
  except Exception:traceback.print_exc()


