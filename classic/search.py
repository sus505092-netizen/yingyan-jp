from services import *
from concurrent.futures import ThreadPoolExecutor
images=ThreadPoolExecutor(4)
running=set()
def resource(link,limit,target=None):
 u=url.urlsplit(link)
 if u.scheme!='https' or not (u.hostname or '').endswith(('.tiktokcdn.com','.tiktokcdn-us.com','.tiktokv.com','.tiktok.com','.tiktokcdn-eu.com','.byteoversea.com')):raise ValueError('未识别的媒体来源')
 with client.open(link,timeout=35) as r:
  if target:
   try:
    with target.open('xb') as fp:
     while chunk:=r.read(1024*1024):
      if fp.tell()+len(chunk)>limit:raise ValueError('媒体超过大小限制')
      fp.write(chunk)
   except Exception:
    target.unlink(missing_ok=True);raise
   return
  b=r.read(limit+1)
 if len(b)>limit:raise ValueError('媒体超过大小限制')
 return b
def cover(v,link):
 try:
  im=Image.open(io.BytesIO(resource(link,12000000))).convert('RGB')
  if min(im.size)<75:raise ValueError()
  im.thumbnail((900,1400));name=v+'poster.jpg';im.save(D/name,quality=92)
  with lock,db:sql("update video set cover=? where id=? and not coalesce(cover,'')",(name,v))
 except Exception:
  with lock,db:sql("insert or replace into posters(v,status,source) values(?,'封面不可访问','DTK')",(v,))
def insert(a,p,q,lang,j=None):
 v=str(a['content_id']);link=a['web_url']
 if a.get('platform')!='tiktok' or not re.fullmatch(r'\d{16,22}',v) or not re.fullmatch(r'https://www\.tiktok\.com/@[^/]+/(video|photo)/'+v,link.split('?')[0]):raise ValueError('视频 ID 与来源链接不一致')
 author=a.get('author') or {};stats=a.get('stats') or {}
 sec=a.get('duration_ms');sec=sec/1000 if sec is not None else None
 kind='图文' if '/photo/' in link or sec==0 or a.get('kind')=='album' else '视频' if sec else '待核验'
 m=dict(账号=author.get('unique_id'),达人名称=author.get('nickname'),来源='DTK 5.2.0',发布时间=(a.get('created_at') or '')[:10],粉丝=(author.get('stats') or {}).get('follower_count'))
 for label,key in zip(['播放','点赞','评论','分享','收藏数'],['play_count','digg_count','comment_count','share_count','collect_count']):m[label]=stats.get(key)
 if m['播放'] and all(m[k]!=None for k in ['点赞','评论','分享','收藏数']):m['互动率']=round(sum(m[k] for k in ['点赞','评论','分享','收藏数'])/m['播放']*100,3)
 old=allq('select info,cover from video where id=?',v)
 info={**(json.loads(old[0]['info']) if old else {}),**m}
 sql('insert into video(id,url,title,kind,sec,created,updated,info) values(?,?,?,?,?,?,?,?) on conflict(id) do update set title=excluded.title,info=excluded.info,updated=excluded.updated,sec=coalesce(excluded.sec,video.sec),kind=excluded.kind',(v,link,a.get('description') or a.get('title') or '',kind,sec,now(),now(),dump(info)))
 sql('insert or ignore into hit(v,p,q,lang) values(?,?,?,?)',(v,p,q,lang))
 sql('insert or ignore into matches values(?,?,?,?)',(v,p,q,lang))
 sql('insert into original values(?,?,?)',(v,now(),dump(a)));sql('insert into snap values(?,?,?)',(v,now(),dump(m)))
 if j and sql('insert or ignore into seen values(?,?)',(j,v)).rowcount:sql('update jobs set n=n+1,added=added+?,dups=dups+? where id=?',(int(not old),int(bool(old)),j))
 pics=(a.get('media') or {}).get('covers') or []
 if pics and not(old and old[0]['cover']):images.submit(cover,v,pics[0]['url'])
def worker(job):
 j=job['id'];lease=job['lease'];cur=job['cursor'];seen=set()
 def valid():return one("select count(*) from jobs where id=? and state='执行中' and lease=?",j,lease)
 try:
  while cur not in seen:
   seen.add(cur);args=dict(keyword=job['q'])
   if cur:args['cursor']=cur
   for attempt in range(3):
    with lock:
     if not valid():return
    try:x=api('tiktok/search/posts?'+url.urlencode(args));break
    except Exception as e:
     if attempt==2 or not re.search('429|RATE_LIMIT|503|未响应',str(e)):raise
     time.sleep(5*2**attempt)
   cur=x.get('cursor') if x.get('has_more') else None
   with lock,db:
    if not valid():return
    for a in x['items']:insert(a,job['p'],job['q'],job['lang'],j)
    sql("update jobs set cursor=?,state=?,note='' where id=?",(cur,'执行中' if cur else '已采样',j))
   if not cur:return
  raise ValueError('重复分页游标，已停止')
 except Exception as e:
  with lock,db:
   if valid():
    note=str(e)[:180]
    if re.search('IDENTITY|CAPTCHA|LIMIT|429|CIRCUIT|401|403',note):
     put('pause','检查身份或限流');sql("update jobs set state='暂停',note=? where state in ('等待','执行中')",(note,))
    sql("update jobs set state='失败',errors=errors+1,note=? where id=?",(note,j))
 finally:
  with lock:running.discard(j)
  pump()
def pump():
 with lock,db:
  if setting('pause'):return
  for job in allq("select * from jobs where state='等待' order by id"):
   if len(running)>=int(setting('cap',3)):break
   if job['id'] in running:continue
   job['lease']=uuid.uuid4().hex
   sql("update jobs set state='执行中',lease=?,tries=tries+1 where id=?",(job['lease'],job['id']))
   running.add(job['id']);threading.Thread(target=worker,args=(job,),daemon=True).start()
def download(v,poster=False):
 try:
  a=api('tiktok/video?aweme_id='+v)
  if a['content_id']!=v:raise ValueError('原片 ID 不一致')
  if poster:return cover(v,a['media']['covers'][0]['url'])
  if a['media'].get('access',{}).get('session_bound'):raise ValueError('媒体绑定登录会话，请导入授权原片')
  f=D/(uuid.uuid4().hex+'.source');resource(a['media']['video']['url'],536870912,f)
  import work
  work.inspect(v,f)
 except Exception as e:
  with lock,db:sql('update assets set state=? where v=?',('获取失败 '+str(e)[:140],v))

