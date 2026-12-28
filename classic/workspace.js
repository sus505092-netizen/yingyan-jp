const outlines=['M3 7l9-5 9 5v10l-9 5-9-5zM3 7l9 5 9-5M12 12v10M7 5l10 5','M4 5h16v14H4zM8 10v5m4-8v8m4-5v5','M3 5h18v14H3zM10 9l5 3-5 3z','M12 2q1 9 10 10-9 1-10 10Q11 13 2 12 11 11 12 2M4 2v4M2 4h4','M2 5h14v14H2zM16 10l6-4v12l-6-4','M20 9a8 8 0 10-1 9M20 3v6h-6','M4 12h16M12 4v16','M3 7h18M3 17h18M8 4v6M15 14v6','M3 13q5-10 9 0t9 0M3 8q5-10 9 0t9 0']
const icon=i=>'<svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.7"><path d="'+outlines[i]+'"/></svg>'
let offset=0,filterKey='',productQ='',cat='',runningList=[],activeProduct=1
$('#reload').innerHTML=icon(5)
function motion(toggle=true){
 if(toggle)localStorage.jpCalm=document.body.classList.contains('calm')?'0':'1'
 const off=localStorage.jpCalm==='1'||(!localStorage.jpCalm&&matchMedia('(prefers-reduced-motion: reduce)').matches)
 document.body.classList.toggle('calm',off)
 $('#motion').innerHTML=icon(8)+(off?'开启动效':'降低动效')
}
motion(false)
for(let i=0;i<21;i++)$('#sky').insertAdjacentHTML('beforeend','<i style="left:'+((13+i*37)%99)+'%;top:'+((7+i*17)%100)+'%;animation-delay:-'+i*1.7+'s"></i>')
let raf=0
onpointermove=e=>{if(!raf&&!document.body.matches('.calm'))raf=requestAnimationFrame(()=>{$('#portrait').style.translate=(e.clientX/innerWidth-.5)*10+'px '+(e.clientY/innerHeight-.5)*6+'px';raf=0})}
document.addEventListener('visibilitychange',()=>$('#sky').classList.toggle('paused',document.hidden))
function stats(pairs){$('#topStats').innerHTML=pairs.map(([label,v])=>'<div><small>'+label+'</small><b>'+fmt(v)+'</b></div>').join('')}
function render(){
 const shell=$('main')
 if(shell.dataset.screen!==String(page)){shell.dataset.screen=page;$('#aura').style.transform='translateX('+page*4+'vw)';shell.animate([{opacity:.64,transform:'translateY(4px)'},{opacity:1,transform:'none'}],{duration:240})}
 $('#head').textContent=pages[page]
 $('#eyebrow').textContent='0'+(page+1)+'   /   '+['PRODUCT LIBRARY','COLLECTION','VIDEO RESEARCH','SEEDANCE','PRODUCTION'][page]
 $('nav').innerHTML=pages.map((t,i)=>'<button class="'+(page===i?'on':'')+'" onclick="go('+i+')">'+icon(i)+t+'</button>').join('')
 $('#topStats').innerHTML=''
 $('#body').innerHTML='<div id=imports></div>'+[library,collection,research,studio,production][page]()
 paintLink();paintImport()
 if(page===0)catalog()
 if(page===1)showJobs()
 if(page===2)draw()
 if(page===3){const d=taskDoc();if(d)pickDoc=d.id;mount();stats([['指令版本',st.docs.length],['分析任务',st.creation.length]])}
 if(page===4)loadMovies(true)
}
function pager(total,n,fn){
 const max=Math.max(1,Math.ceil(total/n));offset=Math.max(0,Math.min(max-1,offset))
 return '<div class=pager><span>共 '+total+' 条</span><button '+(!offset?'disabled':'')+' onclick="offset--;'+fn+'()">‹</button>'+ (offset+1)+' / '+max+'<button '+(offset>=max-1?'disabled':'')+' onclick="offset++;'+fn+'()">›</button></div>'
}
function library(){
 return '<div class=bar><input placeholder="搜索商品或多语言关键词" value="'+E(productQ)+'" oninput="productQ=this.value;offset=0;catalog()">'+sel([['','全部分类'],...[...new Set(st.products.map(x=>x.category||x.name))].map(v=>[v,v])],cat,'cat=this.value;offset=0;catalog()')+'<button class=prime onclick="product(0)">＋ 新增商品</button></div><div id=products></div><div id=pages></div>'
}
function catalog(){
 if(!$('#products'))return
 const a=st.products.filter(x=>(!cat||cat===(x.category||x.name))&&[x.name,x.kw,...Object.values(x.terms||{}).flat()].join(' ').toLowerCase().includes(productQ.toLowerCase()))
 const n=innerWidth<=1150?6:8
 stats([['研究商品',st.products.length],['入库视频',st.videos.filter(x=>x.kind==='视频').length],['指令版本',st.docs.length]])
 $('#pages').innerHTML=pager(a.length,n,'catalog')
 $('#products').innerHTML=a.slice(n*offset,n*(offset+1)).map(x=>{
 const p=x.id,count=new Set(st.hits.filter(h=>h.p===p&&V(h.v)?.kind==='视频').map(h=>h.v)).size
 return '<article class="glass product" data-p="'+p+'"><button class=photo title="编辑商品资料与图片" onclick="product('+p+')">'+img(x.img)+'</button><div class=row><h3>'+E(x.name)+'</h3><button class=plain title="更多操作" onclick="moreProduct('+p+')">•••</button></div><div class=meta>视频 <b>'+count+'</b>　指令 <b>'+st.docs.filter(d=>d.p===p).length+'</b></div><div class=actions>'+btn('采集','collect('+p+')')+btn('研究','go(2,'+p+')')+btn('素材','product('+p+')')+'</div></article>'
 }).join('')+(a.length<n?'<button class="glass addNew" onclick="product(0)">'+icon(6)+'新增商品</button>':'')
}
function moreProduct(p){modal('<h2>'+E(P(p).name)+'</h2><p>'+E(P(p).rule)+'</p>'+btn('编辑资料与图片','product('+p+')')+btn('商品参考视频','reference('+p+')')+btn('识别与扩词','identify('+p+')'))}




