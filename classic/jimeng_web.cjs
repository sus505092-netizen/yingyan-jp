/* Only prepare the visible Jimeng video editor. No generation, payment or login clicks. */
const path=require('path'), readline=require('readline')
const HOME='https://jimeng.jianying.com/ai-tool/home?type=video'
const check=(ok,reason)=>{if(!ok){const e=new Error(reason);e.public=true;throw e}}
const norm=s=>s.replace(/[()（）\s]/g,'').toLowerCase()
const pause=p=>p.waitForTimeout(400)
const address=p=>{const u=new URL(p.url());return u.origin==='https://jimeng.jianying.com'&&u.pathname.startsWith('/ai-tool/')}
async function editor(p){
 check(address(p),'请在即梦官方创作页继续')
 const bar=p.locator('[class*="toolbar-settings-content"]:visible').filter({hasText:'视频生成'})
 await p.waitForFunction(()=>{
  const bars=[...document.querySelectorAll('[class*="toolbar-settings-content"]')].filter(x=>x.offsetWidth&&x.offsetHeight&&x.innerText.includes('视频生成'))
  return bars.length===1&&bars[0].querySelector('[class^=model-label-]')&&!bars[0].innerText.includes('加载中')
 },null,{timeout:18000})
 check(await bar.count()===1,'请在即梦切换到「视频生成」，再同步设置')
 await bar.locator('[class^=model-label-]').first().waitFor({timeout:12000})
 const box=p.locator('[class^="layout-"]:visible').filter({has:bar}).last()
 const input=box.locator('[contenteditable=true]:visible')
 await input.first().waitFor({timeout:7000})
 check(await input.count()===1,'未识别视频输入区，请在官网核对')
 return {bar,box,input}
}
async function blank({box,input}){
 const empty=await input.evaluate(el=>{el=el.cloneNode(true);el.querySelectorAll('.document-placeholder-widget,.ProseMirror-separator').forEach(e=>e.remove());return !(el.textContent||'').replace(/[\s\u200B]/g,'')&&!el.querySelector('img,video,[data-mention]')})
 check(empty&&!await box.locator('[class*="reference-"] img:visible,[class*="reference-"] video:visible').count(),'即梦已有内容，请先在网页处理，未覆盖')
}
async function choose(p,{bar},v,verifyOnly=false){
 if(verifyOnly){
  const barText=await bar.innerText()
  const lines=barText.split(/\n/).map(norm)
  const frame=bar.locator('button:visible').filter({hasText:/\d+:\d+/})
  check(await frame.count()===1,'请核对网页比例与清晰度')
  const params=(await frame.innerText()).split(/\s+/).map(norm)
  const label=bar.locator('[class^="model-label-"]:visible')
  check(await label.count()===1&&norm(await label.innerText())===norm(v.name)&&barText.includes('全能参考')&&[v.ratio,v.resolution].every(x=>params.includes(norm(x)))&&[v.seconds+'s','1个'].every(x=>lines.includes(norm(x))),'网页参数变化，请在官网核对，未提交')
  return
 }
 const label=bar.locator('[class^="model-label-"]:visible')
 check(await label.count()===1,'请手动选择即梦模型')
 if(norm(await label.innerText())!==norm(v.name)){
  await label.hover()
  await pause(p)
  if(!await p.locator('[class*="model-row-"]:visible').count())await label.click()
  await pause(p)
  const wanted=p.getByText(new RegExp('^'+v.name.split(/[()（）\s]+/).filter(Boolean).map(w=>w.replaceAll('.','\\.')).join('[()（）\\s]*')+'[）)]?$','i')).filter({visible:true})
  await wanted.first().waitFor({timeout:3000}).catch(()=>{})
  const rows=wanted.and(p.locator('[class*="model-row-"] [class^="name-"]:visible'))
  const opts=await rows.count()?rows:wanted
  const found=await opts.evaluateAll(es=>es.map(e=>{
   const row=e.closest('[class*="model-row-"]')||e
   return {name:e.innerText,disabled:!!e.closest('[aria-disabled=true],[disabled]')||/disabled/i.test(row.className),text:row.innerText}
  }))
  const available=found.map((x,i)=>({...x,i})).filter(x=>!x.disabled&&norm(x.name)===norm(v.name))
  if(!available.length||new Set(available.map(x=>norm(x.text))).size!==1){
   await p.keyboard.press('Escape')
   check(false,'[JM-02] 网页菜单缺少或无法唯一确认该模型，请核对 '+v.name+' 后重新核验')
  }
  await opts.nth(available[0].i).click()
  for(let n=0;n<10&&norm(await label.innerText())!==norm(v.name);n++)await pause(p)
 }
 check(norm(await label.innerText())===norm(v.name),'模型切换未生效，请在网页核对')
 check((await bar.innerText()).includes('全能参考'),'请先在官网切换到「全能参考」')
 const frame=bar.locator('button:visible').filter({hasText:/\d+:\d+/})
 const matches=async t=>(await frame.innerText()).split(/\s+/).map(norm).includes(norm(t))
 for(const val of [v.ratio,v.resolution.toUpperCase()]){
  if(await matches(val))continue
  await frame.click()
  const opt=p.getByText(val,{exact:true}).filter({visible:true})
  await opt.first().waitFor({timeout:2500}).catch(()=>{})
  check(await opt.count()===1,'当前网页不支持或无法定位 '+val+'，请核对网页参数')
  await opt.click();await pause(p)
  await p.keyboard.press('Escape')
  if(await p.getByText('画面比例',{exact:true}).isVisible())await frame.click()
  await pause(p)
 }
 const duration=bar.locator('button').filter({hasText:/^\s*\d+\s*s\s*$/i})
 if(await duration.count()===1&&norm(await duration.innerText())!==v.seconds+'s'){
  await duration.click()
  const spin=p.locator('input[role=spinbutton]:visible')
  await spin.waitFor({timeout:3000})
  const min=Number(await spin.getAttribute('aria-valuemin')),max=Number(await spin.getAttribute('aria-valuemax'))
  check(v.seconds>=min&&v.seconds<=max,'网页时长范围为 '+min+'–'+max+' 秒')
  await spin.fill(String(v.seconds));await spin.press('Tab');await pause(p)
  if(await spin.isVisible())await duration.click()
 }
 const lines=(await bar.innerText()).split(/\n/).map(norm)
 check(await matches(v.ratio)&&await matches(v.resolution)&&lines.includes(v.seconds+'s')&&lines.includes('1个')&&norm(await label.innerText())===norm(v.name),'网页参数与所选模型、比例、清晰度、时长或数量不一致，请手动核对')
}
async function freeMode(box,enable){
 const tag=box.getByText(/^0\s*积分畅用$/).filter({visible:true})
 await tag.first().waitFor({timeout:16000}).catch(()=>{})
 check(await tag.count()===1,'[JM-01] 当前组合未见畅用开关。可试 Mini 11 秒或核对权益，已停止，未提交生成')
 const wrap=tag.locator('xpath=ancestor-or-self::*[descendant-or-self::*[@role="switch" or @type="checkbox" or contains(concat(" ",normalize-space(@class)," ")," lv-switch ")]][1]')
 const sw=wrap.locator('xpath=descendant-or-self::*[@role="switch" or @type="checkbox" or contains(concat(" ",normalize-space(@class)," ")," lv-switch ")]').filter({visible:true})
 check(await sw.count()===1&&await sw.evaluate(el=>el.closest('[class^="layout-"]')!=null),'无法确认畅用开关，请在即梦网页手动核对')
 const on=()=>sw.evaluate(el=>el.matches(':checked,[aria-checked=true],.lv-switch-checked')||!!el.querySelector('input:checked'))
 if(!await on()&&enable){
  check(await sw.isEnabled()&&!await sw.evaluate(e=>e.matches('.lv-switch-disabled,[aria-disabled=true]')),'该组合的畅用开关不可用')
  await sw.click();await pause(box.page())
 }
 const actions=box.locator('[class*="toolbar-actions-"]:visible').filter({has:box.page().getByText(/^0\s*积分畅用$/)})
 let stable=0
 for(let i=0;i<12;i++){
  await pause(box.page())
  const lines=await actions.count()===1?(await actions.innerText()).split(/\n/).map(norm).filter(Boolean):[]
  const index=lines.indexOf('0积分畅用')
  stable=index>=0&&lines[index+1]==='0'&&await on()?stable+1:0
  if(stable>=3)return
 }
 check(false,'[JM-04] 未确认畅用开启且当前报价为 0，已停止，请在官网核对。未点击生成')
}
async function fresh(p){
 await p.goto(HOME,{waitUntil:'commit',timeout:45000})
 const side=p.getByText('对话',{exact:true}).filter({visible:true})
 await side.first().waitFor({timeout:18000}).catch(()=>{})
 if(await p.getByText('登录',{exact:true}).filter({visible:true}).count())check(false,'请在专用 Chrome 登录后重新核验')
 check(await side.count()===1,'[JM-03] 未找到对话栏，请展开侧栏并检查登录')
 await blank(await editor(p))
 await p.waitForTimeout(1600)
 await side.hover({timeout:4000})
 const pen=p.locator('button[aria-label="新建对话"][aria-hidden=false]:visible')
 await pen.first().waitFor({timeout:4000})
 check(await pen.count()===1,'[JM-03] 未能定位新建对话，未操作旧稿')
 await pen.click({timeout:5000})
 await p.waitForURL(u=>u.origin===new URL(HOME).origin&&u.pathname.startsWith('/ai-tool/generate'),{waitUntil:'commit',timeout:12000})
 await p.mouse.move(2,2)
 await p.waitForTimeout(2300)
 await blank(await editor(p))
}
async function prepare(p,t){
 p.setDefaultTimeout(4500)
 await p.mouse.move(2,2)
 const ctx=await editor(p)
 await blank(ctx)
 await choose(p,ctx,t.values)
 const summary=[t.values.name,t.values.ratio,t.values.resolution.toUpperCase(),t.values.seconds+'秒'].join(' · ')
 const signedOut=await p.getByText('登录',{exact:true}).filter({visible:true}).count()>0
 if(signedOut)return {message:summary+' 已同步。请在即梦专用窗口登录，再同步核对权益。未上传或提交。',login:true}
 if(t.free)await freeMode(ctx.box,true)
 await choose(p,ctx,t.values,true)
 if(!t.media)return {message:summary+(t.free?' · 畅用已开 · 当前报价 0 积分。上传后需复核':' · 已核对网页参数')}
 await blank(ctx)
 check(address(p),'请返回官方创作页')
 check(t.media.length>0&&t.media.length<=12,'请核对参考素材数量（1–12 份）')
 check(!await p.locator('[class*="modal-panel-"]:visible').count(),'请先关闭即梦素材面板，再带入素材')
 const refs=ctx.box.locator('[class*="reference-"] img:visible,[class*="reference-"] video:visible')
 const files=t.media.map(x=>x.path)
 check(files.every(f=>typeof f==='string'&&path.isAbsolute(f)&&require('fs').statSync(f,{throwIfNoEntry:false})?.isFile()),'部分本地素材不存在，请重新检查参考素材')
 await blank(ctx)
 if(t.free)await freeMode(ctx.box,false)
 check(address(p),'请返回官方创作页')
 // The plus button opens the asset library. Its native picker emits no filechooser event.
 // Use one ordered drop only. Never retry a potentially accepted upload.
 try{
  await ctx.input.drop({files},{timeout:60000})
 }catch{
  check(false,'拖入素材未能确认，请检查即梦编辑区。若已有素材请勿重复上传，未点击生成')
 }
 check(address(p),'页面发生变化，请核对素材')
 const inspect=()=>refs.evaluateAll(els=>{
  const cards=new Set()
  for(const e of els){
   const card=e.closest('[class*="reference-item"],[class*="reference-card"],[data-resource-id]')||e.closest('picture')||e
   cards.add(card)
  }
  return [...cards].map(c=>{
   const images=c.matches('img')?[c]:[...c.querySelectorAll('img')]
   const label=[c.getAttribute('title'),c.getAttribute('aria-label'),c.textContent,...images.map(i=>i.alt)].join(' ')
   return {label,failed:/上传失败|重新上传/.test(label),pending:images.some(x=>!x.complete||!x.naturalWidth)||!!c.querySelector('[role=progressbar],[aria-busy=true]')||/上传中/.test(label)}
  })
 })
 let cards=[],stable=0,prev=''
 const deadline=Date.now()+60000
 while(Date.now()<deadline){
  check(address(p),'即梦页面已切换，请人工核对')
  cards=await inspect()
  check(!cards.some(c=>c.failed),'发现失败素材，请在即梦核对，未重传')
  const key=JSON.stringify(cards)
  stable=key===prev?stable+1:0;prev=key
  if(cards.length===files.length&&stable>=3&&!cards.some(c=>c.pending))break
  await pause(p)
 }
 check(cards.length===files.length&&stable>=3&&!cards.some(c=>c.pending),'素材预览未稳定，预期 '+files.length+' 份，显示 '+cards.length+' 份。请核对官网，勿重复上传')
 const names=files.map(f=>path.basename(f))
 const order=cards.map(c=>names.findIndex(n=>c.label.includes(n)))
 check(order.every((j,i)=>j===-1||names[i]===names[j]),'网页素材顺序变化，已停止填词，请人工核对')
 await choose(p,ctx,t.values,true)
 check(address(p),'页面发生变化，请核对素材')
 if(t.free)await freeMode(ctx.box,false)
 check(await ctx.input.evaluate(el=>{const c=el.cloneNode(true);c.querySelectorAll('.document-placeholder-widget,.ProseMirror-separator').forEach(n=>n.remove());return !c.textContent.replace(/[\s\u200B]/g,'')}),'编辑区已有文字，未覆盖。请核对素材')
 await ctx.input.click()
 await p.keyboard.insertText(t.prompt)
 await pause(p)
 if(t.free)await freeMode(ctx.box,false)
 await choose(p,ctx,t.values,true)
 const compact=t=>t.replace(/[\s\u200b\ufeff]/g,'')
 check(compact(await ctx.input.innerText())===compact(t.prompt),'网页指令回读不完整，请手动核对，未点击生成')
 return {message:(order.includes(-1)?'网页未提供完整文件名，请人工核对素材顺序。':'已核对文件名顺序。')+'已填入指令并选择 '+t.media.length+' 份素材。请在官网核对上传结果、参考顺序、参数和最终积分，未点击生成。'}
}
module.exports={prepare,HOME,freeMode,fresh}
if(require.main===module)(async()=>{
 const {chromium}=require('playwright-core')
 let browser,page
 for await(const line of readline.createInterface({input:process.stdin})){
  let result,stage="读取设置"
  try{
   const t=JSON.parse(line)
   if(!browser){
    stage="启动即梦专用 Chrome"
    browser=await chromium.launchPersistentContext(path.resolve('JimengChrome'),{channel:'chrome',headless:false,chromiumSandbox:true,locale:'zh-CN',timeout:20000})
    browser.on('close',()=>process.exit(0))
    page=browser.pages().find(x=>x.url()==='about:blank')
   }
   if(!page||page.isClosed()||page.url()!=='about:blank')page=await browser.newPage()
   stage="[JM-03] 新建即梦对话"
   await page.bringToFront()
   await fresh(page)
   stage=t.media?"核对参数及带入素材":"核对网页参数"
   result=await prepare(page,t)
  }catch(e){result={message:e.public?e.message:stage+(/Timeout/.test(e.message)?'超时':/net::/.test(e.message)?'网络连接失败':'失败')+'，请检查专用 Chrome 中的当前页面和已有素材。未点击生成。',manual:true}}
  console.log(JSON.stringify(result))
 }
 if(browser)await browser.close()
})()


