async function configure(){
 const c=await req('config')
 modal('<h2>本机连接与部署</h2><h3>达人精灵采集</h3><p>'+E(st.health)+'。请在同一 Chrome 启用达人精灵和日本商品研究桥。首次使用可在 chrome://extensions 加载已解压的研究桥目录。</p><code>'+E(st.diag.pluginDir)+'</code><p>开启达人精灵的自动保存后，程序会按视频 ID 自动接收。</p><input id=saveDir value="'+E(st.diag.folder)+'">'+btn('保存接收目录',"run('folder',{folder:document.getElementById('saveDir').value})")+'<details><summary>可选 DTK 链接解析与评论</summary><p>DTK v5.2.0 · 127.0.0.1:8000</p>'+btn('检查 Docker 与服务','probe()')+btn('部署本机 DTK',"deploy()")+' <a target=_blank href="http://127.0.0.1:8000/">打开 DTK 控制台</a><p id=check>创建个人管理员并绑定 TikTok 登录身份。业务密钥仅授予 tiktok:read 和 media:write。</p><label>DTK 密钥 '+(c.dtk?'已保存':'未配置')+'<input type=password id=dtkey autocomplete=off></label></details><h3>兼容模型服务</h3><p>启用自动识别服务后，新增商品选图时如本地图库未匹配会自动发送所选图片，可能产生服务费用。手动识别或复刻会发送所选资料、图片、视频抽帧和音频。请仅使用有权处理素材的服务。空白密钥沿用本机已保存值。</p>'+['base','vision','speech'].map((k,i)=>'<label>'+['服务根地址（含 /v1）','多模态模型','语音转写模型'][i]+'<input id='+k+' value="'+E(c[k]||'')+'"></label>').join('')+'<label><input type=checkbox id=autoProduct style="width:auto" '+(c.autoProduct?'checked':'')+'> 新增商品时允许使用此服务自动识别图片（关闭时仅在本机识别）</label><label>模型密钥 '+(c.ai?'已保存':'未配置')+'<input type=password id=aikey autocomplete=off></label>'+btn('加密保存','storeKeys()')+btn('测试模型连接',"probe('model')")+btn('备份数据库','backup()')+btn('备份数据库与媒体','backup(true)')+'<p id=backup></p>')
}
async function storeKeys(){
 const allowMedia=(!$('#vision').value&&!$('#speech').value)||confirm('确认授权此服务用于'+($('#autoProduct').checked?'新增商品时选图自动识别、':'')+'商品识别、分镜初审与复审和可选语音转写？将发送所选资料、图片、抽帧或音频。请先核对服务地址与费用。')
 if(!allowMedia)return
 await req('config',{allowMedia,autoProduct:$('#autoProduct').checked,...Object.fromEntries(['base','vision','speech','dtkey','aikey'].map(k=>[k,$('#'+k).value.trim()]))});closeD();await refresh();msg('已保存到本机用户配置')}
