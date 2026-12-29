let segment=0,materialList=[], renderState=[],refVersion=0
function board(a,p,d,state,content){
 
 const root='<div class="bench" data-source="'+a.id+'" data-p="'+(p||0)+'" data-doc="'+(d?.id||0)+'">'
 return root+'<section class="zone src"><h3>01　原视频 · 参考 2</h3><div id=screen>'+player(a,false)+'</div><h4>'+E(P(p)?.name||'待选商品')+' · '+duration(a.info.实测时长||a.sec)+'</h4><small>'+E(a.info.账号?'@'+a.info.账号:a.title)+'</small><p>'+E(a.id)+'</p><div id=clipStatus></div><div id=clipView></div>'+btn('重新选择视频','go(2)')+'</section>'+
 '<section class="zone refs"><div class=refGroups><div><h3>02　商品参考图</h3><div id=primary></div></div><div><h3>03　额外参考素材</h3><div id=strip></div></div></div><small id=binding></small></section>'+
 '<section class="zone compose"><div class=zoneTitle><h3>04　视频拆解与复刻指令</h3>'+tag(state)+'</div><div class=voiceSummary><button class=inspect onclick="openDirection()">分镜分析与审核 ↗</button>'+(d?'<button id=voiceRetry onclick="retrySpeech(this)" title="分析原片语音并生成新的分镜版本，保留历史稿">重新识别口播</button>':'')+'</div><div id=creation>'+content+'</div></section>'+
 '<section class="zone movie"><h3>05　AI 视频生成</h3><select aria-label="生成渠道" style="width:100%;margin-bottom:8px" onchange="jmSelect(this.value)"><option value="sym">Symphony · JSON</option><option value="web">即梦网页版 · 新对话</option><option value="jm">即梦 CLI · 画布</option></select><div id=output style="overflow-y:auto"></div></section></div>'
}
function scope(){let el=$('.bench');return el&&{v:el.dataset.source,p:+el.dataset.p,doc:+el.dataset.doc}}
async function mount(){
 let el=$('.bench'),s=scope();if(!s)return
 recordsDoc=0;segment=0;renderState=[];materialList=[];viewReport=null
 if(s.doc){edit(s.doc);showSegment(0);readDirection(s,el)}else if(s.p)refreshClip()
 paintOutput()
 if(!s.p)return
 let data=await req('materials',s)
 if(el!==$('.bench'))return
 materialList=data.items;refVersion=data.rev;drawRefs();await syncOutput()
 if(el===$(".bench")&&!jmMode&&!liveParams&&!syncing){
  await fetchPrefs(undefined,true)
  if(el===$(".bench")&&!jmMode&&!studioPrefs.values&&!renderState.some(x=>x.ready))fetchPrefs()
 }
}
function drawRefs(){
 const tiles=materialList.map((x,i)=>i===1?'':'<div class="ref" draggable="'+(i>=2)+'" ondragstart="event.dataTransfer.setData(\'text/plain\','+i+')" ondragover="event.preventDefault()" ondrop="dropRef(event,'+i+')"><button onclick="previewRef('+i+')">'+(x.type==='video'?'<video muted preload=metadata src="/data/'+E(x.video)+'"></video>':img(x.file))+'<span>参考 '+(i+1)+'</span></button>'+(i<2?'<b>'+E(x.role)+'</b>':sel((x.video?['参考视频']:['商品图','人物图','场景图']).map(k=>[k,k]),x.role,"changeRef("+i+",this.value)"))+(i<2?'':'<div>'+btn('替换','pickRef('+i+')')+btn('移除',"modifyRefs('remove',"+i+")" )+'</div>')+'</div>')
 $('#primary').innerHTML=tiles[0]||''
 $('#strip').innerHTML=tiles.slice(2).join('')+'<button class=addRef onclick="pickRef()">＋<br>添加参考素材</button>'
 $('#binding').textContent='参考 1 锁定商品外观，参考 2 为左侧视频片段。附加视频同样校验时长。'
}
function previewRef(i){
 const x=materialList[i]
 modal('<h3>参考 '+(i+1)+' · '+E(x.role)+'</h3>'+(x.video?'<video controls style="max-width:100%;max-height:70vh" src="/data/'+E(x.video)+'"></video>':img(x.file)))
}
function pickRef(i=-1){
 modal('<h2>'+(i<0?'添加':'替换')+'参考素材</h2><select id=refRole>'+opt(['商品图','人物图','场景图','参考视频'].map(x=>[x,x]),materialList[i]?.role)+'</select><input id=refInput type=file accept="image/*,video/*"><p>仅用于当前商品与原片。视频将按时长处理为 MP4，分镜图仅用于分析。</p>'+btn('保存素材','storeRef('+i+',this)'))
}
async function storeRef(i,button){
 const s=scope(),f=$('#refInput').files[0],r=$('#refRole').value
 if(!f)return msg('请选择素材')
 button.disabled=true
 try{
  const item=await req('material-upload/'+s.p+'/'+s.v+'/'+encodeURIComponent(r),f)
  await modifyRefs('put',i,item);closeD()
 }finally{button.disabled=false}
}
function changeRef(i,role){return modifyRefs('put',i,{...materialList[i],role})}
function dropRef(e,i){
 e.preventDefault();const j=+e.dataTransfer.getData('text/plain')
 if(Number.isInteger(j)&&i>=2&&j>=2&&j<materialList.length&&i!==j)modifyRefs('move',j,i)
}
async function modifyRefs(op,i,item){
 const s=scope(),items=materialList.slice()
 if(draftDirty){drawRefs();return msg('请先保存指令编辑')}
 if(op==='move')items.splice(item,0,items.splice(i,1)[0])
 else if(op==='remove')items.splice(i,1)
 else if(i<0)items.push(item)
 else items[i]=item
 try{
  await req('materials',{...s,rev:refVersion,items:items.slice(2)})
  if(scope()?.v!==s.v||scope()?.p!==s.p)return
  if(s.doc||st.creation.some(t=>t.v===s.v&&t.p===s.p&&t.state==='生成中'))await replicate(s.v,s.p)
  else await mount()
 }catch(e){drawRefs();throw e}
}
function showSegment(i){
 if(segment!==i)jmInfo=''
 segment=i;refreshClip()
 document.querySelectorAll('#creation .pane').forEach((x,j)=>x.hidden=i!==j)
 document.querySelectorAll('.seg > button').forEach((x,j)=>x.classList.toggle('on',i===j))
 paintOutput()
}
function edit(id){
 jsonMode=false
 const d=st.docs.find(x=>x.id===id),lines=JSON.parse(d.doc)
 $('#creation').innerHTML='<div class=seg>'+lines.map((t,i)=>btn(String.fromCharCode(65+i)+'段 · '+([...t.matchAll(/^.+–([\d.]+)秒$/gm)].at(-1)?.[1]||'?')+'秒','showSegment('+i+')')).join('')+'</div>'+lines.map(t=>'<div class=pane><textarea class=part oninput="draftDirty=true;this.nextSibling.textContent=validate(this.value,'+d.p+')">'+E(t)+'</textarea><small>'+validate(t,d.p)+'</small><textarea class=symPreview aria-label="Symphony JSON" readonly hidden spellcheck=false></textarea><small hidden></small></div>').join('')+'<div class=command>'+btn('保存新版本','saveDoc('+id+')')+btn('换个构想',"regenerate('"+d.v+"',"+d.p+")")+'<button id=symView onclick="symView()">提交预览</button><button id=symCopy onclick="symCopy()">复制分镜</button>'+'</div>'
}
let recordsSeq=0,recordsDoc=0
const joinSegments=new Set()
function withTail(doc,i){
 return i>0&&joinSegments.has(doc+','+i)&&renderState.some(x=>x.doc===doc&&x.i===i-1&&x.file&&x.status==='已校验')
}
function segmentMode(doc,i){
 if(!doc||!i)return ''
 const ready=renderState.some(x=>x.doc===doc&&x.i===i-1&&x.file&&x.status==='已校验')
 const tag=String.fromCharCode(65+i)+' 段'
 return '<div class="segmentMode">'+(ready?'<label><input type="checkbox" '+(withTail(doc,i)?'checked':'')+' onchange="toggleTail(this.checked)"> 承接上段末帧</label>':'')+'<small>'+tag+(withTail(doc,i)?' · 关联上段成片':' · 独立制作，无需等待上段')+'</small></div>'
}
function toggleTail(on){
 const id=scope().doc+','+segment
 if(on)joinSegments.add(id);else joinSegments.delete(id)
 paintOutput()
}
function creditLimit(){
 const m=/^([0-9]+) 积分$/.exec(studioPrefs.cost||'')
 return m?Number(m[1]):null
}
const submitting=new Set()
async function syncOutput(){
 const el=$('.bench'),s=scope();if(!s?.doc)return
 const seq=++recordsSeq
 const rows=await req('records')
 if(el!==$('.bench')||seq!==recordsSeq)return
 const first=recordsDoc!==s.doc;recordsDoc=s.doc
 const next=rows.filter(r=>r.doc===s.doc)
 if(first||JSON.stringify(next)!==JSON.stringify(renderState)){
  renderState=next;
  if(el===$('.bench')){paintOutput();paintClip()}
 }
}
let studioPrefs={},syncing=false,syncError='',liveParams=false,pendingModel=''
async function fetchPrefs(values,read=false){
 if(syncing)return
 syncing=true;syncError='';pendingModel=values?.model||''
 if(scope())paintOutput()
 try{
  const key=scope()?.doc,idx=segment
  const next=await req('parameters',{values,read})
  if(!read&&(key!==scope()?.doc||idx!==segment))throw Error('已切换分段，请重新核对模型及报价')
  if(!read){
   const active=next?.values?.model
   if(!active||(pendingModel&&active!==pendingModel)||!next.models?.some(m=>m.name===active&&m.availability==='verified'&&!m.reason))
    throw Error('未核实网页选中目标模型，已保留原有配置')
  }
  studioPrefs=next
  liveParams=!read
 }catch(e){syncError=(pendingModel?pendingModel+' 同步失败。':'')+e.message;liveParams=false}
 finally{syncing=false;pendingModel='';if(scope())paintOutput()}
}
function changeParam(key,value){
 const v=studioPrefs.values
 if(key==='model')return fetchPrefs({model:value,previous:v})
 fetchPrefs({...v,[key]:key==='seconds'?Number(value):key==='audio'?value==='true':value})
}
function describeParams(r){
 const v=r?.values
 return [r?.model,v&&v.seconds+'秒',v?.resolution,v?.ratio,v&&(v.audio?'有声':'静音'),r?.cost,r?.eta&&'预计 '+r.eta,r?.at].filter(Boolean).join(' · ')
}
function settingsGrid(r,editable){
 const {values:v,choices:c,models,at}=studioPrefs
 const refresh=syncing?'正在同步 Symphony 网页…':btn('核验并选择 2.0 标准版','checkStandard20()')+btn('复制 2.0 标准版 API JSON 模板','copyStandard20()')+btn('刷新模型与报价','fetchPrefs()')+(syncError?btn('使用网页默认模型','fetchPrefs({})'):'')
 const warn=syncError?'<p class=pWarn>'+E(syncError)+'</p>':''
 if(!editable)return '<div class=quote>'+E(describeParams(r))+'</div>'
 if(!v)return warn+'<div style="display:grid;gap:4px">'+refresh+'</div>'
 const disabled=syncing?' disabled':''
 const field=(label,body)=>'<label><small>'+label+'</small>'+body+'</label>'
 const drop=(key,opts,one=false)=>'<select data-key="'+key+'" onchange="changeParam(\''+key+'\',this.value)" '+(one?'disabled':disabled)+'>'+opts+'</select>'
 const choice=(label,key)=>field(label+(c[key].length===1?' · 仅此选项':''),drop(key,opt(c[key].map(t=>[String(t),typeof t==='boolean'?t?'开启':'关闭':t]),String(v[key])),c[key].length===1))
 const list=models.map(m=>{
  const blocked=liveParams&&m.availability==='disabled'
  const selected=m.name===(pendingModel||v.model)
  const state=syncing&&selected?'核验中':blocked?m.reason||'网页禁用':liveParams&&m.availability==='verified'&&m.name===v.model?'已核验':'待核验'
  const label=[m.name,m.rate?.replace(/credits?\s*\/\s*s/i,'积分/秒')||'积分未提供',m.eta||'时间未提供',state].join(' · ')
  return '<option '+(blocked?'disabled ':'')+(selected?'selected ':'')+'value="'+E(m.name)+'">'+E(label)+'</option>'
 }).join('')
 const d=c.range
 const time=d?field('目标时长 · '+d.min+'–'+d.max+' 秒','<span class=slide><input type=range data-key=seconds min="'+d.min+'" max="'+d.max+'" step="'+d.step+'" value="'+v.seconds+'" oninput="this.nextElementSibling.textContent=this.value+\' 秒\'" onchange="changeParam(\'seconds\',this.value)"'+disabled+'><b>'+v.seconds+' 秒</b></span>'):choice('目标时长','slot')
 return warn+'<div class=paramGrid>'+field('生成模型',drop('model',list))+time+field(liveParams||syncing?'所需积分':'上次报价','<strong>'+E(syncing?'核对中':studioPrefs.cost||'未提供')+'</strong>')+
 choice('分辨率','resolution')+choice('视频比例','ratio')+choice('生成音频','audio')+
 field('预计生成时间',E(syncing?'核对中':studioPrefs.eta||'未提供'))+field('当前模型状态',syncing?'正在同步…':liveParams?'网页已选中':syncError?'同步失败 · 未提交':'缓存 · 待核验')+'<div style="flex-direction:column">'+refresh+'</div></div>'+
 '<p class=psInfo>参数读取于 '+E(at)+' · '+(parts()[segment]?.includes('【导演构想】')?'按目标 '+v.seconds+' 秒编排，参考片独立计时。':'参考片时长独立校验。')+' 以提交前网页报价为准。</p>'
}
function taskRing(text,step,labels){
 const match=/^平台任务\s*·\s*(\d+(?:\.\d+)?)\s*%$/.exec(text)
 const pct=match&&+match[1]<=100?+match[1]:null
 return '<div class="taskRing" role="status"><div class="jpProgressDial"><svg viewBox="0 0 120 120" aria-hidden="true" class="'+(pct===null?'turn':'')+'"><circle cx="60" cy="60" r="51"/><circle cx="60" cy="60" r="51" pathLength="100" stroke-dasharray="'+(pct??24)+' 100"/></svg><strong>'+(pct===null?labels[step]:pct+'%')+'</strong></div><b>'+E(text)+'</b><div class="trackSteps">'+labels.map((x,i)=>'<span class="'+(i===step?'now':i<step?'past':'')+'">'+x+'</span>').join('')+'</div></div>'
}
function paintOutput(){
 const s=scope();if(!s)return
 const target=$('#output')
 if(!target)return
 syncJSON()
 target.previousElementSibling.value=jmMode||'sym'
 target.previousElementSibling.disabled=jmBusy
 if(jmMode){target.innerHTML=segmentMode(s.doc,segment)+jmPanel(s);return}
 const r=renderState.find(x=>x.i===segment),id=s.doc+','+segment
 const editable=!r||/^(暂停|已取消|等待手动)/.test(r.status)
 const linkNote=editable?segmentMode(s.doc,segment):''
 let status=r?'<p>'+E(r.status==='已取消'&&r.upload?'上次已取消生成 · 上传已验证':statusText(r))+'</p>':''
 const busy=submitting.has(id)
 const task=!s.doc&&st.creation.find(t=>t.p===s.p&&t.v===s.v)
 const loading=task&&['等待','生成中'].includes(task.state)
 const running=r&&!editable&&!r.ready&&!r.file&&!r.matches?.length&&!/^(中断|已确认|存在同指令|失败|异常)/.test(r.status)
 if(busy||running){
  const text=running?statusText(r):'正在准备本段素材'
  const step=/下载|回传|取回/.test(text)?3:/平台任务|排队|生成中|提交中|核对平台记录/.test(text)?2:/上传|连接|网页|同步|填入/.test(text)?1:0
  status=taskRing(text,step,['准备','上传','生成','回传'])
 }else if(loading){
  const z=st.resources[s.v],stage=task.state==='生成中'?2:z==='转码中'?1:0
  status=taskRing(stage===2?task.note||'分析音轨与分镜，生成新指令':V(s.v)?.media?'已接收原片，等待分析':String(z||'等待接收原片'),stage,['获取原片','校验视频','生成指令'])
 }
 const action=busy?'<button class=goVideo disabled>正在提交…</button>':r?.file?'<video controls src="/data/'+E(r.file)+'"></video>':r?.ready?btn('确认消耗 '+E(r.cost)+' 并生成','resolveCost('+id+',true)')+btn('取消','resolveCost('+id+',false)'):!s.doc?'<p>指令保存后可准备生成。</p>':editable?'<button class=goVideo '+(syncing||!studioPrefs.values||syncError||creditLimit()===null?'disabled':'')+' onclick="prepare('+id+')">生成 '+String.fromCharCode(65+segment)+' 段 · '+E(studioPrefs.cost||'请刷新报价')+'</button>':''
 const login=/\[SYM_(AUTH|CHALLENGE)\]|登录|验证或检查积分/.test(syncError+' '+(r?.status||''))?btn('手动登录 Symphony（打开 Chrome）','loginSymphony()'):''
 const retry=r?.values&&!r.matches?.length&&!r.file&&/^(中断|已确认)/.test(r.status)?btn('重新检查成片 · 不再次生成','retrieveVideo('+id+')'):''
 const candidates=!r?.file&&r?.matches?.length?r.matches.map((f,j)=>'<div><video controls src="/data/'+E(f)+'"></video>'+btn('绑定候选 '+(j+1),'retrieveVideo('+id+','+j+')')+'</div>').join(''):''
 const panel=loading?'':busy?'<div class=quote>'+E(describeParams(studioPrefs))+'</div>':settingsGrid(r,editable)
 $('#output').innerHTML=panel+linkNote+status+login+action+retry+(candidates?btn('核对候选成片','reviewMatches()'):'')
 if(candidates)$('#output').dataset.matches=candidates
}

