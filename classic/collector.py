from app import *
import secrets,shutil
def bridge(b):
 put('heartbeat',time.time())
 if any(k in b for k in ('take','poll','asset')):
  import assets
  return assets.command(b)
 if 'chat'in b:
  put('chat',b['chat'])
  sql("update jobs set state='暂停',note='任务心跳超时' where state='执行中' and ts<?",(time.time()-150,))
  cap=setting('cap',4)-one("select count(*) from jobs where state='执行中'")
  jobs=[] if setting('pause') else allq("select * from jobs where state='等待' and ts<=? order by tries,id limit ?",time.time(),max(0,cap))
  for j in jobs:sql("update jobs set state='执行中',ts=?,tries=tries+1 where id=?",(time.time(),j['id']))
  for j in jobs:
   j['lease']=uuid.uuid4().hex;put('lease'+str(j['id']),j['lease'])
  return dict(jobs=jobs)
 j=allq('select * from jobs where id=?',b['id'])
 if not j:return dict(pause=True)
 j=j[0]
 if j['state']!='执行中' or b.get('lease')!=setting('lease'+str(j['id'])):return dict(pause=True)
 new=dups=0
 for r in b.get('rows',[]):
  v=r['url'].split('/')[-1]
  existing=one('select count(*) from video where id=?',v)
  if not isinstance(r.get('metrics'),dict):continue
  ingest(j['p'],j['q'],r)
  if not one('select count(*) from video where id=? and url=?',v,r['url']):continue
  sql("update hit set lang=? where v=? and p=? and q=?",(j['lang'],v,j['p'],j['q']))
  sql('insert or ignore into matches values(?,?,?,?)',(v,j['p'],j['q'],j['lang']))
  if sql("insert or ignore into seen values(?,?)",(j['id'],v)).rowcount:
   new+=1-existing;dups+=existing
 sql("update jobs set added=coalesce(added,0)+?,dups=coalesce(dups,0)+?,errors=errors+? where id=?",(new,dups,int(bool(b.get('error') or b.get('stop'))),j['id']))
 state='已采样' if b.get('done') else '执行中'
 note=b.get('stop') or b.get('error','')
 if b.get('stop'):put('pause',note);put('cap',1)
 if b.get('error'):put('cap',max(1,setting('cap',4)-1))
 if note or setting('pause'):state='全局暂停' if setting('pause') else '等待' if j['tries']<3 else '失败'
 sql('update jobs set state=?,n=?,ts=?,note=? where id=?',(state,b.get('n',j['n']),time.time()+(30*j['tries'] if state=='等待' else 0),note,j['id']))
 return dict(pause=setting('pause'))


def status():
 if setting('bridgeError'):return setting('bridgeError')
 if time.time()-setting('heartbeat',0)<70:return '达人精灵 · 研究桥在线'
 if time.time()-setting('badPair',0)<75:return '研究桥配对不符，请加载本机版本'
 return '等待 Chrome 研究桥连接'

def start(server):
 with lock,db:put('bridgeError','')
 try:
  folder=Path('bridge')
  if not folder.exists():
   shutil.copytree(ROOT/'bridge',folder)
  worker=folder/'worker.js'
  body=worker.read_text(encoding='utf-8-sig')
  if 'PAIR_ON_INSTALL' in body:
   body=body.replace('PAIR_ON_INSTALL',secrets.token_hex(24))
   worker.write_text(body,encoding='utf8')
  key=re.search("'X-Bridge':'([0-9a-f]{32,64})'",body)
  if not key:raise ValueError('研究桥未配对')
  if json.loads((folder/'manifest.json').read_text('utf-8-sig'))['version']=='1.0':
   for name in ('worker.js','download.js','manifest.json'):
    path=folder/name
    if not path.with_suffix('.v1.bak').exists():shutil.copy2(path,path.with_suffix('.v1.bak'))
    tmp=folder/(name+'.new')
    tmp.write_text((ROOT/'bridge'/name).read_text('utf-8-sig').replace('PAIR_ON_INSTALL',key[1]),'utf8')
    os.replace(tmp,path)

  class Receiver(BaseHTTPRequestHandler):
   def log_message(self,*a):pass
   def do_POST(self):
    origin=self.headers.get('Origin','')
    if self.path!='/bridge' or self.headers.get('Host')!='127.0.0.1:17846' or not re.fullmatch('chrome-extension://[a-p]{32}',origin):return self.send_error(403)
    if not secrets.compare_digest(self.headers.get('X-Bridge','').encode(),key[1].encode()):
     with lock,db:put('badPair',time.time())
     return self.send_error(403)
    try:
     n=int(self.headers['Content-Length'])
     if not 0<n<=33554432:return self.send_error(413)
     b=json.loads(self.rfile.read(n))
     with lock,db:
      result=dump(bridge(b)).encode()
    except Exception:
     traceback.print_exc()
     return self.send_error(400)
    self.send_response(200)
    self.send_header('Content-Type','application/json')
    self.send_header('Content-Length',str(len(result)))
    self.end_headers()
    self.wfile.write(result)
  listener=server(('127.0.0.1',17846),Receiver)
  threading.Thread(target=listener.serve_forever,daemon=True).start()
 except Exception as e:
  traceback.print_exc()
  with lock,db:put('bridgeError','研究桥端口被占用，请关闭旧版再重启' if getattr(e,'winerror',0) in (10048,10013) else '研究桥启动失败，请检查启动日志')
