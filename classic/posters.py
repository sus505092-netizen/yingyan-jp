from app import *
from PIL import Image,ImageStat
import urllib.request as web,urllib.parse as urls,html,hashlib
executor=ThreadPoolExecutor(4)
running=set()
gate=threading.Event()
sql("create table if not exists posters(v text primary key,status,source,stamp,hash)")
db.commit()
class NoRedirect(web.HTTPRedirectHandler):
 def redirect_request(self,*args):return None
def fetch(url,kind):
 u=urls.urlsplit(url)
 if u.scheme!='https' or (kind=='page' and u.netloc!='www.tiktok.com') or (kind=='image' and not re.fullmatch(r'[\w.-]+\.(?:tiktokcdn(?:-[a-z]+)?\.(?:com|eu)|tiktok\.com)',u.netloc)):raise ValueError('非授权域名')
 with web.build_opener(NoRedirect).open(url,timeout=10) as r:
  if kind=='image' and not r.headers.get_content_type().startswith('image/'):raise ValueError('返回内容不是图片')
  return r.read(7000000)
def public(a):
 if gate.is_set():raise ValueError('平台限制，补采暂停')
 url=a['url'];time.sleep(.55)
 x=fetch(url,'page').decode('utf8','ignore')
 if 'captcha-verify-container' in x or 'Verify to continue' in x:gate.set();raise ValueError('需验证')
 if url.split('.com')[-1] not in x.replace('\\u002F','/').replace('\\u002f','/'):raise ValueError('网页与 ID 不符')
 links=re.findall(r'<link rel="preload" as="image" fetchpriority="high" href="([^"]+)"',x)
 if len(links)!=1:raise ValueError('无唯一公开预载封面')
 return html.unescape(links[0])
def valid(im):
 if min(im.size)<80 or im.width*im.height>20000000:raise ValueError('无效尺寸')
 im=im.convert('RGB');im.thumbnail((540,960))
 if max(ImageStat.Stat(im).stddev)<3:raise ValueError('近空白画面')
 return im
def load(a):
 v=a['id'];note='未提供可用封面';src='';digest=None;name=''
 try:
  if not a['url'].endswith('/video/'+v) and not a['url'].endswith('/photo/'+v):raise ValueError('ID 与地址不一致')
  for mode in ['本地缓存','达人精灵卡片','TikTok 公开页预载图','授权原片提帧']:
   try:
    if mode=='本地缓存':
     if not a['cover'] or not a['cover'].startswith(v):continue
     im=valid(Image.open(D/a['cover']));name=a['cover']
     mode='授权原片提帧' if a['media'] and name==v+'.jpg' else a.get('source') or mode
    elif mode=='授权原片提帧':
     if not a['media']:continue
     x=subprocess.check_output(['ffmpeg','-v','error','-ss','0.4','-i',str(D/a['media']),'-frames:v','1','-f','image2pipe','-vcodec','mjpeg','-'],creationflags=0x08000000,timeout=20)
     im=valid(Image.open(io.BytesIO(x)))
    else:
     url=json.loads(a['info']).get('封面预览') if mode.startswith('达人') else public(a)
     if not url:continue
     im=valid(Image.open(io.BytesIO(fetch(url,'image'))))
    digest=hashlib.sha256(im.tobytes()).hexdigest()
    if not name:
     name=v+'poster.jpg';tmp=D/(v+'tmp.jpg');im.save(tmp,quality=91);os.replace(tmp,D/name)
    src=mode;note='可用';break
   except web.HTTPError as e:
    note='资源 HTTP '+str(e.code)
    if e.code==429:gate.set()
   except Exception as e:note=str(e)[:78]
 except Exception as e:note=str(e)[:78]
 finally:
  with lock,db:
   if src:sql("update video set cover=? where id=? and coalesce(cover,'')=coalesce(?,'')",(name,v,a['cover']))
   sql("insert or replace into posters values(?,?,?,?,?)",(v,note,src,now(),digest))
   running.discard(v)
def queue(ids=None,check=False):
 with lock,db:
  rows=allq("select video.*,posters.source from video left join posters on video.id=posters.v where url is not null and kind='视频'")
  for a in rows:
   v=a['id']
   if v in running or (ids!=None and v not in ids):continue
   if not check and a['cover'] and (D/a['cover']).is_file():continue
   running.add(v);sql("insert or replace into posters values(?, '补采中',?,?,null)",(v,a['source'],now()));executor.submit(load,a)
  return len(running)
if __name__=='__main__':
 print(queue(check=True),flush=True);executor.shutdown()
 print(allq('select status,source,count(*) n from posters group by status,source'))

