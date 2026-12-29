const $=s=>document.querySelector(s),E=x=>String(x??'未提供').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'","&#39;")
const pages=['商品研究','视频采集','视频研究与复刻','Seedance 工作台','制作视频']
let st,page=0,pid=0,query='',order='播放',kind='视频',fav=false,table=false,filters={},dir=-1,selected=new Set(),list=[],rows=[],timer
let byId=new Map(),byHit=new Map(),size=60
const P=id=>st.products.find(a=>a.id==id),V=id=>byId.get(id),H=id=>(byHit.get(id)||[]).filter(h=>!pid||pid==h.p)
function msg(x){let a=$('#toast');($('dialog').open?$('dialog'):document.body).append(a);a.textContent=x;a.hidden=false;clearTimeout(timer);timer=setTimeout(()=>a.hidden=true,4500)}
window.onunhandledrejection=e=>msg(e.reason.message)
async function req(k,b={}){let r=await fetch('/'+k,{signal:AbortSignal.timeout(['progress','state','records'].includes(k)?60000:900000),method:'POST',headers:{'X-App':1},body:b instanceof File?b:JSON.stringify(b)});if(!r.ok)throw Error('本地请求失败 '+r.status);if(k=='export'||k=='package')return r.blob();let x=await r.json();if(x.error)throw Error(x.error);return x}
function modal(x){$('#inside').innerHTML=x;$('dialog').showModal();$('dialog').scrollTop=0}
function closeD(){$('dialog').close()}
$('dialog').onclose=()=>{if(!$('dialog').open){active='';$('#inside').innerHTML=''}}
async function run(k,b={}){await req(k,b);await refresh();msg(k=='queue'?'已加入本地队列':'操作已保存')}
function go(n,p=0){if(page===3&&n!==3&&draftDirty&&!confirm('离开将放弃未保存的修改，是否继续？'))return;cancelAnimationFrame(scheduled);lang=market='';bounds={};selected.clear();page=n;offset=0;size=60;pid=p;filters={};query='';filterKey='';fav=false;kind='视频';table=false;order='播放';dir=-1;render();if(n!==3&&libraryDeferred)poll()}
const btn=(t,a)=>'<button onclick="'+a+'">'+t+'</button>',opt=(x,k)=>x.map(([v,t])=>'<option value="'+E(v)+'" '+(v==k?'selected':'')+'>'+E(t)+'</option>').join(''),sel=(x,k,a)=>'<select onchange="'+a+'">'+opt(x,k)+'</select>',prods=()=>st.products.map(p=>[p.id,p.name]),tag=t=>'<span class=tag>'+E(t)+'</span>',img=f=>f?'<img src="/data/'+E(f)+'" loading=lazy>':'<div class=poster>待补图</div>',fmt=x=>x==null?'未提供':typeof x=='number'?x.toLocaleString():E(x)
// Only the current creation and its own source may remount a pending editor.
function studioKey(){
 if(page!==3||!st)return ''
 const v=targetTask?.v,p=targetTask?.p,a=V(v)
 return JSON.stringify([taskDoc()?.id,targetTask?.pending,targetTask?.error,a?.kind,a?.media,st.resources[v],st.creation.find(t=>t.v===v&&t.p===p)])
}
let foregroundReads=0,studioProgress='',libraryDeferred=false
async function refresh(quiet=false,background=false){
 if(background&&foregroundReads)return false
 const id=++version,origin=page
 if(!background)foregroundReads++
 try{
  const data=await req('state')
  if(id!==version)return false
  const before=studioKey()
  st=data;byId=new Map(st.videos.map(v=>[v.id,v]));byHit=new Map()
  for(const h of st.hits){if(!byHit.has(h.v))byHit.set(h.v,[]);byHit.get(h.v).push(h)}
  libraryDeferred=false
  if(page===3&&(quiet||origin!==page||draftDirty)){
   if(!draftDirty&&!pickDoc&&((!background&&origin===page)||before!==studioKey()))render()
   else if($('#body .studioTop')){
    const opened=$('.otherTasks')?.open
    const tmp=document.createElement('template')
    tmp.innerHTML=studio()
    const header=tmp.content.querySelector('.studioTop')
    if(header){if(opened&&header.querySelector('details'))header.querySelector('details').open=true;$('.studioTop').replaceWith(header)}
    stats([['指令版本',st.docs.length],['分析任务',st.creation.length]])
   }
  }else if((quiet||origin!==page)&&page===0)catalog()
  else if((quiet||origin!==page)&&page===1)showJobs()
  else if((quiet||origin!==page)&&page===2&&$('#results'))draw(true)
  else if(!quiet&&origin===page)render()
  return true
 }finally{if(!background)foregroundReads--}
}
let targetTask=null,focusId='',draftDirty=false,lang='',market='',pickDoc=0
const langs=()=>Array.isArray(st.languages)?st.languages:Object.keys(st.languages)
function paintLink(){ $('#status').innerHTML=btn(icon(7)+'连接与部署','configure()');if($('#collectLink'))$('#collectLink').textContent=st.health.split(' · 模型')[0]+' ｜ Chrome 请保持打开，研究桥每 30 秒接收任务';$('#health').textContent=st.health||'研究桥未检测 · 模型未检测'}
function network(){return ''}
function words(p,l){
 const a=P(p),syn=a?.name==='矫姿带'?({'日语':['姿勢サポーター'],'中文':['姿势矫正带'],'英语':['Posture Support Brace'],'韩语':['자세교정벨트']}[l]||[]):[]
 return Array.from(new Set([...(a?.terms[l]||[]),...syn]))
}
function product(p){
 if(!p)return newProduct()
 let a=P(p)||{name:'',rule:'',kw:''}
 modal(`<h2>商品资料</h2><label>商品名称 <input id=name value="${E(a.name)}"></label><label>分类<input id=category value="${E(a.category||a.name)}"></label><label>真实卖点<input id=selling value="${E(a.selling||'')}"></label><label>禁止宣传<input id=prohibited value="${E(a.prohibited||'')}"></label><label>真实规格、结构与用途</label><textarea id=rule>${E(a.rule||'')}</textarea><label>补充检索词（顿号分隔）</label><textarea id=kw>${E(a.kw)}</textarea>${p?'<details><summary>编辑多语言词库</summary>'+langs().map((l,i)=>'<label>'+l+'<input class=term value="'+E(words(p,l).join('、'))+'"></label>').join('')+'</details>':''}${btn('保存资料','saveProduct('+p+')')}${p?'<div class=references>'+[['image','商品图'],['person','人物参考（可选）'],['scene','场景参考（可选）']].map(([k,t])=>'<div>'+img(k=='image'?a.img:a[k])+file(t,k,p,'new')+'</div>').join('')+'</div>':''}`)
}
async function saveProduct(p){let name=$('#name').value.trim();if(!name)return msg('请输入名称');let saved=await req('product',{p,name,category:$('#category').value,selling:$('#selling').value,prohibited:$('#prohibited').value,rule:$('#rule').value,kw:$('#kw').value||name,terms:Object.fromEntries([...document.querySelectorAll('.term')].map((e,i)=>[langs()[i],e.value.split('、').filter(Boolean)]))});closeD();await refresh();if(!p)product(saved.p)}
function collect(p=0){
 modal('<h2>达人精灵 · 选择采集范围</h2><div class=row><select id=target onchange="previewTerms()">'+opt([[0,'全部商品'],...prods()],p)+'</select><select id=language onchange="previewTerms()">'+opt([['*','全部语言'],...langs().map(l=>[l,l]),['补充','补充关键词']],'日语')+'</select></div><div id=collectLink></div><div id=plan></div>'+btn('开始采集','submitPlan()'))
 previewTerms();paintLink()
}
function previewTerms(){
 let p=+$('#target').value,l=$('#language').value
 let a=st.products.filter(x=>!p||x.id==p).flatMap(x=>(l=='*'?langs():[l]).flatMap(k=>(k=='补充'?x.kw.split('、'):words(x.id,k)).map((q,i)=>({q,p:x.id,k,i}))))
 $('#plan').innerHTML=a.sort((a,b)=>a.i-b.i).map((j,i)=>`<label><input type=checkbox data-id="${j.p}" data-lang="${j.k}" value="${E(j.q)}" ${j.i==0?'checked':''}> ${E(P(j.p).name)} · ${E(j.k)} · ${E(j.q)}</label>`).join('')||'此商品未配置该语言。'
}
async function submitPlan(){let jobs=[...document.querySelectorAll('#plan input:checked')].map(x=>({p:+x.dataset.id,q:x.value,l:x.dataset.lang}));if(!jobs.length)return msg('请选择关键词');try{await req('plan',{jobs})}catch(e){return msg(e.message)}closeD();await refresh();go(1)}
function job(id,state){run('job',{id,state})}
async function backup(media=false){const el=$('#backup');el.textContent='正在本机备份…';try{const b=await req('backup',{media});el.textContent='已备份至 '+b.file}catch(e){el.textContent=e.message}}
function taskDoc(){
 if(pickDoc)return st.docs.find(d=>d.id==pickDoc)
 if(!targetTask)return st.docs[0]
 const {v,p,pending,error}=targetTask
 if(pending||error)return
 const task=st.creation.find(t=>t.v===v&&t.p===p)
 return st.docs.find(d=>d.id===task?.doc&&d.v===v&&d.p===p)
}
function selectTask(v,p){
 draftDirty=false;pickDoc=0;targetTask={v,p};render();window.scrollTo(0,0)
}
function studio(){
 const d=taskDoc(),v=d?.v||targetTask?.v,p=d?.p||targetTask?.p,a=V(v),prod=P(p)
 const task=st.creation.find(t=>t.v===v&&t.p===p)
 const history=st.docs.length?sel([['','历史指令'],...st.docs.map(x=>[x.id,P(x.p).name+' · '+x.v+' · '+x.at+' #'+x.id])],d?.id||'','if(this.value){draftDirty=false;targetTask=null;pickDoc=+this.value;render()}'):''
 const queue=st.creation.filter(x=>!x.doc&&(x.v!==v||x.p!==p))
 let top='<div class="row studioBar">'+btn('选择视频','go(2)')+btn('采集素材库','openVault()')+btn('生成记录','records()')+history+'</div>'
 if(queue.length)top+='<details class=otherTasks '+(!a?'open':'')+'><summary>其他任务 · '+queue.length+'</summary>'+queue.map(x=>btn(E(P(x.p).name+' · '+x.v+' · '+x.state),"selectTask('"+x.v+"',"+x.p+")")).join('')+'</details>'
 if(!a)return top+'<p>选择视频并点击「复刻指令」，这里会显示原片、商品和生成结果。</p>'
 const failure=targetTask?.error||(!targetTask?.pending&&(task?.state==='需重试'?task.note:a.kind==='导入失败'?a.info.状态:''))
 const state=d?(task?.doc===d.id?task.state:'已保存'):failure?'需要处理':targetTask?.pending?'正在提交':a.kind==='处理中'?'正在读取原片':task?.state==='生成中'?'分析音轨与分镜':a.media?'等待生成':'正在获取原片'
 let content=''
 if(!p)content='<h3>选择本次复刻商品</h3>'+targetTask.options.map(i=>btn(E(P(i).name),"replicate('"+v+"',"+i+")")).join('')
 else if(!d){
  content='<p>'+E(failure||(a.media?task?.state==='生成中'?(task.note||'正在分析原片音轨与分镜，完成后自动保存新版本。'):'原片已就绪，等待分析。':a.kind==='处理中'?'正在提取画面与音轨。':(st.resources[v]==='转码中'?'正在校验时长、提取画面和音轨':st.online?'采集素材库 · '+E(st.resources[v]||'正在查找已保存原片')+'，入库后自动分析。':'正在检查本机缓存与 Chrome 研究桥。')))+'</p>'
  if(failure&&a.kind!=='导入失败')content+=btn('重新提交',"replicate('"+v+"',"+p+")")
  if(failure&&!a.media&&a.url&&!targetTask?.pending&&st.resources[v]!=='转码中')content+='<details class=manual><summary>备用方式 · 导入已授权原片</summary>'+file('选择原片','movie',p,v)+'</details>'
 }
 return '<div class=studioTop>'+top+'</div>'+board(a,p,d,state,content)
}
async function replicate(v,p){
 const options=[...new Set(H(v).map(x=>x.p))]
 if(!p&&options.length===1)p=options[0]
 if(!options.length||p&&!options.includes(p))return msg('请先确认商品关联')
 if($('dialog').open)closeD()
 const current=targetTask={v,p,options,pending:!!p}
 pickDoc=0;draftDirty=false
 go(3);window.scrollTo(0,0)
 if(!p)return
 try{
  await req('create',{v,p})
  lastProgress=''
  current.pending=false
  if(targetTask===current&&page===3)await refresh(true)
 }catch(e){
  current.pending=false;current.error=e.message
  if(targetTask===current&&page===3)render()
 }
}
function file(t,k,p,v){return '<label>'+t+'<input type=file accept="'+(['movie','draft','reference'].includes(k)?'video':'image')+'/*" onchange="sendFile(this,\''+k+'\','+p+',\''+v+'\')"></label>'}
function upload(i=pid,auto=false){modal('<h2>导入授权原片</h2><select id=pid>'+opt(prods(),i)+'</select>'+(auto?'<p>选择对应商品，导入后按原片生成分镜。已配置模型时会发送商品资料、音频和抽帧至所选模型服务。</p>':'')+file('选择视频 · 上限 512 MB',auto?'draft':'movie',0,'new'))}
async function sendFile(el,k,p,v){if(!el.files.length)return;const productId=+(p||$('#pid').value);const ans=await req('upload/'+k+'/'+productId+'/'+v+'?'+encodeURIComponent(el.files[0].name),el.files[0]);closeD();if(k==='draft'){targetTask={v:ans.v,p:productId};draftDirty=false;pickDoc=0;go(3)}else if(k==='movie'&&v==='new'){go(2)}
 else if(k==='movie'&&page===3&&targetTask?.v===v&&targetTask.p===productId){
  await req('create',{v,p:productId});targetTask.error='';lastProgress=''
 }
 await refresh();paintImport();msg(k==='draft'?'已提交复刻':k=='movie'?'已入队，后台转码中':'已绑定')}
