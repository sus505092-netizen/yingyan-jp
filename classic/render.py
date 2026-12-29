from app import *
import queue,math,materials,clips
waiting={}
guard=threading.Lock()
def record(k,msg):
 sql("update renders set status=? where doc=? and i=?",(msg,*k))
 aid=setting('attempt'+str(k))
 if aid:
  sql("update attempts set phase=?,changed=? where id=?",(msg,now(),aid))
  sql("insert into attempt_events values(?,?,?)",(aid,now(),msg))
def status(k,msg):
 with lock,db:record(k,msg)

def watch_process(pr,deadline):
 # No blocking read without a deadline, including a partial line on stdout.
 lines=queue.Queue()
 def reader():
  try:
   for line in pr.stdout:lines.put(line)
  finally:lines.put(None)
 threading.Thread(target=reader,daemon=True).start()
 while True:
  try:line=lines.get(timeout=max(.1,min(330,deadline-time.monotonic())))
  except queue.Empty:
   pr.kill()
   raise ValueError('浏览器进程超时，请先核对平台状态')
  if line is None:return
  yield line

def resume_observation(k,task,delay):
 # A read-only follow-up never re-enters the creation branch.
 def poll():
  with lock:
   if task.get('attempt')!=setting('attempt'+str(k)) or not one("select count(*) from renders where doc=? and i=? and file is null and status like '平台任务%'",*k):return
  if time.time()>=task['until']:
   status(k,'已确认，等待超时，请检查回传，禁止重提');return
  if not guard.acquire(False):
   resume_observation(k,task,20);return
  execute(k,task)
 timer=threading.Timer(delay,poll)
 timer.daemon=True
 timer.start()
def manual_login():
 if not guard.acquire(False):raise ValueError('Symphony 正忙，请在当前任务结束后登录')
 child=None
 try:
  child=subprocess.Popen([str(ROOT/'node.exe'),str(ROOT/'symphony.cjs')],stdin=subprocess.PIPE,stdout=subprocess.PIPE,encoding='utf8',creationflags=0x08000000)
  child.stdin.write(dump(dict(login=True))+'\n')
  child.stdin.close()
  line=next(watch_process(child,time.monotonic()+130),None)
  if not line:raise ValueError('专用 Chrome 未返回页面状态')
  info=json.loads(line)
  if info.get('state')!='手动窗口':
   raise ValueError(public_error(info.get('reason','专用窗口尚未就绪')))
 except Exception:
  if child:
   try:child.wait(timeout=10)
   except subprocess.TimeoutExpired:child.kill();child.wait()
  guard.release()
  raise
 def wait_login():
  try:child.wait(timeout=990)
  except subprocess.TimeoutExpired:child.kill()
  finally:guard.release()
 try:threading.Thread(target=wait_login,daemon=True).start()
 except Exception:
  child.kill();guard.release()
  raise
 return dict(message=info['message'])
def cached_preferences(old):
 # Only the last inspected session can attest a selected or disabled model.
 # In particular, older builds inferred a lock from decorative menu icons.
 if not isinstance(old,dict) or not isinstance(old.get('models'),list):return {}
 if not old.get('choices') or not old.get('values'):return {}
 return dict(old,models=[dict(m,reason='',availability='unverified') for m in old['models'] if isinstance(m,dict) and m.get('name')])
def verified_preferences(info,want):
 selected=info.get('values',{}).get('model')
 rows=[m for m in info.get('models',[]) if m.get('name')==selected]
 if not selected or (want.get('model') and want['model']!=selected) or len(rows)!=1 or rows[0].get('availability')!='verified' or rows[0].get('reason'):
  raise ValueError('未核实网页选择的模型，保留原有配置，请重试')
 return dict(info,at=now())
def preferences(b):
 if b.get('manualLogin') is True:return manual_login()
 with lock:old=json.loads(setting('studioOptions','{}'))
 if b.get('read'):return cached_preferences(old)
 if not guard.acquire(False):raise ValueError('浏览器正在处理其他操作')
 try:
  want=b.get('values',old.get('values',{}))
  r=subprocess.run([str(ROOT/'node.exe'),str(ROOT/'symphony.cjs')],input=dump(dict(options=True,values=want))+'\n',capture_output=True,encoding='utf8',creationflags=0x08000000,timeout=160)
  if not r.stdout.strip():raise ValueError('请关闭占用工作台的 Symphony 专用窗口后重试')
  msg=json.loads(r.stdout.splitlines()[-1])
  if 'info' not in msg:raise ValueError(msg.get('reason',msg['state']))
  result=verified_preferences(msg['info'],want)
  with lock,db:put('studioOptions',dump(result))
  return result
 except subprocess.TimeoutExpired:
  raise ValueError('同步 Symphony 参数超时，未确认模型，请检查创作页后重试')
 finally:guard.release()