let clipSeq=0,clipData=null
async function refreshClip(retry=false){
 const el=$('.bench'),s=scope(),seq=++clipSeq,i=segment
 if(!s?.p||!V(s.v)?.media)return
 clipData=null
 $('#clipView').innerHTML=''
 $('#clipStatus').textContent='正在核验原片与剪辑时间轴…'
 async function loadClip(force){
  if(seq!==clipSeq||$('.bench')!==el)return
  const info=await req('clip',{...s,i,retry:force}).catch(e=>({error:e.message,state:'失败'}))
  if(seq!==clipSeq||$('.bench')!==el)return
  clipData=info
  paintClip()
  if(!info.file&&!info.error)setTimeout(()=>loadClip(false),1300)
  if(info.file)$('#clipView').innerHTML=btn('预览上传片段 · '+String.fromCharCode(65+i),'previewSegment()')
 }
 await loadClip(retry)
}
function previewSegment(){if(clipData?.file)modal('<h2>上传参考视频 · '+clipData.seconds+' 秒</h2><video controls autoplay src="/data/'+E(clipData.file)+'"></video>')}
function paintClip(){
 const c=clipData,el=$('#clipStatus')
 if(!el||!c)return
 if(c.error){el.innerHTML=E(c.error)+btn('重新校验','refreshClip(true)');return}
 if(!c.file){el.textContent=c.state;return}
 const r=renderState.find(t=>t.i===segment)
 const verified=r?.upload?.sha===c.hash
 const upload=verified?'已完成 · '+r.upload.labels[1]:r?.status?.startsWith('暂停')?'上传暂停':r?.status==='上传参考素材'?'上传中':'待上传'
 el.innerHTML=[['原片时长',c.original.toFixed(2)+' 秒'],['剪辑状态',c.state],['参考视频',c.seconds.toFixed(2)+' 秒'],['取用区间',c.start.toFixed(2)+' – '+(c.start+c.seconds).toFixed(2)+' 秒'],['视频校验','通过 · H.264'+(c.audio?' / AAC':' · 无音轨')],['Symphony',upload]].map(([k,v])=>'<div><small>'+k+'</small><b>'+E(v)+'</b></div>').join('')+(verified?'<small>上次验证 '+E(r.upload.at)+'</small>':'')
}
function reviewMatches(){modal($('#output').dataset.matches)}
async function retrieveVideo(doc,i,j){
 const pick=j==null?undefined:renderState.find(x=>x.i===i).matches[j]
 if(pick&&!confirm('已核对预览、商品和段号，确认关联此候选？'))return
 await req('retrieve',{doc,i,pick});if(pick)closeD();await syncOutput()
}
async function loginSymphony(){
 const r=await req('parameters',{manualLogin:true})
 if(r.message)msg(r.message)
}
async function resolveCost(doc,i,ok){await req('confirm',{doc,i,ok});await syncOutput()}