async function probe(mode='dtk'){let t=$('#check');t.textContent='检查中…';try{t.textContent=(await req('probe',{mode})).message} catch(e){t.textContent=e.message}}
async function deploy(){let t=$('#check');t.textContent='正在检查 Docker 并构建…';try{t.textContent=(await req('deploy')).message}catch(e){t.textContent=e.message}}
async function comments(v){let x=await req('comments',{v});modal('<h2>平台评论 · 当前页</h2>'+(x.items||[]).map(c=>'<p>'+E(c.text)+'</p>').join(''))}
async function identify(p){msg('正在分析本商品素材');let x=await req('identify',{p});await refresh();product(p);msg(x.message)}
function parseLink(){modal('<h2>解析授权 TikTok 链接</h2><select id=pid>'+opt(prods(),pid)+'</select><input id=url>'+btn('解析入库','parseNow()'))}
async function parseNow(){await req('parse',{p:+$('#pid').value,url:$('#url').value});closeD();await refresh();go(2)}
function reference(p){modal('<h2>商品参考视频 · '+E(P(p).name)+'</h2>'+file('上传真实参考视频','reference',p,'new')+(P(p).reference&&V(P(p).reference)?player(V(P(p).reference),false):''))}
async function confirmTask(doc,i,ok){await req('confirm',{doc,i,ok});await records()}
async function records(){let x=await req('records');modal('<h2>Symphony 生成记录</h2>'+btn('刷新任务','records()')+(x.length?x.map(t=>'<article><p>'+E(t.name)+' · #'+t.doc+' · '+E(t.label)+'段 · '+E(t.status)+'</p><p>'+E(describeParams(t))+'</p>'+(t.ready?btn('确认本次积分并提交','confirmTask('+t.doc+','+t.i+',true)')+btn('取消','confirmTask('+t.doc+','+t.i+',false)'):'')+(t.file?'<video controls src="/data/'+E(t.file)+'"></video>':'')+'</article>').join(''):'暂无生成记录'))}
function inlineChoice(doc,i,question,label,accept){
 const box=document.querySelector('#output .goVideo')
 if(!box||scope()?.doc!==doc||segment!==i)return
 const row=document.createElement('div')
 row.style.cssText='margin-top:auto;display:flex;gap:6px;flex-wrap:wrap;align-items:center;font-size:12px'
 const note=document.createElement('span')
 note.textContent=question
 note.style.width='100%'
 const yes=document.createElement('button'),cancel=document.createElement('button')
 yes.textContent=label
 cancel.textContent='取消'
 cancel.onclick=()=>paintOutput()
 yes.onclick=async()=>{
  if(scope()?.doc!==doc||segment!==i||draftDirty)return paintOutput()
  yes.disabled=cancel.disabled=true
  try{await accept()}catch(e){msg(e.message)}finally{if(row.isConnected)paintOutput()}
 }
 row.append(note,yes,cancel)
 box.replaceWith(row)
}
async function prepare(doc,i){if(draftDirty)return msg('请先保存编辑后的版本');const limit=creditLimit(),txt=parts()[i]
if(txt?.includes('技术草稿·待复核'))return msg('视频参考指令尚未载入，请检查素材绑定')
if(txt?.includes('【任务目标】')&&!txt.includes('【导演构想】')){
 const need=Number([...txt.matchAll(/^.+–([\d.]+)秒$/gm)].at(-1)?.[1])
 const c=studioPrefs.choices,r=c?.range,v=studioPrefs.values
 if(!need||!v)return msg('请核对分镜时长并刷新模型参数')
 if(v.seconds<need||v.seconds>15){
  const next=r?Number(r.min)+Math.ceil((need-r.min)/(+r.step||1))*(+r.step||1):Math.min(...(c.slot||[]).map(parseFloat).filter(x=>x>=need))
  if(!Number.isFinite(next)||next>Math.min(15,r?.max||15))return msg('当前模型没有合适的时长，请切换模型')
  await fetchPrefs({...v,seconds:next})
  if(syncError||studioPrefs.values.seconds!==next||doc!==scope()?.doc||segment!==i||draftDirty)return msg(syncError||'请核对当前分段和档位后重试')
 }
}
if(scope()?.doc!==doc||segment!==i||parts()[i]!==txt||draftDirty||syncing||syncError)return
if(creditLimit()!==limit)return msg('时长调整后报价变化，请按新报价点击生成')
try{await submitOnce(doc,i,studioPrefs.values,limit)}catch(e){msg(e.message)}
}
async function submitOnce(doc,i,values,maxCredits){
 const key=doc+','+i
 if(submitting.has(key)||!Number.isSafeInteger(maxCredits))return {}
 submitting.add(key)
 paintOutput()
 try{
  const args={doc,i,values,direct:true,maxCredits,linked:withTail(doc,i)}
  const {prompt}=await req('symphonyJSON',{doc,i,values,text:parts()[i],linked:args.linked})
  if(scope()?.doc!==doc||segment!==i||draftDirty||values!==studioPrefs.values||args.linked!==withTail(doc,i))throw Error('段或参数已更改，请重新核对')
  let result=await req('prepare',{...args,preview:prompt})
  if(result.repeat){
   if(!confirm('同样的正文和素材已有成片，仍要再消耗至多 '+maxCredits+' 积分重新生成？'))return {}
   result=await req('prepare',{...args,preview:prompt,repeat:result.repeat})
   if(result.repeat)throw Error('记录已变化，请重新核对')
  }
  if(scope()?.doc===doc)await syncOutput()
  return result
 }finally{
  submitting.delete(key)
  if(scope()?.doc===doc)paintOutput()
 }
}
refresh();setInterval(poll,3000);setInterval(()=>{if(page===3)syncOutput()},2500)
