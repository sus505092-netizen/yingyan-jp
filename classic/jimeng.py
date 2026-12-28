"""Only save a Jimeng draft. Generation and credit approval stay in Jimeng."""
import json,subprocess,threading,uuid,re,hashlib,os
from pathlib import Path
from urllib.parse import urlsplit
from app import D,db,lock,put,setting
cli=Path.home()/'bin'/'dreamina-canvas.exe'
busy=threading.Lock()
def call(*args):
 try:
  p=subprocess.run([str(cli),*args,'--format','json','--non-interactive'],capture_output=True,timeout=180,creationflags=0x08000000)
  r=json.loads(p.stdout.decode('utf-8-sig'))
 except (OSError,ValueError,subprocess.TimeoutExpired):
  raise ValueError('即梦 CLI 未响应，请先核对画布状态')
 if not r.get('ok'):
  err=r.get('error',{})
  raise ValueError('即梦：'+('请重新登录授权' if err.get('code')==3 else '命令执行失败，请在即梦核对操作记录'))
 return r['data']
def models(refresh=False,web=False):
 if not web and not call('auth','status').get('loggedIn'):raise ValueError('请先登录即梦 CLI')
 out=[]
 try:
  items=call('model','ls','--type','video',*(['--refresh'] if refresh else []))['items']
 except ValueError:
  if not web:raise
  items=json.loads(Path(__file__).with_name('jimeng_catalog.json').read_text(encoding='utf-8-sig'))
 for item in items:
  if not item['model'].startswith('seedance_'):continue
  for mode in item['modes']:
   if mode['name']!='m2v':continue
   flags={f['flag']:f for f in mode['flags']}
   if not any(t['mediaType']=='video' and t['max'] for t in mode['references']['types']):continue
   sizes=flags['--resolution']['values']
   dur=flags['--duration']
   secs=dur.get('values') or range(dur['min'],dur['max']+1,dur.get('step',1))
   out.append(dict(id=item['model'],name=item['displayName'],ratios=flags['--ratio']['values'],sizes=sizes,
     seconds=list(map(int,secs)),res=flags['--resolution'].get('defaultValue',sizes[0]),refs=mode['references'],limit=flags['--prompt']['maxLength']))
   break
 if not out:raise ValueError('即梦未返回兼容的多模态视频模型')
 return out

def validate(b,web):
 if type(b.get('free',False))!=bool or (b.get('free') and not web):raise ValueError('畅用模式只能在即梦网页核验')
 m=next((m for m in models(web=web) if m['id']==b.get('model')),None)
 if not m:raise ValueError('请刷新即梦模型')
 if type(b.get('seconds'))!=int or b['seconds'] not in m['seconds']:raise ValueError('时长超出当前模型范围')
 if b.get('ratio') not in m['ratios'] or b.get('resolution') not in m['sizes']:raise ValueError('比例或清晰度与模型不匹配')
 return m,dict(model=m['id'],ratio=b['ratio'],resolution=b['resolution'],seconds=b['seconds'],audio=True)

def check_refs(m,media):
 for t in m['refs']['types']:
  n=sum(x['kind']==t['mediaType'] for x in media)
  if not t['min']<=n<=t['max']:raise ValueError('参考素材数量超出模型限制：'+t['mediaType'])
 if len(media)>m['refs']['max']:raise ValueError('参考素材过多')
 for x in media:
  if not Path(x['path']).resolve().is_relative_to(D.resolve()):raise ValueError('参考文件不在工作台素材目录')