let jobState='',lex=0
function collection(){
 activeProduct=pid||P(activeProduct)?.id||st.products[0]?.id
 return '<section class="bar">'+sel(prods(),activeProduct,'activeProduct=+this.value;lex=0;showJobs()')+btn('选择多语言关键词','collect(activeProduct)')+btn('链接解析 · DTK','parseLink()')+'<span class=grow></span>并发上限 '+sel([1,2,3,4,5].map(x=>[x,x]),st.cap,"run('cap',{cap:this.value})")+btn(st.pause?'恢复全部':'暂停全部',"run('pause')")+'<button class=prime onclick="collect(activeProduct)">＋ 新建采集</button></section><div id=lex class=glass></div><div id=jobs class=glass></div>'
}
function showJobs(){
 if(!$('#jobs'))return
 const all=st.jobs,live=all.filter(x=>x.state==='执行中').length,done=all.filter(x=>x.state==='已采样').length
 const rows=all.filter(x=>!jobState||x.state===jobState)
 const sum=k=>all.reduce((n,j)=>n+(j[k]||0),0)
 stats([['任务数',all.length],['执行中',live],['已读取',sum('n')],['新增',sum('added')],['重复',sum('dups')],['失败',all.filter(x=>x.state==='失败').length]])
 const languages=langs()
 $('#lex').innerHTML='<div class=row><h3>'+E(P(activeProduct)?.name)+' · 多语言检索词</h3><small>'+languages.length+' 种语言</small><span class=grow></span>'+btn('切换语言组','lex=(lex+4)%('+Math.ceil(languages.length/4)+'*4);showJobs()')+'</div><div class=terms>'+languages.slice(lex,lex+4).map(l=>'<button onclick="collect(activeProduct);document.getElementById(&quot;language&quot;).value=\''+l+'\';previewTerms()"><b>'+l+'</b><span class=ell>'+E(words(activeProduct,l).slice(0,2).join('、'))+'</span></button>').join('')+'</div>'
 const n=Math.max(3,Math.floor((innerHeight-(innerHeight<741?404:465))/43)),foot=pager(rows.length,n,'showJobs')
 const mode=sel([['','全部状态'],...[...new Set(all.map(j=>j.state).concat(jobState||[]))].map(k=>[k,k])],jobState,'jobState=this.value;offset=0;showJobs()')
 $('#jobs').innerHTML='<div class=row><h3>采集任务</h3><span class=grow>'+E(st.pause||st.health)+'</span><small>已采样 '+done+' / '+all.length+'</small>'+mode+'</div><div class="track '+(live?'busy':'')+'"><i style="width:'+(all.length?100*done/all.length:0)+'%"></i></div><div class=queue><div class=jobRow>'+['商品','语言','关键词','状态','读取','新增','重复','失败尝试','操作'].map(t=>'<small>'+t+'</small>').join('')+'</div>'+rows.slice(n*offset,n*(offset+1)).map(j=>{
 let active=['等待','执行中'].includes(j.state)
 return '<div class="jobRow '+(j.state==='失败'?'warn':'')+'">'+[P(j.p)?.name,j.lang,j.q,j.state,j.n,j.added,j.dups,j.errors].map(t=>'<span class=ell title="'+E(t)+'">'+E(t)+'</span>').join('')+'<div>'+ (j.state==='全局暂停'?'请恢复全部':btn(active?'暂停':j.state==='已采样'?'重采':j.state==='暂停'?'恢复':'重试',"job("+j.id+",'"+(active?'暂停':'等待')+"')"))+(active||j.state==='暂停'?btn('取消',"job("+j.id+",'取消')"):'')+btn('详情','jobInfo('+j.id+')')+'</div></div>'
 }).join('')+'</div>'+foot
}
function jobInfo(id){const j=st.jobs.find(x=>x.id===id);modal('<h2>'+E(j.q)+'</h2><p>'+E(j.lang)+' · '+E(j.state)+' · 已尝试 '+E(j.tries)+' 次</p><p>'+E(j.note||'没有附加信息')+'</p>')}

