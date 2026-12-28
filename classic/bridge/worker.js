const api=async body=>{
 let r=await fetch('http://127.0.0.1:17846/bridge',{method:'POST',headers:{'Content-Type':'application/json','X-Bridge':'PAIR_ON_INSTALL'},body:JSON.stringify(body)})
 if(!r.ok){
 await chrome.action.setBadgeText({text:r.status===403?'配对':'离线'})
 await chrome.action.setTitle({title:'映研 JP · 请加载软件中复制的桥接目录'})
 throw Error('本地服务不可用')
 }
 await chrome.action.setBadgeText({text:''})
 await chrome.action.setTitle({title:'映研 JP · 已连接，点击同步任务'})
 let x=await r.json();if(x.error)throw Error(x.error);return x
}
function scan(scroll){
 const roots=[document]
 for(let root of roots)for(let e of root.querySelectorAll('*'))if(e.shadowRoot)roots.push(e.shadowRoot)
 const txt=roots.map(x=>(x.body||x.host)?.innerText||x.textContent?.slice(0,5000)||'').join('\n')
 if(/验证码|验证您是人类|拖动滑块|Verify to continue|Too many requests|访问频繁|登录后继续|ログインしてください|captcha-verify/i.test(txt)||document.querySelector('iframe[src*="captcha"]'))return {stop:'验证、登录或限流'}
 const plugin=/视频总数|当前视频数|Total videos/i.test(txt)&&/默认排序|自动滚动|Default sort/i.test(txt)
 const rows=[]
 if(plugin)for(let a of document.querySelectorAll('a[href*="/video/"],a[href*="/photo/"]')){
 if(!/\/@[^/]+\/(video|photo)\/\d+/.test(a.href))continue
 let box=a
 if(!/^https:\/\/www\.tiktok\.com\/@[^/]+\/(video|photo)\/[0-9]{16,22}$/.test(a.href.split('?')[0]))continue
 for(let i=0;i<6&&box.parentElement;i++){
 let b=box.parentElement
 if(b.querySelectorAll('a[href*="/video/"],a[href*="/photo/"]').length>1)break
 box=b
 if(box.querySelector('[aria-label="stock"]')&&box.innerText.includes(':'))break
 }
 let metrics={}
 for(let icon of box.querySelectorAll('[aria-label],[data-icon]')){
 let k=icon.dataset.icon||icon.ariaLabel
 let v=icon.parentElement.innerText?.trim()
 if(v&&v.length<24)metrics[k]=v
 }
 let img=a.querySelector('img'),cover=''
 if(img)img.loading='eager'
 let remote=img?.currentSrc||img?.src||''
 if(!/^https:\/\/[a-z0-9.-]+\.(tiktokcdn(-[a-z]+)?\.com|tiktokcdn\.eu|tiktok\.com)\//i.test(remote))remote=''
 try{if(!img?.naturalWidth)throw Error();let c=document.createElement('canvas');c.width=360;c.height=Math.round(360*img.naturalHeight/img.naturalWidth);c.getContext('2d').drawImage(img,0,0,c.width,c.height);cover=c.toDataURL('image/jpeg',.72)}catch{}
 if(new Set([...box.querySelectorAll('a[href*="/video/"],a[href*="/photo/"]')].map(e=>e.href.split('?')[0])).size>1)continue
 rows.push({url:a.href.split('?')[0],title:img?.alt||a.ariaLabel||box.innerText.slice(-320),raw:box.innerText.slice(0,1400),metrics,cover,remote})
 }
 if(scroll===1&&plugin){
 const step=document.querySelector('[aria-label="step-forward"]')?.closest('button')
 if(step&&step.getBoundingClientRect().width&&step.parentElement?.parentElement?.innerText.includes('视频总数'))step.click()
 }
 if(scroll>1&&plugin){let a=[...document.querySelectorAll('a[href*="/video/"],a[href*="/photo/"]')];a.at(-1)?.scrollIntoView({block:'center'});window.scrollBy(0,innerHeight)}
 return {plugin,rows,end:/没有更多结果|没有更多视频|No more results/.test(txt)}
}
let busy=false
const sleep=t=>new Promise(r=>setTimeout(r,t))
async function run(j){
 let url=j.q.startsWith('@')?'https://www.tiktok.com/'+encodeURI(j.q):'https://www.tiktok.com/search?q='+encodeURIComponent(j.q)
 let win=await chrome.windows.create({url,focused:false,width:1120,height:820,type:'popup'}),tab=win.tabs[0],id=j.id,seen=new Set(),imgs=new Set(),idle=0,blocked=false
 try{
 for(let i=0;;i++){
 await sleep(i?3200:7500)
 let current=await chrome.tabs.get(tab.id)
 if(current.url&&decodeURI(current.url).split('&')[0]!==decodeURI(url))throw Error('页面已离开 TikTok')
 let x=(await chrome.scripting.executeScript({target:{tabId:tab.id},func:scan,args:[i]}))[0].result
 x.rows?.forEach(a=>a.stamp=Date.now());if(x.stop){blocked=true;await api({id,lease:j.lease,stop:x.stop});return}
 if(!x.plugin||!x.rows.length){if(i<4)continue;throw Error(x.plugin?'未加载视频，请核实搜索结果和关键词':'未识别达人精灵，请检查同一 Chrome 的插件、登录和 TikTok 访问权限')}
 let fresh=x.rows.filter(a=>!seen.has(a.url));fresh.forEach(a=>seen.add(a.url))
 idle=fresh.length?0:idle+1
 let done=x.end||idle>=4
 let ans=await api({id,lease:j.lease,rows:[...fresh,...x.rows.filter(a=>(a.cover||a.remote)&&!fresh.includes(a)&&!imgs.has('img'+a.url)&&imgs.add('img'+a.url))],done,n:seen.size})
 if(done||ans.pause)return
 }
 }catch(e){await api({id,lease:j.lease,error:String(e)})}
 finally{let t=await chrome.tabs.get(tab.id).catch(()=>null);if(!blocked&&t&&t.url?.startsWith('https://www.tiktok.com/')&&t.windowId===win.id&&decodeURI(t.url).split('&')[0]===decodeURI(url))await chrome.tabs.remove(tab.id)}
}
async function tick(){
 if(busy)return
 busy=true
 try{
 let chat='未启用页面探测'
 for(;;){let x=await api({chat});if(!x.jobs.length)break;await Promise.allSettled(x.jobs.map(run))}
 }catch(e){console.info(String(e))}finally{busy=false}
}
async function ensureAlarm(){
 const alarm=await chrome.alarms.get('sync')
 if(!alarm||alarm.periodInMinutes!==.5)await chrome.alarms.create('sync',{periodInMinutes:.5})
}
ensureAlarm().catch(console.warn)
chrome.alarms.onAlarm.addListener(tick)
chrome.action.onClicked.addListener(tick)
chrome.runtime.onInstalled.addListener(()=>{chrome.alarms.create('sync',{periodInMinutes:.5});tick()})
chrome.runtime.onStartup.addListener(()=>{chrome.alarms.create('sync',{periodInMinutes:.5});tick()})




importScripts('download.js')


