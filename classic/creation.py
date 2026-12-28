from app import *
import assets,materials
workers=ThreadPoolExecutor(2)
def init():
 with lock,db:
  sql('create table if not exists creation(v,p,state,doc,note,primary key(v,p))')
  sql("update creation set state='需重试' where state in ('等待','生成中')")
 threading.Thread(target=dispatch,daemon=True).start()
stop=threading.Event()
def dispatch():
 while not stop.wait(.8):
  try:dispatch_once()
  except Exception:print('文稿调度暂时失败，将重试',flush=True)
def dispatch_once():
  with lock,db:
   for j in allq("""select c.v,c.p,a.state resource,x.media from creation c join video x on c.v=x.id left join assets a on a.v=c.v where c.state='等待' order by (x.media is not null) desc limit (select max(0,4-count(*)) from creation where state='生成中')"""):
    key=j['v'],j['p']
    if j['media'] and (D/j['media']).is_file():
     sql("update creation set state='生成中' where v=? and p=?",key)
     try:workers.submit(create,*key)
     except Exception:fail(*key,'文稿工作线程无法启动，请重试')
    elif j['resource'] not in ('等待','转码中','下载中','DTK获取中') and not str(j['resource']).startswith('等待达人'):
     fail(*key,j['resource'] or '缺授权原片')
def fail(v,p,note):
 sql("update creation set state='需重试',note=? where v=? and p=?",(note,v,p))
def start(v,p):
 if not one('select count(*) from hit where v=? and p=?',v,p):raise ValueError('商品不匹配')
 if one("select count(*) from creation where v=? and p=? and state in ('等待','生成中')",v,p):return
 if not one('select img from products where id=?',p):raise ValueError('缺少商品图')
 media=one('select media from video where id=?',v)
 if not media or not (D/media).is_file():
  assets.enqueue_asset(v)
 sql("insert or replace into creation values(?,?,'等待',null,'')",(v,p))
def create(v,p):
 import work
 try:
  import director,clips
  clips.request_clip(v,0)
  with lock:refs=materials.active(v,p)
  items=refs['items']
  report,versions=director.build(v,p,items)
  current=director.identity(items,allq('select * from products where id=?',p)[0])[0]
  with lock,db:
   if refs!=materials.active(v,p) or current!=report['签名']:
    sql("update creation set state='等待' where v=? and p=?",(v,p));return
   doc=director.store(v,p,items,report,versions)
   state='已保存双版本' if len(versions)==2 else '已保存视频参考指令'
   sql('update creation set state=?,doc=? where v=? and p=?',(state,doc,v,p))
 except Exception as e:
  with lock,db:fail(v,p,str(e))
def validate(parts):
 if not parts:raise ValueError("至少需要一段指令")
 for s in parts:
  if not 0<len(s)<=3500:raise ValueError('单段须在3500字符内')
  times=list(re.finditer(r'^(\d+(?:\.\d+)?)–(\d+(?:\.\d+)?)秒$',s,re.M))
  if not times or not 0<float(times[-1][2])<=15:raise ValueError('时间轴不能超过15秒')
  end=0
  for i,t in enumerate(times):
   if float(t[1])!=end or float(t[2])<=end:raise ValueError('镜头时间有重叠或空缺')
   end=float(t[2]);block=s[t.end():times[i+1].start() if i+1<len(times) else len(s)]
   for field in ('镜头','表现','口播','环境','声音','要求'):
    lines=re.findall('^'+field+'：(.+)$',block,re.M)
    if len(lines)!=1:raise ValueError(f'时段{i+1}请核对{field}')
    if field=='口播' and lines[0].strip()!='无' and not re.search('[ぁ-んァ-ン]',lines[0]):raise ValueError('口播须为日语或无')
  if not all(f'参考{i}：' in s for i in [1,2]):raise ValueError('缺商品或原片引用')
