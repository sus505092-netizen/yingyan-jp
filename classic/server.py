from app import *
from urllib.parse import urlsplit
import tempfile,shutil
incoming=threading.BoundedSemaphore(2)
class H(BaseHTTPRequestHandler):
 def log_message(self,*args):pass
 def send(self,x,m='application/json'):
  if not isinstance(x,bytes):x=dump(x).encode()
  self.send_response(200);self.send_header('Content-Type',m);self.send_header('Content-Length',str(len(x)));self.send_header('X-Frame-Options','DENY');self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(x)
 def do_GET(self):
  if self.headers.get('Host')!=('127.0.0.1:'+os.environ.get('JP_PORT','17981')):return self.send_error(403)
  if self.path=='/_ready':
   self.send_response(200);self.send_header('X-Instance',os.getenv('JP_INSTANCE','dev'));self.end_headers();return
  f=urlsplit(self.path).path[1:] or 'index.html'
  if f=='astral.png':return self.send((ROOT/f).read_bytes(),'image/png')
  if f in ('index.html','workspace.js','ui.js','flow.js','style.css','board.js','bench.css','product_form.js','product_form.css') and (ROOT/f).exists():return self.send((ROOT/f).read_bytes(),mimetypes.guess_type(f)[0]+'; charset=utf-8')
  if re.fullmatch(r'data/(?:[\w-]+\.(?:jpg|png|mp4|wav|webp)|[a-f0-9]{32}\.mp4\.[0-5]\.mp4)',f) and Path(f).exists():
   n=Path(f).stat().st_size;rg=re.match(r'bytes=(\d+)-(\d*)',self.headers.get('Range',''))
   a,b=(int(rg[1]),min(n-1,int(rg[2] or n-1))) if rg else (0,n-1)
   if a>b:return self.send_error(416)
   self.send_response(206 if rg else 200);self.send_header('Accept-Ranges','bytes');self.send_header('Content-Type',mimetypes.guess_type(f)[0]);self.send_header('Content-Length',str(b-a+1))
   if rg:self.send_header('Content-Range',f'bytes {a}-{b}/{n}')
   self.end_headers()
   with open(f,'rb') as fp:
    fp.seek(a)
    while a<=b:
     x=fp.read(min(b-a+1,65536))
     if not x:break
     try:self.wfile.write(x)
     except (ConnectionError,OSError):break
     a+=len(x)
   return
  self.send_error(404)
 def do_POST(self):
  try:
   if self.headers.get('Host')!='127.0.0.1:'+os.environ.get('JP_PORT','17981') or self.headers.get('Origin')!='http://127.0.0.1:'+os.environ.get('JP_PORT','17981') or self.headers.get('X-App')!='1':return self.send_error(403)
   n=int(self.headers['Content-Length'])
   if not 0<=n<=536870912:return self.send_error(413)
   import work
   if self.path.startswith(('/upload/','/material-upload/','/delivery/')):
    if not incoming.acquire(False):raise ValueError('已有两个文件正在接收，请等待完成')
    try:
     if shutil.disk_usage(D).free<n+128*1024*1024:raise ValueError('磁盘可用空间不足')
     self.connection.settimeout(90)
     with tempfile.TemporaryFile(dir=D) as fp:
      left=n
      while left:
       chunk=self.rfile.read(min(left,1024*1024))
       if not chunk:raise ValueError('文件传输中断，请重新选择')
       fp.write(chunk);left-=len(chunk)
      fp.seek(0)
      r=work.handle(self.path,fp)
    finally:incoming.release()
   else:
    if n>16777216:return self.send_error(413)
    r=work.handle(self.path,self.rfile.read(n))
   if isinstance(r,bytes):return self.send(r,'application/zip' if self.path=='/package' else 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
   self.send({} if r is None else r)
  except ValueError as e:self.send(dict(error=public_error(e)))
  except Exception as e:
   print('本地请求异常',type(e).__name__,flush=True);self.send(dict(error='本地请求未完成，请查看任务记录'))
if __name__=='__main__':
 with lock,db:sql("update video set kind='导入失败',info=json_set(info,'$.状态','上次导入中断，请重新导入') where kind='处理中' and id like 'local%'")
 import assets,services,search
 services.init()
 assets.init()
 import creation,posters
 creation.init()
 class LocalServer(ThreadingHTTPServer):
  allow_reuse_address=False
  def server_bind(self):
   import socket
   if hasattr(socket,'SO_EXCLUSIVEADDRUSE'):
    self.socket.setsockopt(socket.SOL_SOCKET,socket.SO_EXCLUSIVEADDRUSE,1)
   super().server_bind()
 main=LocalServer(('127.0.0.1',int(os.environ.get('JP_PORT',17981))),H)
 import collector
 collector.start(LocalServer)
 main.serve_forever()
