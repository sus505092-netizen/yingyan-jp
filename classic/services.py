from app import *
import urllib.request as http, urllib.parse as url,urllib.error as errors,ctypes as c,secrets,zipfile,shutil
from PIL import Image
base='http://127.0.0.1:8000'
dk='553cc2a9bd435c46670f0c1e292edd4741988ea1'
docker=Path(os.getenv('ProgramFiles',r'C:\Program Files'))/'Docker/Docker/resources/bin/docker.exe'
deploydir=Path('dtk-5.2.0').resolve()
def init():
 with lock,db:
  migrate('products',dict(category='text',selling='text',prohibited='text',reference='text'))
  migrate('jobs',dict(cursor='text',lease='text'))
  sql('create table if not exists original(v,t,response)')
  sql('create table if not exists matches(v,p,q,lang,primary key(v,p,q,lang))')
  sql("insert or ignore into matches select v,p,q,lang from hit")
  sql("create table if not exists renders(doc,i,status,file,tail,primary key(doc,i))")
  sql('create table if not exists attempts(id text primary key,doc integer,i integer,intent text,created text,params text,credit_cap integer,phase text,changed text)')
  sql('create index if not exists intent_history on attempts(intent)')
  sql('create table if not exists attempt_events(id text,at text,phase text)')
  sql('create table if not exists deliveries(id text primary key,doc integer,files text,checked text,archive text)')
  sql("update renders set status='已确认，须人工核对，禁止重提 · 重启后请检查回传' where file is null and (status like '提交中%' or status like '平台任务%' or status like '已提交%' or status like '校验回传%')")
  sql("update renders set status='暂停 · 确认前中断，未提交' where file is null and (status like '待确认%' or status in ('打开网页','校验视频与参考图','后台连接 Symphony','上传参考素材','已验证上传'))")
  sql("update renders set status='中断，核对网页后再操作' where file is null and status not like '暂停%' and status not like '等待手动%' and status!='已取消' and status not like '存在同指令%' and status not like '已确认%' and status not like '中断%'")
  sql("update attempts set phase=(select status from renders where doc=attempts.doc and i=attempts.i),changed=? where id in (select val from settings where k like 'attempt(%') and exists(select 1 from renders where doc=attempts.doc and i=attempts.i and status like '暂停%')",(now(),))
class Blob(c.Structure):
 _fields_=[('n',c.c_uint32),('p',c.c_void_p)]
def protect(data,decode=False):
 buf=c.create_string_buffer(data);src=Blob(len(data),c.addressof(buf));dst=Blob()
 fn=c.windll.crypt32.CryptUnprotectData if decode else c.windll.crypt32.CryptProtectData
 if not fn(c.byref(src),None,None,None,None,1,c.byref(dst)):raise ValueError('Windows 用户无法解密，请重新填写密钥')
 try:return c.string_at(dst.p,dst.n)
 finally:c.windll.kernel32.LocalFree(c.c_void_p(dst.p))
def secret(k):
 with lock:s=setting(k)
 return protect(s,True).decode() if s else ''
def config(b):
 with lock,db:
  if b:
   addr=b['base'].rstrip('/');u=url.urlsplit(addr)
   if addr and (not u.hostname or u.username or u.query or u.fragment or (u.scheme!='https' and not(u.scheme=='http' and u.hostname in ['localhost','127.0.0.1']))):raise ValueError('请用 HTTPS 或本机模型地址')
   if b.get('vision') or b.get('speech'):
    if b.get('allowMedia') is not True:raise ValueError('请先确认模型服务及素材使用范围')
   put('modelConsent',dump([addr,b.get('vision'),b.get('speech')]))
   put('autoProduct',int(bool(b.get('autoProduct') is True and addr and b.get('vision'))))
   if addr!=setting('base'):put('aikey','')
   for k in ['dtkey','aikey']:
    if b.get(k):put(k,protect(b[k].encode()))
   for k in ['base','vision','speech']:put(k,addr if k=='base' else b[k])
  return dict(autoProduct=bool(setting('autoProduct')),dtk=bool(setting('dtkey')),ai=bool(setting('aikey')),**{k:setting(k) for k in ['base','vision','speech']})
class Direct(http.HTTPRedirectHandler):
 def redirect_request(self,*args):return None
