from app import *
import hashlib,math
from PIL import Image,ImageChops,ImageStat
jobs={}
workers=ThreadPoolExecutor(2)
def run(*args,timeout=180):
 try:return subprocess.check_output(args,stderr=subprocess.PIPE,timeout=timeout,creationflags=0x08000000)
 except subprocess.TimeoutExpired:raise ValueError('媒体处理超时')
 except subprocess.CalledProcessError as e:raise ValueError('媒体解码失败 '+e.stderr.decode('utf8','replace')[:120])
def digest(path):
 with path.open('rb') as fp:return hashlib.file_digest(fp,'sha256').hexdigest()
def probe(path,strict=False):
 if not path.is_file():raise ValueError('原视频文件不存在，请重新获取')
 if mimetypes.guess_type(path.name)[0]!='video/mp4':raise ValueError('需要 MP4 视频')
 with path.open('rb') as f:header=f.read(64)
 if header[4:8]!=b'ftyp' or header[8:12] in (b'qt  ',b'avif',b'heic'):raise ValueError('文件头不是 MP4')
 meta=json.loads(run('ffprobe','-v','error','-show_format','-show_streams','-of','json',str(path)))
 vid=next((x for x in meta['streams'] if x['codec_type']=='video' and not x['disposition']['attached_pic']),None)
 audio=next((x for x in meta['streams'] if x['codec_type']=='audio'),None)
 if not vid or vid['codec_name'] in ('gif','png','webp','av1_still') or 'mp4' not in meta['format']['format_name'] or int(vid.get('nb_frames',0))<2:raise ValueError('无有效动态视频流')
 sec=max(float(x.get('duration',0)) for x in [meta['format'],vid,audio or {}])
 if not math.isfinite(sec) or sec<=0:raise ValueError('视频时长无效')
 if strict:
  if sec>15:raise ValueError('视频超过 15 秒')
  if vid['codec_name']!='h264' or (audio and audio['codec_name']!='aac'):raise ValueError('编码不符合 H.264 / AAC')
  run('ffmpeg','-v','error','-xerror','-i',str(path),'-map','0:v:0','-map','0:a:0?','-f','null','-')
 return dict(seconds=sec,codec=vid['codec_name'],audio=audio and audio['codec_name'],width=vid['width'],height=vid['height'],mime='video/mp4')
def window(source,total,part):
 # Score contiguous windows using motion, edge contrast, scene changes and the opening second.
 limit=14.9
 if total<=15:return 0
 if total>29.8:
  count=math.ceil(total/14.85)
  if not 0<=part<count:raise ValueError("分段超出范围")
  return (total-14.9)*part/(count-1)
 anchor=part*15
 if anchor>=total:raise ValueError('分段起点超出原片')
 lo=max(0,anchor-1) if part else 0
 hi=min(total,anchor+30 if not part else anchor+16)
 if hi-lo<limit:return max(0,total-limit)
 raw=run('ffmpeg','-v','error','-ss',str(lo),'-i',str(source),'-t',str(hi-lo),'-an','-vf','fps=4,scale=64:64,format=gray','-f','rawvideo','-')
 scores=[];prev=None
 for i in range(0,len(raw),4096):
  im=Image.frombytes('L',(64,64),raw[i:i+4096])
  delta=ImageStat.Stat(ImageChops.difference(im,prev)).mean[0] if prev else 0
  contrast=ImageStat.Stat(im).stddev[0]
  scores.append(min(24,delta)+min(12,contrast/5)+(6 if delta>30 else 0))
  prev=im
 if not scores:raise ValueError('无法读取时间轴画面')
 def score(n):
  return sum(scores[n:n+60])+(500 if not part and n==0 else 0)-abs(lo+n/4-anchor)*20
 return lo+max(range(1+int((hi-lo-limit)*4)),key=score)/4
_lanes=[threading.Lock() for _ in range(32)]
def prepare(source,part):
 with _lanes[hash((str(source.resolve()),part))%len(_lanes)]:
  return _prepare(source,part)
def _prepare(source,part):
 orig=probe(source)
 fingerprint=digest(source)
 name=source.stem+'-win2'+('-full-ref2-' if orig['seconds']>29.8 else '-ref2-')+str(part)+'-'+fingerprint[:16]+'.mp4'
 out=D/name
 start=window(source,orig['seconds'],part)
 compatible=orig['codec']=='h264' and orig['audio'] in ('aac',None)
 if orig['seconds']<=15 and compatible:out=source
 if out!=source and out.exists():
  try:probe(out,True)
  except ValueError:out=D/(uuid.uuid4().hex+'.mp4')
 if not out.exists():
  for span in (14.9,14.8,14.6):
   tmp=D/(uuid.uuid4().hex+'.mp4')
   run('ffmpeg','-v','error','-xerror','-ss',str(start),'-i',str(source),'-t',str(span),'-map','0:v:0','-map','0:a:0?','-c:v','libx264','-pix_fmt','yuv420p','-preset','veryfast','-crf','19','-threads','4','-c:a','aac','-b:a','160k','-movflags','+faststart',str(tmp))
   if probe(tmp)['seconds']>14.90001:
    tmp.unlink();continue
   probe(tmp,True);os.replace(tmp,out);break
  else:raise ValueError('重编码后仍超时，已阻止上传')
 result=probe(out,True)
 if orig['audio'] and not result['audio']:raise ValueError('参考片音轨丢失')
 return dict(result,mtime=out.stat().st_mtime_ns,file=out.name,original=orig['seconds'],start=start,hash=digest(out),sourceHash=fingerprint,state='已剪辑' if orig['seconds']>15 else '无需剪辑')
def request_clip(v,i,retry=False):
 with lock:
  row=allq('select media,url from video where id=?',v)
  if not row or not row[0]['media']:return dict(state='原片获取中')
  if v.isdigit() and not row[0]['url'].endswith('/video/'+v):raise ValueError('视频 ID 不匹配')
  source=D/row[0]['media']
  if not source.is_file():raise ValueError('原片缓存缺失')
  key=(v,i,source.name,source.stat().st_mtime_ns)
  if len(jobs)>=96:
   for old in list(jobs):
    if old!=key and jobs[old].done():jobs.pop(old)
    if len(jobs)<72:break
   if key not in jobs and len(jobs)>=96:raise ValueError('裁片队列已满，请稍后再试')
  job=jobs.get(key)
  if job and job.done():
   if job.exception() and not retry:return dict(state='失败',error=str(job.exception()))
   if not job.exception() and not retry:
    result=job.result()
    cached=D/result['file']
    if cached.is_file() and cached.stat().st_mtime_ns==result.get('mtime'):return result
   jobs.pop(key)
  if key not in jobs:jobs[key]=workers.submit(prepare,source,i)
  return dict(state='正在分析与校验')
def api(b):
 v,p,i=b['v'],int(b['p']),int(b.get('i',0))
 with lock:
  if not one('select count(*) from hit where v=? and p=?',v,p) or i<0:raise ValueError('视频与商品不匹配')
  if b.get('doc') and not one('select count(*) from drafts where id=? and v=? and p=?',b['doc'],v,p):raise ValueError('任务关联不匹配')
 return request_clip(v,i,b.get('retry'))