def duration_of(text):
 return float(re.findall(r'^.+–([\d.]+)秒$',text,re.M)[-1])
def finish(file,tail,values,prompt):
 check(file,tail,values)
 if prompt.startswith('{'):
  target=json.loads(prompt)['参数'].get('成片秒')
  if target is None:return
 elif '【任务目标】' in prompt:target=duration_of(prompt)
 else:return
 if target>=values['seconds']:return
 out=file.with_name(file.stem+'-trim.mp4')
 clips.run('ffmpeg','-v','error','-y','-i',str(file),'-t',str(target),'-c:v','libx264','-preset','veryfast','-pix_fmt','yuv420p','-c:a','aac','-movflags','+faststart',str(out))
 check(out,tail,dict(values,seconds=target))
 raw=D/'original-renders'
 raw.mkdir(exist_ok=True)
 # Preserve original if disk space prevents exporting the derivative.
 import shutil
 shutil.copy2(file,raw/file.name)
 os.replace(out,file)
def _fit_narration(text):
 # Work in 0.1ms ticks, matching the rendered timeline. Move only output
 # boundaries. The shot, spoken words and all reference timecodes stay paired.
 spans=re.split(r'(?=^\d+(?:\.\d+)?–\d+(?:\.\d+)?秒$)',text,flags=re.M)
 shots=spans[1:]
 lines=[re.search(r'^口播：(.+)$',part,re.M)[1].strip() for part in shots]
 if all(line=='无' for line in lines):
  if not re.search('全片静音|待确认|待核实|未转写|待转写',text):
   text=re.sub('^【声音设计】.*$', '【声音设计】无口播，仅保留分镜指定的环境声与动作声。',text,flags=re.M)
  return text
 # Respect a manually edited voice in a formerly unvoiced draft.
 spans[0]=re.sub(r'^【声音设计】.*(?:全片静音|无口播|不配旁白|无旁白|不加人声|无人声).*$',
                 '【声音设计】按分镜自然讲述日语台词，保留动作声和环境底声。',spans[0],flags=re.M)
 for i,line in enumerate(lines):
  if line!='无':
   shots[i]=re.sub(r'^声音：(?:无台词|无口播|不加人声|静音|仅保留轻微环境声).*$',
                   '声音：日语台词贴合动作，保留环境底声。',shots[i],flags=re.M)
 ends=[round(float(part.split('秒',1)[0].split('–')[1])*10000) for part in shots]
 widths=[b-a for a,b in zip([0]+ends,ends)]
 def minimum(line,width):
  if line=='无':return min(width,1500)
  return 5500 if len(line)<=5 else 1250*len(line)
 needs=[minimum(line,width) for line,width in zip(lines,widths)]
 if all(need<=width for need,width in zip(needs,widths)):
  return spans[0]+''.join(shots)
 # A terminal full stop is not a spoken character. Drop it only on the
 # submission copy, and only if all available slack has already been used.
 remaining=sum(needs)
 for i in sorted(range(len(lines)),key=lambda i:-needs[i]):
  if remaining<=ends[-1]:break
  if lines[i].endswith('。') and len(lines[i])>5:
   shorter=lines[i][:-1]
   need=minimum(shorter,widths[i])
   remaining-=needs[i]-need
   needs[i]=need
   shots[i]=re.sub(r'^口播：.*$',lambda m:'口播：'+shorter,shots[i],flags=re.M)
 if remaining>ends[-1]:
  raise ValueError('所选时长无法自然说完本段日语口播，请加长视频或精简台词后重试。')
 # During reflow allow for subtraction rounding in downstream float readers,
 # without rejecting a script which fits exactly.
 if remaining+len(lines)<=ends[-1]:
  needs=[need+int(line!='无') for need,line in zip(needs,lines)]
  remaining=sum(needs)
 def stamp(t):
  return f'{t/10000:.4f}'.rstrip('0').rstrip('.')
 start=0
 for i,(end,need) in enumerate(zip(ends,needs)):
  remaining-=need
  # Stay as close as possible to this cut while reserving later lines.
  stop=min(max(end,start+need),ends[-1]-remaining)
  shots[i]=stamp(start)+'–'+stamp(stop)+'秒'+shots[i].split('秒',1)[1]
  start=stop
 return spans[0]+''.join(shots)