client=http.build_opener(Direct,http.ProxyHandler({}))
def request(path,data=None,ai=False,typ='application/json',timeout=60,auth=True):
 with lock:
  cfg=config({})
  if ai and data is not None and (setting('modelConsent')!=dump([cfg['base'],cfg['vision'],cfg['speech']]) or isinstance(data,dict) and data.get('model')!=cfg['vision']):raise ValueError('模型配置已变更，请重新确认保存')
  key=secret('aikey' if ai else 'dtkey') if auth else ''
 if ai and not cfg['base']:raise ValueError('请先配置模型服务')
 if not ai and auth and not key:raise ValueError('请在连接与部署中填写 DTK 密钥')
 h={'Content-Type':typ}
 if key:h.update({'Authorization':'Bearer '+key} if ai else {'X-API-Key':key})
 if data!=None and not isinstance(data,bytes):data=dump(data).encode()
 try:
  with client.open(http.Request((cfg['base'] if ai else base)+path,data,headers=h),timeout=timeout) as r:x=json.load(r)
 except errors.HTTPError as e:
  try:code=json.loads(e.read()).get('error',{}).get('code','')
  except Exception:code=''
  raise ValueError(f'HTTP {e.code} {code} '+('请在 DTK 控制台绑定登录身份' if 'IDENTITY' in str(code) else '请检查密钥、权限与服务状态'))
 except (OSError,ValueError):raise ValueError(('模型服务' if ai else 'DTK')+'未响应或返回无效数据')
 if isinstance(x,dict) and x.get('success')==False:raise ValueError(str(x.get('error',{}).get('code','请求失败')))
 return x if ai or 'success' not in x else x['data']
def api(route,body=None):
 x=request('/api/v1/'+route,body)
 if not x.get('task_id'):return x
 for i in range(60):
  time.sleep(min(3,.6+i*.3))
  t=request('/api/v1/tasks/'+url.quote(str(x['task_id']),safe=''))
  if t['state']=='done':return t['data']
  if t['state'] in ('failed','cancelled','canceled'):raise ValueError(str((t.get('error') or {}).get('code','任务失败')))
 raise ValueError('DTK 任务等待超时')
def cmd(*args,timeout=10):
 if not docker.exists():raise ValueError('未安装 Docker Desktop')
 try:r=subprocess.run([str(docker),*args],cwd=deploydir,capture_output=True,timeout=timeout,creationflags=0x08000000)
 except subprocess.TimeoutExpired:raise ValueError('Docker 超时，请检查 WSL2 和虚拟机平台')
 if r.returncode:raise ValueError('Docker 命令失败，请检查 Linux 引擎和网络。'+r.stderr.decode('utf8','replace')[-180:])
def setup():
 deploydir.mkdir(exist_ok=True)
 if not (deploydir/'docker/compose.yml').exists():
  with zipfile.ZipFile(ROOT/'dtk.zip') as z:z.extractall(deploydir)
 f=deploydir/'.env'
 if not f.exists():
  p,r=secrets.token_hex(24),secrets.token_hex(24)
  with f.open('x') as out:out.write(f'DTK_SECRET_KEY={secrets.token_hex(48)}\nPOSTGRES_PASSWORD={p}\nREDIS_PASSWORD={r}\nDTK_DATABASE_URL=postgresql+asyncpg://dtk:{p}@postgres:5432/dtk\nDTK_REDIS_URL=redis://:{r}@redis:6379/0\nDTK_BROWSER_RPC_URL=http://browser-rpc:9000\nDTK_DOWNLOADER_URL=http://downloader:9100\n')
 return ['compose','-p','yingyan'+__import__('hashlib').sha256(str(deploydir).encode()).hexdigest()[:10],'-f','docker/compose.yml','--profile','browser','--profile','downloader']
def deploy():
 args=setup();cmd(*args,'config','--quiet');cmd('info','--format','{{.ServerVersion}}');cmd(*args,'up','-d','--build',timeout=3600)
 return dict(message='已请求启动，请检查服务并从本机 Docker 的 api 日志获取初始化令牌')
def probe(mode):
 if mode=='model':
  x=request('/models',ai=True,timeout=12)
  return dict(message='模型目录可访问，具体推理能力需实际分析验证' if x.get('data') else '未返回模型列表')
 lines=[]
 for p in ['/healthz','/readyz','/api/v1/system/status','/api/v1/system/capabilities','/openapi.json']:
  try:
   d=request(p,auth=p.startswith('/api'),timeout=3)
   if p.endswith('capabilities') and not any('search' in str(e) and 'post' in str(e) for e in d.get('tiktok',[])):raise ValueError('DTK 未声明 TikTok 作品搜索')
   if p.endswith('json') and not any(k.endswith('/search/posts') for k in d['paths']):raise ValueError('未找到搜索路由')
   lines.append(p+' 可访问')
  except Exception as e:lines.append(p+' '+str(e))
 return dict(message=' ｜ '.join(lines)+'。身份由实际搜索结果验证。')