web_lock=threading.Lock()
proc=None
def web_prepare(m,values,b,task=None,media=None):
 global proc
 from app import ROOT
 payload=dict(values=dict(values,name=m['name']),free=b.get('free',False))
 if task:
  if b.get('allowUpload') is not True:raise ValueError('请先确认上传素材')
  check_refs(m,media)
  if len(task['prompt'])>m['limit']:raise ValueError('提示词超出模型限制')
  payload.update(media=media,prompt=task['prompt'])
 if not web_lock.acquire(False):raise ValueError('即梦窗口正在处理上一项操作')
 try:
  if proc is None or proc.poll() is not None:
   proc=subprocess.Popen([str(ROOT/'node.exe'),str(ROOT/'jimeng_web.cjs')],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
     stderr=subprocess.DEVNULL,encoding='utf-8',creationflags=0x08000000)
  proc.stdin.write(json.dumps(payload)+chr(10));proc.stdin.flush()
  import queue
  replies=queue.Queue(1)
  def receive(child):
   try:replies.put(child.stdout.readline())
   except Exception:replies.put('')
  threading.Thread(target=receive,args=(proc,),daemon=True).start()
  try:line=replies.get(timeout=220)
  except queue.Empty:
   proc.kill();proc=None
   return dict(manual=True,message='即梦通信超时，请核对官网已有素材，勿重复上传')
  return json.loads(line)
 except (OSError,ValueError):
  raise ValueError('即梦专用窗口已关闭或无法启动，请检查 Chrome 并重新打开')
 finally:web_lock.release()

def open_page(url):
 if urlsplit(url).netloc!='jimeng.jianying.com' or not url.startswith('https://jimeng.jianying.com/'):raise ValueError('即梦画布地址未通过校验')
 os.startfile(url)
def save(k,task,media,m):
 if not busy.acquire(False):raise ValueError('正在准备即梦画布，请勿重复操作')
 try:
  check_refs(m,media)
  text=task['prompt']
  if '{{' in text:raise ValueError('请移除指令中的手写画布引用')
  key='jimeng:'+hashlib.sha256(json.dumps([k,text,task['values'],[x['hash'] for x in media]],sort_keys=True).encode()).hexdigest()
  with lock:state=json.loads(setting(key,'{}'))
  def commit():
   with lock,db:put(key,json.dumps(state))
  if state.get('pending'):
   if state.get('url'):open_page(state['url'])
   raise ValueError('上次即梦操作结果未知，已停止自动重试。请在即梦画布核对项目和资源')
  def remote(operation,*args):
   state['pending']=operation
   commit()
   try:result=call(*args)
   except Exception:raise ValueError('即梦'+operation+'尚未确认，请先核对画布，未自动重试') from None
   state.pop('pending')
   return result
  if not state.get('done'):
   if not state:
    state=dict(pid=str(uuid.uuid4()),refs=[str(uuid.uuid4()) for _ in media],update=str(uuid.uuid4()),uploaded=0)
    commit()
   prompt=re.sub(r'参考(\d+)：',lambda x:x[0]+'{{res:'+state['refs'][int(x[1])-1]+'}} ',text)
   if len(prompt)>m['limit']:raise ValueError('绑定素材后超出提示词限制，请缩短指令')
   project=['--project-id',state['pid']]
   args=['node','create','video',*project,'--mode','m2v','--model',m['id'],'--resolution',task['values']['resolution'],'--duration',str(task['values']['seconds']),'--ratio',task['values']['ratio'],'--prompt',prompt,'--update-id',state['update']]
   call(*args,'--dry-run')
   if not state.get('url'):
    data=remote('创建画布','canvas','create',f'映研 #{k[0]} · {chr(65+k[1])}段',*project)
    projectInfo=data['project']
    if projectInfo['projectId']!=state['pid']:raise ValueError('画布编号不匹配')
    state['url']=projectInfo.get('webUrl') or data['webUrl']
    commit()
   for j in range(state['uploaded'],len(media)):
    data=remote('上传资源','resource','upload',*project,'--resource-id',state['refs'][j],'--file',media[j]['path'])
    if data.get('resource',data).get('resourceId')!=state['refs'][j]:raise ValueError('素材登记结果不匹配')
    state['uploaded']=j+1
    commit()
   remote('写入节点',*args)
   state['done']=True
   commit()
  open_page(state['url'])
  return dict(saved=True)
 finally:busy.release()