// Source evidence is separate from dialogue written into an editable shot.
function sourceVoice(r){
 const speech=r.语音识别,d=r.导演
 if(speech?.状态==='已转写')return d?.口播==='按镜日语'?'原片已转写 · 日语口播':'原片已转写 · 口播待核实'
 if(['待核实','转写失败'].includes(speech?.状态))return speech.状态==='待核实'?'原片口播待核实':'原片转写失败'
 if(speech?.状态)return speech.状态
 if(r.元数据?.audio===false||r.音频==='无音轨')return '无音轨'
 if(d?.口播==='全片静音'||d?.口播==='按镜日语')return d.口播
 return '旧稿 · 原片口播未核实'
}
async function retrySpeech(button){
 const s=scope()
 if(!s?.doc||button.disabled)return
 if(draftDirty)return msg('请先保存编辑，再重新识别口播')
 button.disabled=true
 try{
  // The old draft may carry different references from the current product.
  const [original,current]=await Promise.all([req('materials',s),req('materials',{v:s.v,p:s.p})])
  if(!button.isConnected||scope()?.doc!==s.doc)return
  if(draftDirty)return msg('请先保存编辑，再重新识别口播')
  const identity=state=>JSON.stringify(state.items.map(item=>[item.role,item.file,item.video]))
  if(identity(original)!==identity(current)||viewReport?.一致===false){
   const marker=identity(current)+'|'+current.rev
   if(button.dataset.confirm!==marker){
    button.dataset.confirm=marker
    button.textContent='按当前素材重识别'
    msg('当前商品资料或素材与旧稿不同。再次点击将用当前素材生成新稿，旧稿保留。')
    return
   }
  }
  return await replicate(s.v,s.p)
 }finally{if(button.isConnected)button.disabled=false}
}
function voiceEvidence(r){
 const info=r.语音识别
 const line=value=>'<p>'+E(value)+'</p>'
 const title='<b>'+E(sourceVoice(r))+'</b>'
 const dialogue=parts().map(part=>[...part.matchAll(/^口播：(.*)$/gm)].map(m=>m[1].trim()))
 const mappings=new Map()
 for(const x of r.话术对应||[]){
  // A saved or unsaved edit can invalidate an original cue-to-shot pairing.
  if(!x.日语||dialogue[String(x.段).charCodeAt(0)-65]?.[x.镜-1]!==x.日语)continue
  mappings.set(x.起点+'-'+x.终点,x.段+' 段 · 第 '+x.镜+' 镜　'+x.日语)
 }
 const transcript=(info?.片段||[]).map(x=>{
  const mapped=mappings.get(x.起点+'-'+x.终点)
  return '<p class=voiceCue><time>'+E(x.起点)+'–'+E(x.终点)+' 秒</time><span>'+E(x.文本)+(mapped?'<small>改写至 '+E(mapped)+'</small>':'')+'</span></p>'
 }).join('')
 const old=!info&&Array.isArray(r.转写)?r.转写.filter(Array.isArray).map(([t,text])=>line(t+' 秒起 · '+text)).join(''):''
 const details=info?[info.来源,info.说明].filter(Boolean).map(line).join(''):line(r.音频||'此版本没有保存原片转写。')
 const retry=!info&&sourceVoice(r).includes('未核实')?line('此旧稿没有已核实的口播记录。关闭此窗口后点击「重新识别口播」，即可按原片生成新版本。'):''
 const voiced=dialogue.map((lines,i)=>{
  const words=lines.filter(x=>x&&x!=='无')
  return line(String.fromCharCode(65+i)+' 段 · '+(words.join('　')||'本段未编写台词'))
 }).join('')
 return '<section>'+title+details+retry+transcript+old+'</section><section><b>当前分镜台词'+(draftDirty?' · 未保存':'')+'</b>'+voiced+'</section>'
}
let viewReport=null
async function readDirection(s,el){
 try{
  const r=await req('direction',s)
  if(el!==$('.bench'))return
  viewReport=r
  if(r.directParts)el.querySelector('.zoneTitle .tag').textContent='视频直用 · 保留原稿'
  if(r.directParts&&!draftDirty)el.querySelectorAll('textarea.part').forEach((t,i)=>{
   t.value=r.directParts[i];t.nextSibling.textContent=validate(t.value,s.p)
  })
  paintOutput()
  const bar=$('.seg')
  const inspect=el.querySelector('.inspect')
  const label=sourceVoice(r)
  const d=r.导演
  const concept=d?.构想?.split('｜')[0]
  inspect.textContent=[label,r.一致===false?'素材已变化':concept,'查看依据 ↗'].filter(Boolean).join(' · ')
  inspect.title=[d?.构想,label,r.语音识别?.说明||d?.依据].filter(Boolean).join('\n')
  if(!bar||!r.版本)return
  const modes=Object.entries(r.版本).map(([mode,id],i)=>'<button class="'+(s.doc===id?'chosen':'')+'" onclick="switchMode('+id+')">'+(mode==='技术草稿'?'视频直用':E(mode))+'</button>').join('')
  bar.insertAdjacentHTML('afterbegin','<span>'+modes+'</span>')
 }catch(e){if(el===$('.bench'))el.querySelector('.inspect').textContent='分析未载入 · '+e.message}
}
function switchMode(id){
 if(scope().doc===id)return
 if(draftDirty&&!confirm('尚有未保存修改，确定切换版本？'))return
 const i=segment
 pickDoc=id;targetTask=null;draftDirty=false;render()
 if(i&&i<parts().length)showSegment(i)
}
function openDirection(){
 const r=viewReport
 if(!r?.版本)return modal('<p>'+E(r?.来源||'尚无已保存的分层分析')+'</p>'+analysis(V(scope().v)))
 modal('<h2>'+E(P(scope().p).name)+' · '+E(r.模式)+' · '+E(r.来源)+'</h2><div class=directorTabs>'+['参考视频','商品使用','人物与环境','声音','最终指令','素材绑定','质量审核'].map((k,i)=>btn('0'+(i+1)+' '+k,'directionTab('+i+')')).join('')+'</div><div class=auditView></div>')
 directionTab(0)
}
function directionTab(i){
 const r=viewReport
 if(i===4){closeD();if(jsonMode)symView();$('.pane:not([hidden]) textarea.part')?.focus();return}
 document.querySelectorAll('.directorTabs button').forEach((b,j)=>b.classList.toggle('on',i===j))
 const p=t=>'<p>'+E(t)+'</p>'
 const shots=r.镜头.map(s=>'<section><b>'+E(s.编号)+' · '+s.起点+'–'+s.终点+' 秒</b>'+Object.entries(s).filter(([k])=>!['起点','终点','编号'].includes(k)).map(([k,v])=>p(k+'　'+v)).join('')+'</section>').join('')
 const issues=(r.待确认||[]).map(x=>'待确认 · '+x)
 const meta=r.元数据||{}
 const views=[p([meta.width+'×'+meta.height,meta.ratio,(meta.fps||'未知')+' fps'].join(' · '))+p(r.时长+' 秒 · '+r.镜头.length+(r.来源==='技术检测'?' 个候选区间':' 个镜头'))+p(r.结构)+p('自动候选切点（秒）　'+(r.切点.join(' / ')||'未检出'))+shots,p(r.外观)+p(r.商品)+issues.map(p).join(''),p(r.人物环境),voiceEvidence(r),'',p(r.一致?'打开版本时已核对文件与商品资料':'素材或商品信息已变化，请重新生成')+r.素材.map(p).join(''),p(r.评分?.[r.模式]?.说明||'未评分')+p(draftDirty?'审核针对已保存版本，当前编辑尚未审核。':'已保存版本的审核结果')+[...r.审核[r.模式],...issues,...r.修改记录.map(x=>'调整 · '+x)].map(p).join('')]
 if(r.导演){
  const d=r.导演
  views[0]='<section><b>导演构想 · '+E(d.版本)+'</b>'+p(d.构想)+(d.重拍||[]).map((x,n)=>p(String.fromCharCode(65+n)+' 段 · '+x)).join('')+p(d.角色)+p(sourceVoice(r)+' · '+(r.语音识别?.说明||d.依据))+p('分析来源 · '+r.来源+(r.来源==='技术检测'?'，动作语义未核实':''))+'</section>'+views[0]
  views[3]+='<section><b>已保存的声音设计</b>'+p(r.声音设计||d.依据)+r.镜头.filter(s=>s.声音||s.日语).map(s=>p(s.起点+'–'+s.终点+' 秒　'+(s.声音||'')+' · '+(s.日语||'待确认'))).join('')+'</section>'
 }
 $('.auditView').innerHTML=views[i];$('.auditView').scrollTop=0
}



