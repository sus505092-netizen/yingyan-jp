from pathlib import Path
import os,re,sqlite3,json,time,threading,base64,uuid,subprocess,mimetypes,io,traceback,sys
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from concurrent.futures import ThreadPoolExecutor
from terms import terms,languages
ROOT=Path(__file__).resolve().parent
os.chdir(os.environ.get('JP_HOME',ROOT))
Path('data').mkdir(exist_ok=True)
D=Path('data')
db=sqlite3.connect(D/'research.sqlite3',check_same_thread=False)
db.row_factory=sqlite3.Row
sql=db.execute
def allq(q,*a):
 with lock:return [dict(x) for x in sql(q,a)]
def one(q,*a):
 with lock:return sql(q,a).fetchone()[0]
def now():return time.strftime('%Y-%m-%d %H:%M:%S')
dump=lambda o:json.dumps(o,ensure_ascii=False)
lock=threading.RLock()
pool=ThreadPoolExecutor(2)
db.executescript("""
pragma journal_mode=wal;
create table if not exists products(id integer primary key,name unique,kw,rule,img);
create table if not exists video(id text primary key,url,title,kind,sec,cover,media,fav default 0,created,updated,info);
create table if not exists hit(v,p,q,rel default '待核验',primary key(v,p,q));
create index if not exists product_hit on hit(p,q);
create table if not exists snap(v,t,info);
create index if not exists history on snap(v,t);
create table if not exists jobs(id integer primary key,p,q,state,n default 0,tries default 0,ts,note default '');
create table if not exists drafts(id integer primary key,v,p,at,doc);
create table if not exists settings(k primary key,val);
""")
seed="""矫姿带|姿勢矯正ベルト、姿勢サポーター、猫背ベルト、背筋サポーター、Posture Corrector|黑色宽肩带、黑白交叉编织背片、宽腰带。先穿肩带再固定腰带，勿宣称治疗。
蝴蝶枕|バタフライ枕、低反発枕、首サポート枕、Cervical Pillow|米白蝶形轮廓、中央圆孔、两侧隆起，不承诺改善睡眠。
除螨仪|布団クリーナー、ダニ取り掃除機、布団掃除機、Mattress Vacuum|黑灰机身、玫红手柄与底边、透明集尘仓。忽略图中文字、紫光和特效，禁杀菌、吸力与除螨率承诺。
压力袜|着圧ソックス、着圧靴下、着圧ストッキング、Compression Socks|黑色过膝长筒、灰色袜口脚跟与露趾边，脚跟对齐再向上整理，不承诺瘦腿。
挂烫机|衣類スチーマー、ハンディスチーマー、スチームアイロン、Garment Steamer|深灰横柄、紫色顶钮、长圆底板。仅展示外形和手持，未核实前不演示加热或蒸汽。
追踪器|スマートタグ、紛失防止タグ、忘れ物防止タグ、Item Tracker|黑色薄矩形、顶部挂孔、电源标记。仅个人行李和钥匙，不虚构GPS、距离或实时定位。
压力裤|着圧レギンス、着圧スパッツ、着圧タイツ、Compression Leggings|浅紫高腰长裤，白色腰边及露趾脚口。禁止宣称压力数值、瘦腿塑形及医疗效果。"""
for i,line in enumerate(seed.splitlines(),1):
 name,kw,rule=line.split('|')
 sql('insert or ignore into products(id,name,kw,rule,img) values(?,?,?,?,?)',(i,name,kw+'、'+name,rule,next((f.name for f in D.glob(f'{i}.*')),'')))
def setting(k,d=''):
 a=allq('select val from settings where k=?',k)
 return a[0]['val'] if a else d
def put(k,v):sql('insert or replace into settings values(?,?)',(k,v))
def migrate(table,fields):
 for k,decl in fields.items():
  if k not in [x['name'] for x in allq('pragma table_info('+table+')')]:sql(f'alter table {table} add column {k} {decl}')
migrate('jobs',dict(lang="text default '未提供'",added='integer',dups='integer',errors='integer default 0'))
migrate('hit',dict(lang="text default '未提供'"))
sql('create table if not exists seen(j integer,v text,primary key(j,v))')
sql('create index if not exists task_state on jobs(state,ts)')
for i,ls in terms.items():
 for l,qs in ls.items():
  for q in qs:
   for table in ('jobs','hit'):sql(f"update {table} set lang=? where p=? and q=? and lang='未提供'",(l,i,q))
if sys.argv[0].endswith('server.py'):
 sql("update jobs set state='暂停' where state in ('等待','执行中')")
 put('hour',0);put('badPair',0);put('heartbeat',0);put('downloadBridge',0)
db.commit()

def num(s):
 m=re.fullmatch(r'([\d.]+)([kKmM万]?)',str(s).replace(',','').strip())
 if m and m[1].count('.')<2 and m[1]!='.':return round(float(m[1])*{'k':1000,'m':1000000,'万':10000}.get(m[2].lower(),1))