def direct_timeline(text,v):
 # Source offsets belong to the uploaded clip. Only the output clock scales.
 sec=v['seconds']
 if type(sec) not in (int,float) or not math.isfinite(sec) or sec<=0:
  raise ValueError('目标时长无效')
 import creation
 creation.validate([text])
 total=duration_of(text)
 def at(t):
  return f'{float(t)*sec/total:.4f}'.rstrip('0').rstrip('.')
 def shot(m):
  lo,hi=at(m[1]),at(m[2])
  if float(lo)>=float(hi):raise ValueError('目标时长过短，合并短镜头后重试')
  return lo+'–'+hi+'秒'
 text=re.sub(r'^(\d+(?:\.\d+)?)–(\d+(?:\.\d+)?)秒$',shot,text,flags=re.M)
 text=re.sub(r'成片[\d.]+s',f'成片{sec:g}s',text)
 text=text.replace('9:16',v['ratio'])
 if v['ratio']!='9:16':text=text.replace('竖屏','所选画幅')
 text=re.sub(r'1080\s*[×xX*]\s*1920',v['resolution'],text)
 text+=f'\n【成片节奏】全长{sec:g}秒。以分镜秒数为准，参考片内时间只定位动作。用起势、接触与收势分配时长，不定格补时。'
 if not v['audio']:
  text=re.sub('^【声音设计】.*$', '【声音设计】静音，不生成音轨。',text,flags=re.M)
  text=re.sub(r'^口播：.*$','口播：无',text,flags=re.M)
  text=re.sub(r'^声音：.*$','声音：静音',text,flags=re.M)
 else:
  text=_fit_narration(text)
 return text
def adapt(text,v):
 if '【导演构想】' in text:return direct_timeline(text,v)
 sec=v['seconds']
 if '【任务目标】' in text:
  need=duration_of(text)
  if sec<need or sec>15:raise ValueError(f'请选择至少 {need:g} 秒且不超过15秒的平台档位')
  if sec>need:text+=f'\n{need:g}s 后保持末帧静止至平台时长，尾部静音，不增加动作。'
  sec=15
 if '【任务目标】' not in text:text=re.sub(r'^(\d+(?:\.\d+)?)–(\d+(?:\.\d+)?)秒$',lambda m:'–'.join(f'{float(n)*sec/15:.2f}'.rstrip('0').rstrip('.') for n in m.groups())+'秒',text,flags=re.M)
 text=re.sub(r'(?<![\d.])15秒',f'{sec}秒',text).replace('9:16',v['ratio'])
 text=re.sub(r'1080\s*[×xX*]\s*1920',v['resolution'],text)
 if v['ratio']!='9:16':text=text.replace('竖屏','画幅')
 if '【任务目标】' not in text and v['audio'] and re.search('^口播：.*[ぁ-んァ-ン]',text,re.M):
  text=re.sub('^【声音设计】.*$', '【声音设计】仅在标有日语台词的镜头说话，其他镜头保留动作声。',text,flags=re.M)
 if not v['audio']:
  text=text.replace('全程本土真人日语','无音轨')
  text=re.sub('^【声音设计】.*$', '【声音设计】静音，不生成音轨。',text,flags=re.M)
 if not v['audio']:text=re.sub(r'^(口播|声音)：.*$',r'\1：静音，不生成声音',text,flags=re.M)
 return text