let jmMode='',jmBusy=false,jmModels=[],jmInfo='',jmSeq=0,jmLoading=false
const jmPrefs={web:{model:'seedance_2.0_mini',ratio:'9:16',resolution:'720p',seconds:15,free:true},jm:{model:'seedance_2.0_fast_vip',ratio:'9:16',resolution:'720p',seconds:15,free:false}}
try{for(const k of ['web','jm']){
 const saved=JSON.parse(localStorage.getItem('jm.settings.'+k)||'{}')
 for(const name of Object.keys(jmPrefs[k]))if(typeof saved[name]===typeof jmPrefs[k][name])jmPrefs[k][name]=saved[name]
}jmPrefs.jm.free=false}catch{}
function jmRemember(){localStorage.setItem('jm.settings.'+jmMode,JSON.stringify(jmPrefs[jmMode]))}
function jmCurrent(){return jmModels.find(x=>x.id===jmPrefs[jmMode]?.model)}
function jmFit(){
 const x=jmPrefs[jmMode],m=jmCurrent()||jmModels[0]
 if(!x||!m)return
 x.model=m.id
 if(!m.ratios.includes(x.ratio))x.ratio=m.ratios.includes('9:16')?'9:16':m.ratios[0]
 if(!m.sizes.includes(x.resolution))x.resolution=m.res
 if(!m.seconds.includes(x.seconds))x.seconds=m.seconds.reduce((a,b)=>Math.abs(x.seconds-b)<Math.abs(x.seconds-a)?b:a)
 jmRemember()
}
async function jmSelect(mode,refresh=false){
 if(jmBusy)return msg('等待即梦操作结束')
 jmMode=mode==='sym'?'':mode
 const seq=++jmSeq
 jmInfo='';jmModels=[];jmLoading=false
 if(!jmMode){paintOutput();if(!studioPrefs.values&&!syncing)fetchPrefs();return}
 jmLoading=true;paintOutput()
 try{
  const list=await req('jimengModels',{web:mode==='web',refresh})
  if(seq!==jmSeq)return
  jmModels=list;jmFit()
 }catch(e){if(seq===jmSeq)jmInfo=e.message}
 finally{if(seq===jmSeq){jmLoading=false;if(scope())paintOutput()}}
}
function jmChange(key,value){
 const x=jmPrefs[jmMode]
 x[key]=value;jmInfo=''
 jmFit();paintOutput()
}
function jmPanel(s){
 const web=jmMode==='web',v=jmPrefs[jmMode],m=jmCurrent(),title=String.fromCharCode(65+segment)
 const refresh='<button class="jmRefresh" onclick="jmSelect(jmMode,true)" '+(jmLoading||jmBusy?'disabled':'')+'>刷新模型</button>'
 if(!m)return '<div class=quote>'+E(jmLoading?'正在读取即梦模型…':jmInfo||'暂无可用模型')+'</div>'+refresh
 const option=(value,label,key)=>'<option value="'+E(value)+'" '+(v[key]===value?'selected':'')+'>'+E(label)+'</option>'
 const select=(key,txt,opts)=>'<label>'+txt+'<select aria-label="'+txt+'" onchange="jmChange(\''+key+'\',this.value)">'+opts+'</select></label>'
 const min=m.seconds[0],max=m.seconds.at(-1)
 return `<fieldset class="jmControls" ${jmBusy?'disabled':''}>
 ${select('model','生成模型',jmModels.map(o=>option(o.id,o.name,'model')).join(''))}
 <div class="jmPair">${select('ratio','画面比例',m.ratios.map(t=>option(t,t,'ratio')).join(''))}
 ${select('resolution','清晰度',m.sizes.map(t=>option(t,t.toUpperCase(),'resolution')).join(''))}</div>
 <label><span class="jmLine">目标时长 · ${min}–${max} 秒 <b id="jmTime">${v.seconds} 秒</b></span>
 <input type="range" aria-label="即梦时长" min="${min}" max="${max}" step="1" value="${v.seconds}" oninput="jmPrefs[jmMode].seconds=+this.value;document.getElementById('jmTime').textContent=this.value+' 秒';jmRemember();jmInfo='';document.getElementById('jmNotice').textContent=''" onchange="jmFit();paintOutput()"></label>
 ${web?`<label class="jmSwitch"><span><b>只允许 0 积分</b><small>${v.free?'传入前核验官网开关和报价':'不要求畅用，网页可能扣分'}</small></span><input role="switch" aria-label="只允许 0 积分" type="checkbox" ${v.free?'checked':''} onchange="jmChange('free',this.checked)"></label>`:'<small>如需 0 积分畅用，请切换到即梦网页版。</small>'}
 <div class="jmLine"><small>全能参考 · 1 条</small>${refresh}</div>
 </fieldset>
 <small>${web?'每次打开独立页面。核验不上传，生成前请复核积分。':'保存为画布草稿，积分及生成在即梦确认。'}</small>
 <div id="jmNotice" role="status">${E(jmInfo)}</div>
 <div class="jmBottom">${web?'<button onclick="jmSend(true)" '+(jmBusy?'disabled':'')+'>新建对话 · 核验当前设置</button><button onclick="jmMini()" '+(jmBusy?'disabled':'')+'>切换 Mini · 9:16 · 720P · 11 秒并核验</button>':''}
 <button class="goVideo" ${!s.doc||jmBusy?'disabled':''} onclick="jmSend(false)">${jmBusy?'正在处理…':web?'带 '+title+' 段素材去即梦 ↗':'准备 '+title+' 段画布草稿 ↗'}</button></div>`
}
function jmMini(){
 if(jmBusy||jmMode!=='web')return
 const m=jmModels.find(x=>x.id==='seedance_2.0_mini')
 if(!m?.seconds.includes(11)||!m.sizes.includes('720p')||!m.ratios.includes('9:16'))return msg('当前模型列表不支持此组合，请刷新模型')
 Object.assign(jmPrefs.web,{model:m.id,ratio:'9:16',resolution:'720p',seconds:11,free:true})
 jmRemember()
 return jmSend(true)
}
async function jmSend(setup){
 if(jmBusy||!jmCurrent()||(!setup&&draftDirty))return msg('请先保存指令并核对设置')
 const doc=scope().doc,i=segment,web=jmMode==='web',v={...jmPrefs[jmMode]}
 if(!setup&&!confirm('将版本 #'+doc+' 的 '+String.fromCharCode(65+i)+' 段指令和参考素材上传到即梦'+(web?'网页':'画布')+'？\n'+jmCurrent().name+' · '+v.ratio+' · '+v.resolution+' · '+v.seconds+' 秒\n'+(v.free?'须先核对网页畅用开关。':'')+'不会自动点击生成。'))return
 jmBusy=true;jmInfo=web?'正在打开即梦网页并核对参数…':'正在准备画布…';paintOutput()
 try{
  const r=await req(web?'jimengWeb':'jimeng',{doc,i,...v,linked:withTail(doc,i),setup,allowUpload:!setup})
  if(scope()?.doc!==doc||segment!==i)return msg('请在原任务核对即梦结果')
  jmInfo=r.message||'已打开 #'+doc+' '+String.fromCharCode(65+i)+' 段画布，待你确认生成'
 }catch(e){jmInfo=e.message}
 finally{jmBusy=false;if(scope())paintOutput();msg(jmInfo)}
}