def ingest(p,q,r):
 m=re.fullmatch(r'https://www.tiktok.com/@([^/]+)/(video|photo)/(\d+)',r['url'])
 if not m:return
 v=m[3]
 if not 16<=len(v)<=22:return
 prior=allq('select * from video where id=?',v)
 if prior:
  prev=prior[0]
  if prev['url']!=r['url']:return
  sql('insert or ignore into hit(v,p,q) values(?,?,?)',(v,p,q))
  if json.loads(prev['info']).get('采样毫秒',0)>r.get('stamp',0):return
 raw=r.get('raw','');mt=r.get('metrics',{})
 t=re.search(r'(?<!\d)(\d{1,3}):([0-5]\d)(?!\d)',raw)
 sec=int(t[1])*60+int(t[2]) if t else None
 kind='图文' if m[2]=='photo' or sec==0 else '视频' if sec else '待核验'
 dt=re.search(r'20\d\d/\d\d/\d\d',raw)
 er=re.search(r'[\d.]+%',raw)
 info={'账号':m[1],'来源':r.get('source','达人精灵可见卡片 / TikTok'),'周期':'页面快照','原文':raw,'字段':mt,'发布时间':dt[0] if dt else None,'互动率':float(er[0][:-1]) if er and er[0].count('.')<2 else None}
 info['采样毫秒']=r.get('stamp',0)
 if r.get('remote'):info['封面预览']=r['remote']
 for label,icon in zip(['播放','点赞','评论','收藏数','分享','粉丝'],['play-circle','heart','message','book','share-alt','user']):
  info[label]=num(mt.get(icon))
 score=mt.get('stock','')
 if re.fullmatch(r'\d+(\.\d+)?',score):info['插件评分']=float(score)
 if info['播放'] and info['点赞']!=None:info['点赞率']=round(100*info['点赞']/info['播放'],3)
 from analysis_local import parse_metrics
 parse_metrics(info)
 info={k:x for k,x in info.items() if x!=None}
 cover=''
 if not (prior and (prior[0]['media'] or prior[0]['cover'])) and len(r.get('cover',''))>2100 and r.get('cover','').startswith('data:image/jpeg;base64,'):
  import posters
  try:
   im=posters.valid(posters.Image.open(io.BytesIO(base64.b64decode(r['cover'].split(',')[1]))))
   cover=v+'card.jpg';im.save(D/cover,quality=90)
  except Exception:cover=''
 old=allq('select * from video where id=?',v)
 if old:
  a=old[0];cover=cover or a['cover']
  if sec is None or a['media']:sec=a['sec'];kind=a['kind']
  previous=json.loads(a['info'])
  if not info.get('字段') or ('播放' not in info and '播放' in previous):return
  if '封面预览' in previous:info.setdefault('封面预览',previous['封面预览'])
  if a['media']:cover=a['cover']
 sql('insert into video(id,url,title,kind,sec,cover,created,updated,info) values(?,?,?,?,?,?,?,?,?) on conflict(id) do update set title=case when length(excluded.title)>0 then excluded.title else video.title end,updated=excluded.updated,info=excluded.info,kind=excluded.kind,sec=excluded.sec,cover=excluded.cover',(v,r['url'],r['title'],kind,sec,cover,now(),now(),dump(info if not old else {**{k:x for k,x in previous.items() if k not in ['播放','点赞','分享','评论','收藏数','点赞率','互动率','粉丝','插件评分','发布时间']},**info})))
 sql('insert or ignore into hit(v,p,q) values(?,?,?)',(v,p,q))
 if not cover and kind=='视频':
  import posters
  if v not in posters.running:
   posters.running.add(v);posters.executor.submit(posters.load,allq('select * from video where id=?',v)[0])
 if not old or any(json.loads(a['info']).get(k)!=info.get(k) for k in ['播放','点赞','评论','分享','收藏数','插件评分','互动率','粉丝'] if k in info):sql('insert into snap values(?,?,?)',(v,now(),dump(info)))


def public_error(e):
 text=str(e)
 if re.search(r'(?i)authorization|bearer\s|cookie|password|token[=:]|api[_-]?key|https?://\S+\?|\bsk-\w{10}',text):
  return '操作未完成，详细信息含隐私字段，请检查授权或服务状态'
 return re.sub(r'(?i)[a-z]:[\\/][^\r\n]*','本地路径',text)[:240]

def save_stream(source,target):
 import shutil
 if isinstance(source,bytes):target.write_bytes(source);return
 source.seek(0)
 with target.open('xb') as fp:shutil.copyfileobj(source,fp,1024*1024)

def stream_digest(source):
 import hashlib
 if isinstance(source,bytes):return hashlib.sha256(source).hexdigest()
 source.seek(0)
 return hashlib.file_digest(source,'sha256').hexdigest()