def check(file,tail,values):
 def run(*args):return subprocess.check_output(args,creationflags=0x08000000,timeout=120,stderr=subprocess.PIPE)
 meta=json.loads(run('ffprobe','-v','error','-show_format','-show_streams','-of','json',str(file)))
 vs=next(x for x in meta['streams'] if x['codec_type']=='video')
 w,h=map(int,values['ratio'].split(':'))
 if min(vs['width'],vs['height'])!=int(values['resolution'].rstrip('p')):raise ValueError('成片分辨率不符')
 if values['audio']!=any(x['codec_type']=='audio' for x in meta['streams']):raise ValueError('成片音轨与设置不符')
 if abs(float(meta['format']['duration'])-values['seconds'])>.15 or abs(vs['width']/vs['height']-w/h)>.02 or 'mp4' not in meta['format']['format_name']:raise ValueError('成片时长、比例或格式不符合要求')
 run('ffmpeg','-v','error','-xerror','-i',str(file),'-f','null','-')
 extract_tail(file,tail)

def extract_tail(file,tail):
 # Decode to the last frame of the actual trimmed output. Never reuse a stale JPEG.
 tmp=tail.with_name(uuid.uuid4().hex+'.jpg')
 try:
  clips.run('ffmpeg','-v','error','-xerror','-i',str(file),'-map','0:v:0','-an','-update','1','-fps_mode','passthrough','-q:v','2',str(tmp))
  with materials.Image.open(tmp) as image:
   image.load()
   if image.format!='JPEG' or min(image.size)<2:raise ValueError('末帧无法读取')
  os.replace(tmp,tail)
 finally:tmp.unlink(missing_ok=True)

def prior_segment(doc,i):
 label=chr(64+i)+' 段'
 rows=allq('select status,file,tail from renders where doc=? and i=?',doc,i-1)
 if not rows:raise ValueError(f'请先生成同一版本 #{doc} 的 {label}')
 row=rows[0]
 if row['status']!='已校验' or not row['file']:
  raise ValueError(label+' · '+row['status']+'，请等待成片回传或查看该段记录')
 if not (D/row['file']).is_file():raise ValueError(label+' 成片在本机缺失，请恢复对应 MP4')
 return row

def continuity(doc,i):
 with lock:row=prior_segment(doc,i)
 file=D/row['file']
 tail=file.with_suffix('.jpg')
 extract_tail(file,tail)
 with lock,db:
  if prior_segment(doc,i)['file']!=row['file']:raise ValueError('上段成片已变化，请重试')
  sql('update renders set tail=? where doc=? and i=?',(tail.name,doc,i-1))
 return tail.name

def direct_answer(task,quote):
 if task.get('direct') is not True:return None
 cost=quote.get('cost','')
 if not isinstance(cost,str) or not re.fullmatch(r'[0-9]+ 积分',cost):return 'cancel'
 if quote.get('values')!=task['values'] or quote.get('model')!=task['values']['model']:return 'cancel'
 return 'confirm' if int(cost.split()[0])<=task['maxCredits'] else 'cancel'

