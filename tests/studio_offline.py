"""Replay against a disposable backup, blocking remote navigation and paid endpoints.

Legacy untranscribed draft: studio_offline.py DATA ID --voice-engine DIR
Requires the local speech binaries and models plus saved audio-enabled studio settings.
"""
from pathlib import Path
import argparse, os, sys, tempfile, subprocess, sqlite3, shutil, threading
from contextlib import closing
HERE=Path(__file__).resolve().parent
src=HERE.parent/'classic'
pkg=Path(os.environ['LOCALAPPDATA'])/'Programs/YingyanJP3/resources/app'
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('data',type=Path)
parser.add_argument('ids',type=int,nargs='+')
parser.add_argument('--voice-engine',type=Path)
parser.add_argument('--app',type=Path,help='Use source and runtime from an extracted package')
options=parser.parse_args()
if options.app:
    pkg=src=options.app.resolve()
data=options.data.resolve()
ids=list(map(str,options.ids))
engine=options.voice_engine.resolve() if options.voice_engine else None
runner=HERE/('voice_ui.cjs' if engine else 'studio_offline.cjs')
allowed=('ffmpeg ','ffprobe ',subprocess.list2cmdline([str(pkg/'node.exe'),str(runner)])+' ')
if engine:
    if len(ids)!=1:parser.error('Supply one untranscribed draft ID')
    for name in ('whisper-cli.exe','vad-speech-segments.exe'):
        if not (engine/name).is_file():parser.error(f'Missing {name}')
        allowed+=(subprocess.list2cmdline([str(engine/name)])+' ',)
elif len(ids)<2:parser.error('Supply a cached short draft and a two-part draft')
sys.path.insert(0,str(src))
os.environ['PATH']=str(pkg/'runtime')+';'+os.environ['PATH']
with tempfile.TemporaryDirectory(prefix='studio-offline-') as tmp:
    root=Path(tmp).resolve()
    os.environ['JP_HOME']=str(root)
    dest=root/'data'
    dest.mkdir()
    with closing(sqlite3.connect((data/'research.sqlite3').as_uri()+'?mode=ro',uri=True)) as origin, closing(sqlite3.connect(dest/'research.sqlite3')) as out:
        origin.backup(out)
        with out:
            out.execute("delete from settings where not ("+' or '.join("k like ?" for _ in range(9))+")",
             ('refsDoc%','direction%','studioOptions','quote(%','person%','scene%','terms%','materials:%','otherImages%'))
        out.execute("delete from creation where state in ('等待','生成中')")
        out.commit()
    for f in data.iterdir():
        if f.is_file() and not f.is_symlink() and f.suffix.lower() in ('.mp4','.jpg','.png','.webp','.jpeg'):shutil.copyfile(f,dest/f.name)
    def guard(event,args):
        if event=='socket.connect' and args[1][0]!='127.0.0.1':raise RuntimeError('offline')
        if event=='subprocess.Popen' and not str(args[1]).startswith(allowed):raise RuntimeError('unexpected child')
    sys.addaudithook(guard)
    import app,server,work,clips,creation
    if engine:
        import speech
        speech.ENGINE=engine
    creation.init()
    assert Path.cwd().resolve()==root
    class Probe(server.H):
        def do_POST(self):
            allow={'/state','/progress','/history','/records','/deliveries','/direction','/materials','/parameters','/clip','/symphonyJSON','/config','/create','/save'}
            if self.path not in allow:return self.send_error(403)
            return super().do_POST()
    http=server.ThreadingHTTPServer(('127.0.0.1',0),Probe)
    os.environ['JP_PORT']=str(http.server_port)
    threading.Thread(target=http.serve_forever,daemon=True).start()
    try:
        subprocess.run([pkg/'node.exe',runner,str(pkg),*ids],check=True,cwd=HERE,timeout=260 if engine else 90)
    finally:
        http.shutdown(); http.server_close()
        creation.stop.set();creation.workers.shutdown()
        clips.workers.shutdown();app.pool.shutdown();app.db.close()
        os.chdir(HERE)