function selectLanguage(k){lang=k;draw()}
function sortDirection(k){dir=Number(k);draw()}
function research(){
 const options=(xs,choice,handler)=>sel(xs.map(x=>[x,names[x]||x]),choice,handler+';draw()')
 return '<div class="bar search">'+sel([[0,'全部商品'],...prods()],pid,'pid=+this.value;draw()')+'<input id=search placeholder="标题、达人、关键词或视频 ID" value="'+E(query)+'" oninput="query=this.value;schedule()">'+sel([['','全部语言'],...langs().concat('补充','未提供').map(k=>[k,k])],lang,'selectLanguage(this.value)')+sel([['','全部市场'],...[...new Set(st.videos.map(a=>a.info.市场||'未提供'))].map(x=>[x,x])],market,'market=this.value;draw()')+options(['视频','图文','待核验','处理中'],kind,'kind=this.value')+options(['播放','点赞','出单','GMV','互动率','发布时间','时长','评论','分享','收藏数','点赞率','粉丝','售价','相关性'],order,'order=this.value')+sel([[-1,'降序'],[1,'升序']],dir,'sortDirection(this.value)')+'</div><div class="row tools">'+btn('区间筛选','advanced()')+btn(fav?'显示全部':'我的收藏','fav=!fav;render()')+btn('导入原片','upload()')+btn('批量复刻','batch()')+btn('重置','go(2)')+'<small class=grow id=coverage></small>'+sel([2,3,4,5,6].filter(i=>i<=Math.max(2,Math.floor(innerWidth*.5/145))).map(i=>[i,i+' 列']),Math.min(columns,Math.max(2,Math.floor(innerWidth*.5/145))),'columns=+this.value;localStorage.jpcols=columns;draw()')+'</div><div class=research><section id=results></section><section class=glass id=focus></section></div>'
}
function advanced(){modal('<h2>时间和指标范围</h2>'+limits()+btn('应用','closeD()')+btn('清空范围','bounds={};draw();closeD()'))}
function curve(){
 const a=list.filter(x=>x.播放!=null&&x.发布时间).sort((x,y)=>String(x.发布时间).localeCompare(String(y.发布时间))).slice(-24)
 if(a.length<2)return '<small>有发布日期的样本不足</small>'
 const max=Math.max(1,...a.map(x=>x.播放))
 const pts=a.map((x,i)=>[3+i*294/(a.length-1),46-42*x.播放/max])
 return '<div class=plot><small>最近 '+a.length+' 条 · 单条播放量（按发布日）</small><svg viewBox="0 0 300 50" preserveAspectRatio="none"><path d="M3 48L'+pts.join('L')+'L297 48Z" fill="#8871d82a"/><polyline fill="none" stroke="#8463c8" stroke-width="2" points="'+pts.join(' ')+'"/>'+pts.map(([x,y],i)=>'<circle fill="#7754bf" cx="'+x+'" cy="'+y+'" r="2.6"><title>'+E(a[i].发布时间)+' · '+fmt(a[i].播放)+'</title></circle>').join('')+'</svg></div>'
}
function renderVideos(passive=false){
 let sig=JSON.stringify([pid,lang,market,kind,query,bounds,order,dir,fav,columns])
 if(sig!==filterKey){filterKey=sig;offset=0;passive=false}
 const n=Math.min(columns,Math.max(2,Math.floor(innerWidth*.5/145))),foot=pager(list.length,n,'renderVideos'),sub=list.slice(n*offset,n*(offset+1))
 stats([['筛选结果',list.length],['有原片',list.filter(x=>V(x.ID).media).length],['已勾选',selected.size]])
 const root=$('#results'),grid=root.querySelector('.vids')
 if(passive&&grid&&+grid.style.getPropertyValue('--n')===n){
  for(let i=0;i<sub.length;i++){
   const r=sub[i],node=grid.children[i],html=card(r)
   if(!node)grid.insertAdjacentHTML('beforeend',html)
   else if(node.dataset.v!==r.ID)node.outerHTML=html
   else{
    const t=document.createElement('template');t.innerHTML=html
    const fresh=t.content.firstElementChild
    for(const [k,child] of Array.from(fresh.children).entries()){
     const old=node.children[k]
     if(old.classList.contains('art')){
      const picture=old.querySelector('.picture'),next=child.querySelector('.picture')
      if(picture.innerHTML!==next.innerHTML)picture.innerHTML=next.innerHTML
     }else if(old.outerHTML!==child.outerHTML)old.replaceWith(child.cloneNode(true))
    }
   }
  }
  while(grid.children.length>sub.length)grid.lastElementChild.remove()
  const pagerEl=root.querySelector('.pager')
  if(pagerEl.dataset.total!==String(list.length)){pagerEl.outerHTML=foot;root.querySelector('.pager').dataset.total=list.length}
 }else root.innerHTML='<div class=vids style="--n:'+n+'">'+sub.map(card).join('')+'</div>'+foot
 if(sub.length)focusVideo(sub.find(x=>x.ID===focusId)?.ID||sub[0].ID)
 else $('#focus').textContent='暂无匹配记录，请调整筛选条件'
}
function tickVideo(id,on){on?selected.add(id):selected.delete(id);$('#topStats div:last-child b').textContent=selected.size}
function shortMetrics(r){
 return '<div class=metrics>'+['播放','点赞','评论','互动率'].map(k=>'<div title="'+E(value(r,k))+'"><span>'+(names[k]||k)+'</span><strong>'+(k!=='互动率'&&r[k]>=10000?+(r[k]/10000).toFixed(1)+'万':value(r,k))+'</strong></div>').join('')+'</div>'
}
function card(r){
 const v=r.ID,a=V(v),id="'"+v+"'"
 return '<article class="clip glass" data-v="'+v+'"><div class=art><input type=checkbox '+(selected.has(v)?'checked':'')+' onchange="tickVideo('+id+',this.checked)"><button class=picture onclick="focusVideo('+id+')">'+poster(a)+'</button></div><h4 class=ell title="'+E(r.标题)+'">'+E(r.标题)+'</h4><small class=ell>@'+E(r.账号)+'</small><small>'+E(r.发布时间)+'</small>'+shortMetrics(r)+'<div class=linkbar>'+btn('详情','openVideo('+id+')')+(kind==='视频'?btn('复刻指令','replicate('+id+')'):'')+'</div></article>'
}
function focusVideo(id){
 const a=V(id),r=list.find(x=>x.ID===id),el=$('#focus')
 if(!a||!el||!r)return
 document.querySelectorAll('.clip').forEach(c=>c.classList.toggle('focused',c.dataset.v===id))
 const key=JSON.stringify([id,a.media,a.cover,a.fav,a.title,a.url,a.sec,r.账号,r.发布时间,resource(id),a.info.AI拆解,a.info.视觉复核,a.info.时间轴])
 if(el._key===key&&el.querySelector('.peek')){
  const plot=el.querySelector('.plot')
  if(plot)plot.outerHTML=curve()
  return
 }
 el._key=key
 const prior=focusId===id&&el.querySelector('video')
 const keep=prior&&prior.getAttribute('src')==='/data/'+a.media
 focusId=id
 const text=a.info.AI拆解||a.info.视觉复核||a.info.时间轴||(a.media?'已缓存原片 · '+duration(a.sec):resource(id))
 const html='<div class=row><h3 class=grow>视频研究</h3>'+btn('完整分析','openVideo(focusId)')+'</div><div class=peek>'+(keep?'':player(a,false))+'</div><h4 class=ell title="'+E(a.title)+'">'+E(a.title)+'</h4><small class=ell>@'+E(r.账号)+' · '+E(r.发布时间)+'</small>'+actions(a)+'<div class=buttons>'+btn('下载原片','downloadVideo(focusId)')+(a.url?btn('评论 · DTK','comments(focusId)'):'')+'</div><small class=ell title="'+E(text)+'">'+E(text)+'</small>'+curve()
 if(!keep){el.innerHTML=html;return}
 // A detached video pauses even when reinserted in the same frame.
 const next=document.createElement('template');next.innerHTML=html
 const peek=el.querySelector('.peek')
 while(peek.nextSibling)peek.nextSibling.remove()
 el.append(...Array.from(next.content.children).slice(2))
}

