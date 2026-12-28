const {app,BrowserWindow,shell,dialog,Menu}=require('electron')
const path=require('path'),fs=require('fs'),crypto=require('crypto'),{spawn}=require('child_process'),http=require('http')
let child,win
const root=path.dirname(process.execPath),pkg=__dirname,portable=fs.existsSync(path.join(root,'portable.flag'))
const home=portable?path.join(root,'UserData'):path.join(process.env.LOCALAPPDATA,'YingyanJP3','Profile')
app.setPath('userData',path.join(home,'Desktop'))
const port=portable?17982:17981,origin='http://127.0.0.1:'+port
if(!app.requestSingleInstanceLock()){app.quit()}else{
app.on('second-instance',()=>win?.focus())
app.on('before-quit',()=>child?.kill())
app.on('window-all-closed',()=>app.quit())
app.whenReady().then(async()=>{
Menu.setApplicationMenu(null)
for(let k of ['data'])fs.mkdirSync(path.join(home,k),{recursive:true})
const init=path.join(pkg,'seed')
for(const f of fs.readdirSync(init)){
 let dst=path.join(home,'data',f)
 if(!fs.existsSync(dst))fs.copyFileSync(path.join(init,f),dst)
}
const log=fs.openSync(path.join(home,'startup.log'),'a')
const rt=path.join(pkg,'runtime'),nonce=crypto.randomUUID()
child=spawn(path.join(rt,'python.exe'),['-E','-s','-B',path.join(pkg,'server.py')],{cwd:home,windowsHide:true,env:{...process.env,JP_HOME:home,JP_PORT:String(port),JP_INSTANCE:nonce,Path:rt+';'+process.env.SystemRoot+'\\System32'},stdio:['ignore',log,log]})
let error=''
child.on('error',e=>error=e.message)
for(let i=0;i<100;i++){
 await new Promise(r=>setTimeout(r,120))
 if(error||child.exitCode!=null)throw Error(error||'本地服务启动失败。请检查本机端口 '+port+' 是否被占用。')
 let ok=await new Promise(resolve=>{http.get(origin+'/_ready',r=>{r.resume();resolve(r.headers['x-instance']===nonce)}).on('error',()=>resolve(false)).setTimeout(500,function(){this.destroy()})})
 if(ok){
 win=new BrowserWindow({icon:path.join(pkg,'dragon.ico'),width:1640,height:1020,minWidth:900,minHeight:660,backgroundColor:'#0d1017',webPreferences:{sandbox:true,contextIsolation:true,nodeIntegration:false}})
 win.webContents.setWindowOpenHandler(({url})=>{if(url==='http://127.0.0.1:8000/'||/^https:\/\/(www\.tiktok\.com|chromewebstore\.google\.com|chatgpt\.com)\//.test(url))shell.openExternal(url);return {action:'deny'}})
 win.webContents.on('will-navigate',(e,url)=>{if(!url.startsWith(origin+'/'))e.preventDefault()})
 await win.loadURL(origin)
 return
 }
}
throw Error('本地组件启动超时，请检查端口 '+port+' 和启动日志。')
}).catch(e=>{child?.kill();dialog.showErrorBox('映研 JP',e.message+'\n'+home);app.quit()})
}