def execute(k,task):
 sent=task.get('recover',False)
 try:
  if not sent:
   status(k,'校验视频与参考图')
   upload=gather_media(k,task)
   task['media']=upload
   status(k,'后台连接 Symphony')
  file=D/(uuid.uuid4().hex+'.mp4');task['file']=str(file.resolve())
  node=ROOT/'node.exe'
  with subprocess.Popen([str(node),str(ROOT/'symphony.cjs')],stdin=subprocess.PIPE,stdout=subprocess.PIPE,encoding='utf8',creationflags=0x08000000) as pr:
   def reply(s):pr.stdin.write(s+'\n');pr.stdin.flush()
   reply(dump(task))
   terminal=False;next_poll=None
   for line in watch_process(pr,time.monotonic()+1100):
    d=json.loads(line);s=d['state']
    if s=='稍后核对':
     terminal=True
     follow=dict(recover=True,observe=True,prompt=task['prompt'],values=task['values'],eta=d.get('eta'),until=task.get('until',time.time()+d['seconds']),attempt=task.get('attempt'))
     status(k,'平台任务 · 等待回传，其他段可提交')
     next_poll=(k,follow,min(240,max(60,d['seconds']//25)))
     break
    if s=='已验证上传':
     with lock,db:
      put('upload'+str(k),dump(dict(at=now(),file=Path(upload[1]['path']).name,sha=upload[1]['hash'],labels=d['labels'])))
      record(k,s)
    elif s=='待确认':
     answer=direct_answer(task,d)
     q=queue.Queue(1)
     with lock,db:
      put('quote'+str(k),dump(dict(cost=d['cost'],model=d['model'],values=d['values'],eta=d.get('eta'),at=now())))
      if answer is None:waiting[k]=q;record(k,s+' · '+d['cost'])
     if answer is None:
      try:answer=q.get(timeout=300)
      except queue.Empty:answer='cancel'
      waiting.pop(k,None)
     elif answer=='cancel':
      terminal=True;status(k,'暂停 · 报价上涨或参数变化，未提交。请刷新模型与报价')
      reply('cancel')
      continue
     if answer=='confirm':
      status(k,'提交中，请勿重复生成');sent=True
     else:terminal=True;status(k,'已取消')
     reply(answer)
    elif s=='候选成片':
     options=[]
     for i in range(d['count']):
      target=Path(str(file)+'.'+str(i)+'.mp4')
      finish(target,target.with_suffix('.jpg'),task['values'],task['prompt'])
      options.append(target.name)
     try:pr.wait(timeout=15)
     except subprocess.TimeoutExpired:pr.kill()
     with lock,db:
      put('matches'+str(k),dump(options))
      record(k,'存在同指令任务，请选择已校验的成片')
     return
    elif s=='下载完成':
     try:pr.wait(timeout=15)
     except subprocess.TimeoutExpired:pr.kill()
     status(k,'校验回传成片')
     tail=file.with_suffix('.jpg');finish(file,tail,task['values'],task['prompt'])
     with lock,db:
      sql("update renders set file=?,tail=? where doc=? and i=?",(file.name,tail.name,*k))
      record(k,'已校验')
     return
    elif s=='暂停':terminal=True;status(k,('已确认，须人工核对，禁止重提 ' if sent else '暂停 ')+public_error(d['reason']))
    else:status(k,s)
   try:exitcode=pr.wait(timeout=15)
   except subprocess.TimeoutExpired:pr.kill();raise ValueError('浏览器未正常关闭')
   if exitcode or not terminal:raise ValueError('浏览器组件异常退出')
   if next_poll:resume_observation(*next_poll)
 except Exception as e:status(k,('已确认，须人工核对，禁止重提 ' if sent else '暂停 ')+public_error(e))
 finally:waiting.pop(k,None);guard.release()
def jm_adapt(text,v):
 if '【导演构想】' in text:return direct_timeline(text,v)
 # Keep the original reference offsets, rescale only the output timeline.
 sec=v['seconds']
 if '【任务目标】' not in text:return adapt(text,v)
 total=duration_of(text)
 if total<=0:raise ValueError('时间轴无效')
 def scale(t):
  return f'{float(t)*sec/total:.4f}'.rstrip('0').rstrip('.')
 text=re.sub(r'^(\d+(?:\.\d+)?)–(\d+(?:\.\d+)?)秒$',lambda m:scale(m[1])+'–'+scale(m[2])+'秒',text,flags=re.M)
 text=re.sub(r'成片[\d.]+s',f'成片{sec}s',text)
 text=text.replace('9:16',v['ratio'])
 if v['ratio']!='9:16':text=text.replace('竖屏','画幅')
 text=re.sub(r'1080\s*[×xX*]\s*1920',v['resolution'],text)
 return text+f"\n成片 {sec} 秒，{v['ratio']}，{v['resolution']}。参考片内时间仅用于定位动作，按成片分镜时间控制节奏。"
jm_marker=object()
def gather_media(k,task):
 raw=task.pop('items')
 if task.get('linked'):
  if not k[1] or raw[-1].get('role')!='衔接帧':raise ValueError('衔接素材与分段不匹配')
  if not task.get('jimeng'):status(k,'正在核验上段成片并提取衔接帧')
  raw[-1]['file']=continuity(*k)
 upload=[]
 for index,x in enumerate(raw):
  if index==1 or x.get('video'):
   src=D/(x.get('video') or '')
   if not src.is_file():raise ValueError('原视频文件不存在')
   if index==1:
    if src.resolve()!=(D/task['source']).resolve():raise ValueError('原片与任务不匹配')
    info=clips.prepare(src,k[1])
   else:info=clips.prepare(src,0)
   f=D/info['file']
   clips.probe(f,True)
   upload.append(dict(kind='video',path=str(f.resolve()),seconds=info['seconds'],hash=info['hash']))
  else:
   f=D/x['file']
   with materials.Image.open(f) as im:
    if im.format not in ('PNG','JPEG','WEBP') or getattr(im,'is_animated',False):raise ValueError('商品或人物图格式不支持')
    im.verify()
   upload.append(dict(kind='image',path=str(f.resolve()),hash=clips.digest(f)))
 return upload
def segment_text(text,i,items):
 if i and items[-1].get('role')!='衔接帧':
  text=re.sub(r'承接前段末帧：[^\n]*','按本段参考视频的起始姿态独立开始。',text)
  text=text.replace('承接上一段末帧中的动作、光线和人物位置。','按本段参考视频的起始姿态独立开始。')
  return text.replace('原片关键帧','原片连续片段').replace('本段关键帧','本段视频片段')
 return text.replace('原片关键帧','原片连续片段').replace('本段关键帧','本段视频片段')+(f'\n参考{len(items)}：上段真实末帧，必须承接人物姿态、场景和镜头。' if i else '')

def action(path,b):
 if path=='/symphonyJSON':
  import creation,sym_json
  text=b['text'];i=int(b['i']);doc=int(b['doc'])
  creation.validate([text])
  with lock,db:
   d=allq('select v,p from drafts where id=?',doc)[0]
   items=materials.action(dict(doc=doc,v=d['v'],p=d['p']))['items']
  if i and b.get('linked') is True:items.append(dict(role='衔接帧'))
  values=b.get('values')
  if not values:raise ValueError('请先同步 Symphony 模型参数')
  return dict(prompt=sym_json.encode(adapt(segment_text(text,i,items),values),values,items))

 if path in ('/jimeng','/jimengWeb'):
  import jimeng
  web=path=='/jimengWeb'
  m,values=jimeng.validate(b,web)
  if web and b.get('setup') is True:return jimeng.web_prepare(m,values,b)
  if web and b.get('allowUpload') is not True:raise ValueError('请确认上传')
  task=action('/prepare',dict(b,_jm=jm_marker,_settings=values))
  k=int(b['doc']),int(b['i'])
  media=gather_media(k,task)
  if web:return jimeng.web_prepare(m,values,b,task,media)
  return jimeng.save(k,task,media,m)
 if path=='/prepare':
  import director
  draft=allq('select v,p from drafts where id=?',int(b['doc']))[0]
  report=director.report_for(dict(draft,doc=b['doc']))
  if report.get('一致') is False:raise ValueError('商品资料或参考文件已变化，请重新生成指令')

 if path=='/parameters':return preferences(b)
 with lock,db:
  if path=='/records':
   rows=allq('select r.*,p.name from renders r join drafts d on r.doc=d.id join products p on p.id=d.p order by r.rowid desc')
   for r in rows:r.update(matches=json.loads(setting('matches'+str((r['doc'],r['i'])),'[]')),upload=json.loads(setting('upload'+str((r['doc'],r['i'])),'null')),**json.loads(setting('quote'+str((r['doc'],r['i'])),'{}')),label=chr(r['i']+65),ready=(r['doc'],r['i']) in waiting)
   return rows
  k=int(b['doc']),int(b['i']);doc,i=k
  if path=='/confirm':
   if k not in waiting:raise ValueError('确认已过期')
   waiting.pop(k).put_nowait('confirm' if b.get('ok') is True else 'cancel')
   return {}
  d=allq('select * from drafts where id=?',doc)[0];parts=json.loads(d['doc'])
  if path=='/prepare' and report.get('directParts'):parts=report['directParts']
  import creation
  creation.validate(parts)
  if not 0<=i<len(parts):raise ValueError('分段无效')
  prev=allq('select * from renders where doc=? and i=?',*k)
  if path=='/retrieve':
   q=json.loads(setting('quote'+str(k),'{}'))
   if not prev or prev[0]['file'] or not q.get('values') or not prev[0]['status'].startswith(('中断','已确认','存在同指令')):raise ValueError('此记录不能重复取回')
   if 'pick' in b:
    name=b['pick']
    if name not in json.loads(setting('matches'+str(k),'[]')):raise ValueError('成片与任务不符')
    tail=Path(name).with_suffix('.jpg').name
    if not (D/name).is_file() or not (D/tail).is_file():raise ValueError('候选文件不完整')
    if allq('select doc from renders where file=?',name):raise ValueError('候选已被绑定')
    sql("update renders set file=?,tail=? where doc=? and i=?",(name,tail,*k))
    record(k,'已校验')
    return {}
   prompt=setting('sentPrompt'+str(k)) or adapt(parts[i],q['values'])
   if not guard.acquire(False):raise ValueError('浏览器正在使用')
   try:
    status(k,'核对平台记录')
    threading.Thread(target=execute,args=(k,dict(recover=True,prompt=prompt,values=q['values'],eta=q.get('eta'),attempt=setting('attempt'+str(k)))),daemon=True).start()
   except Exception:
    guard.release()
    raise
   return {}
  isjm=b.get("_jm") is jm_marker
  if not isjm and prev and (prev[0]['file'] or not prev[0]['status'].startswith(('暂停','已取消','等待手动'))):raise ValueError('本段已有任务，请核对生成记录')
  items=materials.action(dict(doc=doc,v=d['v'],p=d['p']))['items']
  if re.findall(r'参考(\d+)：',parts[i])!=[str(n+1) for n in range(len(items))]:raise ValueError('请重新生成指令以匹配素材顺序')
  if not one('select media from video where id=?',d['v']):raise ValueError('原片缓存不可用')
  source=one('select media from video where id=?',d['v'])
  if items[1].get('video')!=source:raise ValueError('视频任务不匹配')
  linked=i>0 and b.get('linked') is True
  if linked:
   prior_segment(doc,i)
   items.append(dict(role='衔接帧'))
  values=b.get('values')
  if isjm:
   values=b['_settings']
  elif not values or values!=json.loads(setting('studioOptions','{}')).get('values'):raise ValueError('请同步最新模型参数')
  direct=b.get('direct') is True
  limit=b.get('maxCredits')
  if direct and (type(limit) is not int or limit<0 or json.loads(setting('studioOptions','{}')).get('cost')!=str(limit)+' 积分'):
   raise ValueError('报价已变更，请刷新模型与报价')
  text=segment_text(parts[i],i,items)
  if '技术草稿·待复核' in text:raise ValueError('请先完成镜头语义复核，不能提交技术草稿')
  text=jm_adapt(text,values) if isjm else adapt(text,values)
  if len(text)>3500:raise ValueError('请为时长调整及衔接说明预留字符')
  if isjm:return dict(jimeng=True,linked=linked,prompt=text,items=items,source=source,values=values)
  import sym_json
  text=sym_json.encode(text,values,items)
  if direct and b.get('preview')!=text:raise ValueError('预览与提交正文不一致，请重新载入当前段')
  import hashlib
  intent=hashlib.sha256(json.dumps([text,items,values],sort_keys=True).encode()).hexdigest()
  history=allq("select id,phase from attempts where intent=? order by rowid desc",intent)
  prior=next((r for r in history if not r['phase'].startswith(('暂停','已取消'))),None)
  if prior:
   if prior['phase']!='已校验':raise ValueError('同一生成请求仍在处理或需核对，请先检查生成记录')
   if b.get('repeat')!=prior['id']:return dict(repeat=prior['id'])
  aid=uuid.uuid4().hex
  # Unique metadata is included only in the actual website submission.
  body=json.loads(text);body['任务编号']=aid
  text=json.dumps(body,ensure_ascii=False,separators=(',',':'))
  if len(text.encode('utf-16-le'))//2>3500:raise ValueError('加入回传编号后超过3500字符，请精简原稿')
  if not guard.acquire(False):raise ValueError('网页正在操作，当前段可独立编辑，请稍后再提交')
  try:
   put('attempt'+str(k),aid)
   sql('insert into attempts values(?,?,?,?,?,?,?,?,?)',(aid,doc,i,intent,now(),dump(dict(values=values,linked=linked)),limit,'打开网页',now()))
   sql('insert into attempt_events values(?,?,?)',(aid,now(),'打开网页'))
   put('matches'+str(k),'[]')
   put('sentPrompt'+str(k),text)
   put('upload'+str(k),'null')
   put('quote'+str(k),dump(dict(model=values['model'],values=values)))
   sql("insert or replace into renders values(?,?,'打开网页',null,null)",k)
   threading.Thread(target=execute,args=(k,dict(attempt=aid,linked=linked,prompt=text,items=items,source=source,values=values,direct=direct,maxCredits=limit)),daemon=True).start()
  except Exception:guard.release();raise
  return dict(message='正在上传素材并生成，请勿重复点击' if direct else '正在同步平台参数')