let candidateIndex=0,movieKey='',movieFilter='',movieSig='',requestNo=0,checkingMovie=false
const taskKey=r=>r.doc+'-'+r.i
function statusText(r){
 if(!r.file&&r.matches?.length)return '已取回 '+r.matches.length+' 条同指令成片，请预览后选择。'
 if(/Target page|browser has been closed/.test(r.status))return '浏览器窗口已关闭，需核对平台成片'
 return r.status
}
function group(r){
 if(!r.file&&r.matches?.length)return '待核对'
 if(r.file)return r.usable?'已完成':'待核对'
 if(/已取消/.test(r.status))return '已取消'
 if(/中断|人工核对|存在同指令|禁止重提/.test(r.status))return '待核对'
 if(/失败|暂停|错误/.test(r.status))return '异常'
 if(/等待|待确认|排队/.test(r.status)&&!r.status.includes('已提交'))return '等待中'
 return '制作中'
}
function production(){return '<div class=bar>'+sel(['','等待中','制作中','已完成','待核对','异常','已取消'].map(x=>[x,x||'全部任务']),movieFilter,'movieFilter=this.value;offset=0;showMovies()')+'<span class=grow id=summary>读取本地记录…</span>'+btn('刷新任务','loadMovies(true)')+'<button class=prime onclick="go(3)">进入工作台</button></div><div id=movies></div>'}
async function checkMovie(file){
 const v=document.createElement('video')
 return new Promise(resolve=>{
 const t=setTimeout(()=>done(false),10000)
 function done(x){clearTimeout(t);v.onloadeddata=v.onerror=null;v.removeAttribute('src');v.load();resolve(x)}
 v.onloadeddata=()=>done(v.videoWidth>0&&v.duration>0);v.onerror=()=>done(false);v.muted=true;v.src='/data/'+encodeURIComponent(file)
 })
}
let dailyChecked=0
async function loadMovies(force=false){
 const id=++requestNo
 const [data,day]=await Promise.all([req('records'),req('deliveries')]),sig=JSON.stringify([data,day.count])
 if(page!==4||id!==requestNo||(!force&&sig===movieSig))return
 for(const r of data)if(r.file)r.usable=await checkMovie(r.file)
 if(page!==4||id!==requestNo)return
 dailyChecked=day.count;movieSig=sig;runningList=data;showMovies()
}
function showMovies(){
 if(!$('#movies'))return
 const a=runningList.filter(r=>!movieFilter||group(r)===movieFilter),count=k=>runningList.filter(r=>group(r)===k).length
 stats(['等待中','制作中','已完成','待核对','异常'].map(k=>[k,count(k)]))
 $('#summary').textContent='共 '+runningList.length+' 个分段任务 · 今日整片已验收归档 '+dailyChecked+' 条'
 const n=Math.max(3,Math.floor((innerHeight*.78-140)/91)),pg=pager(a.length,n,'showMovies'),slice=a.slice(n*offset,n*(offset+1))
 const current=slice.find(r=>taskKey(r)===movieKey)||slice[0]
 movieKey=current?taskKey(current):''
 $('#movies').innerHTML='<section class="glass queue"><div class=row><h3 class=grow>制作队列</h3><small>自动同步 · Symphony</small></div>'+slice.map(r=>{
 const state=group(r),progress=r.status.match(/(\d+)\s*%/),key=taskKey(r)
 return '<button class="movieRow '+(key===movieKey?'on':'')+'" onclick="movieKey=\''+key+'\';showMovies()">'+img(P(st.docs.find(x=>x.id===r.doc)?.p)?.img)+'<div><b>'+E(r.name)+' · #'+r.doc+' '+r.label+' 段</b><small class=ell>'+E(r.model||'未记录模型')+' · '+E(r.cost||'未报价')+'</small><div class="track '+(state==='制作中'&&!progress?'busy':'')+'"><i style="width:'+(state==='已完成'?100:progress?Math.min(100,+progress[1]):0)+'%"></i></div></div><span class="'+(['待核对','异常'].includes(state)?'warn':'tag')+'">'+state+(progress?' '+progress[0]:'')+'</span></button>'
 }).join('')+'<div class=grow></div>'+pg+'</section><section class="glass film"></section>'
 const el=$('.film')
 if(!current){el.textContent='暂无对应的生成任务';return}
 const r=current,ok=r.file&&r.usable
 const variants=!ok&&r.matches?.length?r.matches:[]
 if(candidateIndex>=variants.length)candidateIndex=0
 const ref=variants[candidateIndex]
 const preview=ref?'<div class=buttons>'+variants.map((f,i)=>'<button class="'+(i===candidateIndex?'on':'')+'" onclick="candidateIndex='+i+';showMovies()">候选 '+(i+1)+'</button>').join('')+'</div><video controls preload=metadata src="/data/'+E(ref)+'"></video>':''
 el.innerHTML='<h3>'+E(r.name)+' · '+r.label+' 段</h3>'+(preview|| (ok?'<video controls src="/data/'+E(r.file)+'"></video>':'<div class=blank>'+icon(4)+'<b>'+group(r)+'</b><small>'+(r.file?'本地文件无法播放':'暂无已核验成片')+'</small></div>'))+'<p>'+E(statusText(r))+'</p><small>'+E(describeParams(r)||'旧记录未提供参数')+'</small><small class=path>保存位置 · '+E(st.diag.data)+(ok||ref?' / '+E(r.file||ref):'')+'</small><div class=buttons>'+btn('查看指令','openDoc('+r.doc+','+r.i+')')+(ref?'<a download href="/data/'+E(ref)+'">下载候选</a>'+btn('绑定此片','bindCandidate()'):ok?'<a download href="/data/'+E(r.file)+'">下载 MP4</a>'+btn('验收整片并归档','acceptDelivery('+r.doc+')')+btn('重新生成','openDoc('+r.doc+','+r.i+',true)'):r.ready?btn('核对积分','openDoc('+r.doc+','+r.i+')'):r.values&&/^(中断|已确认)/.test(r.status)?btn('检查回传','recoverTask('+r.doc+','+r.i+')'):['异常','已取消'].includes(group(r))?btn('重新生成','openDoc('+r.doc+','+r.i+')'):'')+'</div>'
}
async function bindCandidate(){
 const r=runningList.find(x=>taskKey(x)===movieKey),pick=r.matches[candidateIndex]
 if(!confirm('确认把候选 '+(candidateIndex+1)+' 绑定到 #'+r.doc+' '+r.label+' 段？'))return
 if(!await checkMovie(pick))return msg('成片无法播放，请检查本地文件')
 await req('retrieve',{doc:r.doc,i:r.i,pick});await loadMovies(true)
}
async function recoverTask(doc,i){await req('retrieve',{doc,i});await loadMovies(true)}
function openDoc(doc,i,renew=false){
 pickDoc=doc;targetTask=null;draftDirty=false;go(3)
 if($('.part'))showSegment(i)
 if(renew&&confirm('保存一份新版本用于再次生成？原成片保留，提交前仍需确认积分。'))saveDoc(doc)
}
setInterval(()=>{if(page===4&&!document.hidden&&!checkingMovie){checkingMovie=true;loadMovies().finally(()=>checkingMovie=false)}},4000)
let resizeJob
onresize=()=>{clearTimeout(resizeJob);resizeJob=setTimeout(()=>{if(!st)return;[catalog,showJobs,renderVideos,()=>{},showMovies][page]()},120)}


function acceptDelivery(doc){
 const field=document.createElement('input')
 field.type='file';field.accept='video/mp4'
 field.onchange=async()=>{
  const f=field.files[0];if(!f)return
  if(!confirm('版本 #'+doc+' · '+f.name+'\n请确认已完整播放最终整片，商品、所有分段衔接、字幕和声音均合格。确认后复制到本机当天成品目录并计数。'))return
  try{
   const x=await req('delivery/'+doc,f)
   await loadMovies(true);msg('整片已归档至 '+x.file)
  }catch(e){msg(e.message)}
 }
 field.click()
}