function paintImport(){
 const box=$('#imports');if(!box)return
 box.innerHTML=st.videos.filter(a=>a.kind==='处理中'||a.kind==='导入失败').slice(-5).map(a=>'<p>'+E(a.title)+' · '+(a.kind==='处理中'?'正在读取画面与音轨':E(a.info.状态))+'</p>').join('')
}
const cols=['商品','关键词','标题','播放','点赞','评论','收藏数','分享','出单','GMV','互动率','点赞率','发布时间','时长','插件评分','增长','推荐','相关性','账号','粉丝','ID','链接','来源','周期','更新时间','关联商品','售价','店铺','广告','标签' ]
function matchHint(p,title){
 const terms=['',/姿勢|姿势|猫背|背筋|posture/i,/枕|pillow/i,/布団|ふとん|ダニ|vacuum|マットレス/i,/ソックス|靴下|socks/i,/スチーマー|アイロン|steamer/i,/忘れ物|防止タグ|スマートタグ|tracker|紛失|キーリング/i,/レギンス|スパッツ|leggings/i]
 return terms[p]?.test(title)?'相似候选':'待核验'
}
function draw(passive=false){if(!$('#results'))return;const previous=list;coverCount();document.documentElement.style.setProperty('--cols',columns);
 list=[]
 for(let a of st.videos){
 let h=H(a.id);if(!h.length||kind!=a.kind||fav&&!a.fav||false)continue
 let t=a.title.split('创作的').pop().trim(),m=a.info,r={...m,languages:h.map(k=>k.lang),商品:[...new Set(h.map(x=>P(x.p).name))].join('、'),关键词:h.map(x=>x.q).join('、'),标题:t,时长:a.sec,相关性:h[0].rel=="待核验"?matchHint(h[0].p,t):h[0].rel,ID:a.id,链接:a.url,更新时间:a.updated,标签:t.match(/#\S+/g)?.join(' '),增长:a.prev!=null&&m.播放!=null?m.播放-a.prev:null}
 if(![r.商品,r.标题,r.账号,r.关键词,r.ID,r.达人名称].join(' ').normalize('NFKC').toLowerCase().includes(query.normalize('NFKC').toLowerCase()))continue
 list.push(r)
 }
 list=list.filter(r=>within(r)&&(!market||(r.市场||'未提供')==market)&&(!lang||r.languages.includes(lang)))
 list.sort((a,b)=>a[order]==null?(b[order]==null?0:1):b[order]==null?-1:dir*(typeof a[order]=='number'?a[order]-b[order]:String(a[order]).localeCompare(String(b[order]))))
 // Keep pagination stable until the user explicitly refreshes or filters.
 if(passive===true&&previous.length&&$('#results .clip')){
  const fresh=new Map(list.map(r=>[r.ID,r]))
  const stable=[]
  for(const row of previous)if(fresh.has(row.ID)){stable.push(fresh.get(row.ID));fresh.delete(row.ID)}
  list=stable.concat([...fresh.values()])
  if(fresh.size)pendingVideos+=fresh.size
  if(pendingVideos)$('#coverage').innerHTML=btn('新增 '+pendingVideos+' 条 · 重新排序','draw()')
 }else pendingVideos=0
 renderVideos(passive===true)
}
let pendingVideos=0,bounds={},columns=+(localStorage.jpcols||4),version=0,active='',scheduled=0,lastProgress='',updating=false
const ranges=['发布时间','播放','点赞','出单','GMV','互动率','时长','评论','分享','收藏数','点赞率','粉丝','售价']
const names={播放:'播放量',点赞:'点赞量',评论:'评论量',收藏数:'收藏量',分享:'分享量',粉丝:'粉丝量',出单:'视频出单量',售价:'商品售价',时长:'视频时长',商品:'商品分类',来源:'数据来源'}
const fields=['播放','点赞','评论','收藏数','分享','互动率','点赞率','粉丝','出单','GMV','售价','插件评分','发布时间','时长','商品','来源']
function duration(n){if(n==null)return '未提供';n=Math.floor(n);return String(Math.floor(n/60)).padStart(2,'0')+':'+String(n%60).padStart(2,'0')}
function value(r,k){
 const x=r[k];if(x==null||x==='')return ['出单','GMV'].includes(k)?'未提供':'平台未提供'
 if(k=='时长')return duration(x)
 if(k=='互动率'||k=='点赞率')return (+x).toFixed(2)+'%'
 return fmt(x)
}
function metrics(r,keys){return '<div class=metrics>'+keys.map(k=>'<div><span>'+E(names[k]||k)+'</span><strong class="'+(r[k]==null?'nil':'')+'">'+value(r,k)+'</strong></div>').join('')+'</div>'}
function limits(){
 return '<div class=limits>'+ranges.map(k=>'<label>'+E(names[k]||k)+(k=='时长'?' (秒)':k=='互动率'?' (%)':'')+'<div>'+[0,1].map(i=>'<input type="'+(k=='发布时间'?'date':'number')+'" min="0" placeholder="'+(i?'最高':'最低')+'" value="'+E(bounds[k]?.[i]??'')+'" oninput="limit(this,\''+k+'\','+i+')">').join(' – ')+'</div></label>').join('')+'</div>'
}
function limit(el,k,i){(bounds[k]??=['',''])[i]=el.value;schedule()}
function within(r){return Object.entries(bounds).every(([k,[a,b]])=>!a&&!b||r[k]!=null&&(!a||r[k]>=(k=='发布时间'?a:+a))&&(!b||r[k]<=(k=='发布时间'?b:+b)))}
function schedule(){cancelAnimationFrame(scheduled);scheduled=requestAnimationFrame(draw)}
function poster(a){
 let reason=st.poster?.[a.id]||'没有本地封面';if(/SSL|urlopen|timeout|timed out/i.test(reason))reason='网络或安全连接失败，请稍后重试'
 return (a.cover?'<img loading=lazy decoding=async src="/data/'+E(a.cover)+'" onerror="badImage(this,\''+a.id+'\')">':'<span class=reason>'+E(reason)+'</span>')+'<b class=clock>'+duration(a.sec)+'</b>'
}
const broken=new Set()
function badImage(el,v){el.replaceWith(document.createTextNode('封面读取失败'));}
async function repair(v){let x=await req('repair',{v});msg('封面任务进行中 '+x.n+' 条');lastProgress=''}
function actions(a){
 let v="'"+a.id+"'"
 return '<div class=linkbar>'+(a.url?'<a href="'+E(a.url)+'" rel="noreferrer" target="_blank">原视频 ↗</a>':'<small>本地原片</small>')+(a.kind=='视频'?btn('复刻指令','replicate('+v+')'):'')+'</div><div class=buttons>'+(a.kind=='视频'?btn('播放视频','openVideo('+v+',true)'):'')+btn(a.fav?'已收藏':'收藏','star('+v+')')+'</div>'
}
async function star(v){await req('fav',{v});await refresh(true);if(active==v&&$('#controls'))$('#controls').innerHTML=actions(V(v))}
function detail(i){openVideo(list[i].ID)}
function resource(v){
 let z=st.resources?.[v]
 if(z?.includes('error page'))return 'Chrome 未能打开原视频页，请检查网络后重试'
 if(z?.startsWith('Error'))return '浏览器无法读取该原片，请核对页面权限'
 return z||'尚未缓存原片'
}
function player(a,play){
 if(a.media)return '<video controls playsinline preload="metadata" '+(play?'autoplay':'')+' poster="/data/'+E(a.cover)+'" src="/data/'+E(a.media)+'" onerror="mediaFail(this)"></video>'
 return '<div class=art>'+poster(a)+'</div>'
}
function mediaFail(el){if(!$('#why')||!V(active)||!el.closest('dialog')){el.replaceWith(document.createTextNode('原片不可播放，请重新获取'));return}let err=el.error?.code;el.outerHTML='<div class=art>'+poster(V(active))+'</div>';$('#why').textContent='播放失败 · '+({2:'读取文件失败',3:'视频解码失败',4:'资源不可用'}[err]||'播放中断')+'，请重试或重新获取'}
function analysis(a){
 let m=a.info
 return '<h3>原片分析</h3>'+(a.media?'<img class=sheet loading=lazy src="/data/'+a.id+'sheet.jpg">'+['复刻依据','AI拆解','口播转写','视觉复核','时间轴','音频复核','最大变化区间秒','转化逻辑推断'].filter(k=>m[k]).map(k=>'<p><b>'+k+'</b>　'+E(Array.isArray(m[k])?m[k].join(' – '):m[k])+'</p>').join('')+(m.音频复核?'':'<p>已抽取 12 帧。未配置模型时依据画面变化及已复核记录编排，未识别的动作以视频为准。</p>'):'<p>缺少授权原片，暂时只能核对采集指标。</p>')
}
function openVideo(v,play=false){
 let r=list.find(x=>x.ID===v),a=V(v);if(!r||!a)return
 active=v
 let pp=[...new Set(H(v).map(h=>h.p))],p=pp[0]
 modal('<div class=split><div><div id=screen>'+player(a,play)+'</div><p id=why></p><div class=buttons id=retry></div></div><section><h3>'+E(r.标题)+'</h3><p>'+E(r.账号?'@'+r.账号:'本地原片')+'　'+E(r.商品)+'　'+E(r.发布时间)+'</p>'+metrics(r,fields)+'<div id=controls>'+actions(a)+'</div><div id=creation></div><div class=row>'+sel(['待核验','同款','相似','无关'].map(x=>[x,x]),H(v)[0].rel,"run('rel',{p:"+p+",v:'"+v+"',rel:this.value})")+'</div><small>研究分类来自检索关联，商品链接与交易数据未提供。更新于 '+E(a.updated)+'</small>'+analysis(a)+'<details><summary>商品参考与素材</summary>'+img(P(p).img)+'<p>'+E(P(p).rule)+'</p>'+(!a.media?file('绑定同 ID 原片','movie',p,v):file('A 段尾帧','frame',p,v))+'</details></section></div>')
 $('#why').textContent=a.media?'本地播放 · '+duration(a.info.实测时长||a.sec):resource(v)
 $('#retry').innerHTML=btn('重试',"openVideo('"+v+"',true)")+(a.media?'':btn('获取原片',"obtain('"+v+"')"))+(a.url?btn('重查封面',"repair('"+v+"')"):'')
 if(play&&!a.media&&a.kind=='视频')obtain(v)
}
async function obtain(v){
 
 await req('asset',{v});if(active==v&&$('#why'))$('#why').textContent='正在自动接收达人精灵原片'
 lastProgress=''
}
function downloadVideo(v){let a=V(v);if(!a.media){openVideo(v,true);return}let x=document.createElement('a');x.download=v+'.mp4';x.href='/data/'+a.media;x.click()}
async function batch(){
 let items=list.filter(r=>selected.has(r.ID)&&V(r.ID).kind=='视频')
 if(!items.length)return msg('请先勾选视频')
 
 let n=0,first
 for(let r of items){let pp=[...new Set(H(r.ID).map(h=>h.p))];if(pp.length!=1)continue;await req('create',{v:r.ID,p:pp[0]});first??={v:r.ID,p:pp[0]};n++}
 if(first){targetTask=first;draftDirty=false;pickDoc=0;go(3);window.scrollTo(0,0);await refresh(true)}
 msg('已提交 '+n+' 条，跨商品待选择 '+(items.length-n)+' 条');lastProgress=''
}
function coverCount(){let x=$('#coverage');if(!x)return;let a=st.videos.filter(v=>v.url&&v.kind=='视频');x.textContent='本地封面 '+a.filter(v=>v.cover).length+' / '+a.length+'　采集中 '+st.jobs.filter(j=>j.state=='执行中').length}
async function poll(){
 if(updating||!st)return
 updating=true
 try{
 let p=await req('progress'),sig=JSON.stringify([p.jobs,p.assets,p.poster,p.creation,p.count,p.processing,p.online,p.badPair,p.downloader,p.pause])
 const key=JSON.stringify([p.assets,p.creation,p.processing,p.online,p.badPair,p.downloader,p.pause])
 if(sig===lastProgress&&!libraryDeferred)return
 if(page===3&&key===studioProgress&&lastProgress){libraryDeferred=true;return}
 if(!await refresh(true,true))return
 studioProgress=key;lastProgress=sig;paintLink();paintImport()
 if(page===0)for(let item of st.products){
  const badge=document.querySelector('[data-p="'+item.id+'"] h3 .tag')
  if(badge)badge.textContent=new Set(st.hits.filter(h=>h.p==item.id&&V(h.v)?.kind==='视频').map(h=>h.v)).size+' 条视频'
 }
 if(!$('dialog').open||!active||!$('dialog #screen')||!V(active)||!$('dialog #why'))return
 let a=V(active)
 if(a.media&&!$('dialog #screen video')){$('dialog #screen').innerHTML=player(a,false);$('#why').textContent='原片已就绪，可播放';$('#controls').innerHTML=actions(a)}
 if(!a.media)$('#why').textContent=resource(active)
 }finally{updating=false}
}


async function copy(x){await navigator.clipboard.writeText(String(x));msg('已复制')}
function validate(t,p){
 let a=[...t.matchAll(/^(\d+(?:\.\d+)?)–(\d+(?:\.\d+)?)秒$/gm)],b=[...t.matchAll(/^口播：(.*)$/gm)],issues=[]
 if(Array.from(t).length>3500)issues.push('超长')
 if(!a.length||+a[0][1]!==0||+a.at(-1)[2]>15||a.some((m,i)=>+m[1]>=+m[2]||i&&+m[1]!==+a[i-1][2]))issues.push('时间轴')
 if(b.length!==a.length||b.some(m=>m[1].trim()!=='无'&&!/[ぁ-んァ-ン]/.test(m[1])))issues.push('口播请写日语或无')
 if(!t.includes('参考1：')||!t.includes('参考2：'))issues.push('引用')
 if(p&&!t.includes(P(p).rule))issues.push('商品锁待核验')
 if(/必ず痩せ|絶対|100%|治る|即効|保证瘦/.test(t))issues.push('功效风险')
 return Array.from(t).length+' / 3500　'+(issues.join('、')||(b.every(m=>m[1].trim()==='无')?'本段未编写台词':'日语口播 '+b.filter(m=>m[1].trim()!=='无').length+' 镜')+' · 格式通过，内容待复核')
}
async function regenerate(v,p){
 if(draftDirty)return msg('请先保存编辑，再生成新构想')
 return replicate(v,p)
}
const parts=()=>[...document.querySelectorAll('.part')].map(x=>x.value)
async function saveDoc(id){let d=st.docs.find(x=>x.id==id);const snapshot=parts(),editor=$('.bench');const saved=await req('save',{doc:id,v:d.v,p:d.p,parts:snapshot});await refresh(true);if(page!==3||editor!==$('.bench')||JSON.stringify(snapshot)!==JSON.stringify(parts()))return msg('已保存提交时的版本，后续编辑仍保留');const index=segment;draftDirty=false;targetTask=null;pickDoc=saved.doc;render();if(index)showSegment(index);msg('已保存新版本')}





// One entry per video/product pair. Use the same source and saved reference
// version as the chosen draft, even if another product shares its keyword.
function openVault(){
 modal('<h2>采集素材库</h2><p>已接收的原片按视频 ID 保存。继续创作会打开对应商品的最新指令。</p><div class=row><input class=grow id=vaultSearch placeholder="搜索商品、账号、标题或视频 ID" oninput="drawVault()"></div><div id=vaultRows></div><small>'+E(st.diag.library||st.diag.data+'\\collected')+'</small>')
 drawVault()
}
function drawVault(index=0){
 const q=$('#vaultSearch').value.normalize('NFKC').trim().toLowerCase()
 const items=[]
 for(const a of st.videos){
  if(!a.media||a.kind!=='视频'||!/^\d+$/.test(a.id))continue
  for(const p of new Set((byHit.get(a.id)||[]).map(h=>h.p))){
   const product=P(p)
   if(!product||![a.id,a.title,a.info.账号,product.name].join(' ').normalize('NFKC').toLowerCase().includes(q))continue
   const doc=st.docs.find(x=>x.v===a.id&&x.p===p)
   items.push({a,p,product,doc})
  }
 }
 items.sort((x,y)=>String(y.a.updated).localeCompare(String(x.a.updated)))
 const rows=items.slice(index*5,index*5+5)
 $('#vaultRows').innerHTML=(rows.map(({a,p,product,doc})=>'<div class=row style="padding:8px 0"><video style="width:122px;height:84px;background:#171421;border-radius:9px;object-fit:contain" controls preload=metadata poster="/data/'+E(a.cover)+'" src="/data/'+E(a.media)+'"></video><div class=grow style="min-width:0"><b>'+E(product.name)+' · '+duration(a.info.实测时长||a.sec)+'</b><div class=ell>'+E(a.info.账号)+' · '+E(a.id)+'</div><small>'+E(a.title?.slice(0,36))+'</small></div>'+btn(doc?'继续创作 #'+doc.id:'复刻指令',"useVault('"+a.id+"',"+p+","+(doc?.id||0)+")")+'</div>').join('')||'<p>暂无匹配的已入库视频。请在视频研究页点击「复刻指令」。</p>')+'<div class=row>'+(index?btn('上一页','drawVault('+(index-1)+')'):'')+'<small>共 '+items.length+' 条关联</small>'+(items.length>(index+1)*5?btn('下一页','drawVault('+(index+1)+')'):'')+'</div>'
}
function useVault(v,p,id){
 if(draftDirty&&!confirm('当前指令有未保存的修改，确认放弃并切换素材？'))return
 if(!V(v)?.media||!H(v).some(h=>h.p===p))return msg('原片或商品关联已变化，请刷新')
 if(id&&!st.docs.some(d=>d.id===id&&d.p===p&&d.v===v))return msg('指令与素材不匹配，请刷新')
 closeD()
 if(!id)return replicate(v,p)
 targetTask=null;draftDirty=false;pickDoc=id;render()
}