let jsonMode=false,symSeq=0
function symView(){
 jsonMode=!jsonMode
 syncJSON()
}
async function syncJSON(){
 const s=scope(),root=$('#creation'),src=root?.querySelectorAll('.part')[segment]
 if(!s?.doc||!src)return
 const toggle=root.querySelector('#symView'),copyButton=root.querySelector('#symCopy')
 if(!toggle)return
 const pane=src.parentNode,preview=pane.querySelector('.symPreview')
 const show=!jmMode&&jsonMode
 toggle.hidden=!!jmMode
 toggle.textContent=show?'返回分镜':'提交预览'
 copyButton.textContent=show?'复制 JSON':'复制分镜'
 src.hidden=show
 src.nextElementSibling.hidden=show
 preview.hidden=!show
 preview.nextElementSibling.hidden=!show
 const id=++symSeq
 if(jmMode)return
 const payload={doc:s.doc,i:segment,linked:withTail(s.doc,segment),text:src.value,values:studioPrefs.values}
 const key=JSON.stringify(payload)
 if(preview.key===key&&preview.json)return
 preview.json=null
 if(!show)return
 preview.value='正在整理 Symphony JSON…'
 preview.nextElementSibling.textContent='Symphony · JSON'
 try{
  const {prompt}=await req('symphonyJSON',payload)
  if(symSeq!==id||!preview.isConnected)return
  const submitted=JSON.parse(prompt)
  const count=submitted.分镜.filter(shot=>shot.口播&&shot.口播!=='无').length
  const voice=submitted.参数.音频===false?'已关闭音频':count?'日语口播 '+count+' 镜':'本段未编写台词'
  preview.value=JSON.stringify(submitted,null,2)
  preview.key=key;preview.json=prompt
  preview.nextElementSibling.textContent='JSON · '+prompt.length+' / 3500　'+voice+' · '+(draftDirty?'原稿待保存':'提交时附加任务编号')
 }catch(e){
  if(symSeq===id){preview.value=e.message;preview.nextElementSibling.textContent='请检查原稿及模型参数'}
 }
}
async function symCopy(){
 if(jmMode||!jsonMode)return copy(parts()[segment])
 const doc=scope()?.doc,i=segment,text=parts()[i],values=studioPrefs.values
 try{
  const {prompt}=await req('symphonyJSON',{doc,i,text,values,linked:withTail(doc,i)})
  if(jmMode||scope()?.doc!==doc||segment!==i||parts()[i]!==text||values!==studioPrefs.values)return msg('参数已变化，请重新复制')
  await copy(prompt)
 }catch(e){msg(e.message)}
}

const standard20='Dreamina Seedance 2.0'
function checkStandard20(){
 return fetchPrefs({model:standard20,previous:studioPrefs.values})
}
async function copyStandard20(){
 try{
  const doc=scope()?.doc,i=segment,text=parts()[i],prefs=studioPrefs.values
  if(!doc||!text)throw Error('请先选择已保存的指令')
  const seconds=Number(prefs?.seconds??15)
  if(!Number.isInteger(seconds)||seconds<4||seconds>15)throw Error('标准版需要 4–15 秒，请先调整时长')
  const values={model:standard20,seconds,ratio:'9:16',resolution:'720p',audio:true}
  const {prompt}=await req('symphonyJSON',{doc,i,text,values,linked:withTail(doc,i)})
  if(jmMode||scope()?.doc!==doc||segment!==i||parts()[i]!==text||prefs!==studioPrefs.values)throw Error('参数已变化，请重新复制')
  const obj=JSON.parse(prompt)
  if(obj.参数.模型!==standard20||obj.参数.时长秒!==seconds||obj.分镜.at(-1).结束秒>seconds)throw Error('请核对标准版参数和分镜时长')
  const content=[{type:'TEXT',text:prompt}]
  for(const [index,label] of Object.values(obj.素材).entries()){
   const kind=label.startsWith('@video ')?'video':'image',type=kind.toUpperCase()
   content.push({type,[kind]:{url:'{{REF_'+(index+1)+'_'+type+'_URL}}'},role:'REFERENCE_'+type})
  }
  const body={tto_id:'{{tto_id}}',payment_method:'BONUS_CREDITS',model:'SEEDANCE_2_0',duration:seconds,content}
  await copy(JSON.stringify(body,null,2))
  msg('已复制标准版 API 模板，需授权、账号 ID 和素材链接。未提交，网页模型未切换。')
 }catch(e){msg(e.message)}
}
