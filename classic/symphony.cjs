const {chromium}=require('playwright-core'),path=require('path'),fs=require('fs'),readline=require('readline')
const input=readline.createInterface({input:process.stdin})[Symbol.asyncIterator]()
const send=(state,extra={})=>console.log(JSON.stringify({state,...extra}))
function taskDebug(e){if(process.env.JP_DIAG)console.error(step,e.name)}
function safeMessage(e){
 const first=String(e.message).split('\n')[0]
 if(/https?:|[?#]|authorization|bearer |cookie|password|token[=:]/i.test(first))return '操作未完成，已省略可能含凭据的网页信息。'
 return first.slice(0,125)
}
let step="启动浏览器"
let ctx
;(async()=>{
const task=JSON.parse((await input.next()).value)
ctx=await chromium.launchPersistentContext(path.resolve('SymphonyChrome'),{channel:'chrome',chromiumSandbox:true,headless:false,args:task.login?[]:['--start-minimized'],acceptDownloads:true,timeout:25000})
const page=ctx.pages().find(x=>x.url()==='about:blank')||await ctx.newPage()
if(!task.login){
 const session=await ctx.newCDPSession(page)
 try{
  const {windowId}=await session.send('Browser.getWindowForTarget')
  await session.send('Browser.setWindowBounds',{windowId,bounds:{windowState:'minimized'}})
  if(process.env.JP_DIAG)console.error((await session.send('Browser.getWindowBounds',{windowId})).bounds.windowState)
 }catch(e){taskDebug(e)}finally{await session.detach()}
}
const {navigate,pageAccess}=require('./sym_access.cjs')
step='打开 Symphony'
await navigate(page,state=>{if(!task.login&&!task.options&&!task.recover)send(state)},task.recover)
page.setDefaultTimeout(10000)
const box=page.locator('[data-chatbox-part=container]:visible')
const editor=box.locator('[contenteditable=true]:visible')
const verify=async()=>{
 const error=await pageAccess(page)
 if(error)throw error
}
await page.waitForTimeout(3500)
const initial=await pageAccess(page,true)
const manual=task.login===true&&['AUTH','CHALLENGE','LANDING'].includes(initial?.code)
if(initial&&!manual)throw initial
const start=page.getByRole('button',{name:'Get started',exact:true})
if(!initial&&!await box.count()&&await start.count()===1&&await start.isVisible()){
 await verify()
 await start.click()
 await page.waitForTimeout(3000)
}
if(task.inspect){send('页面检查',{fields:await page.locator('input[type=file]').count(),buttons:await page.locator('button:visible').count()});return}
if(task.login===true){
 const error=initial||await pageAccess(page,true)
 if(!error)await box.waitFor({timeout:15000})
 send('手动窗口',{message:error?'请完成'+(error.code==='CHALLENGE'?'平台验证':'账号登录')+'，关闭专用窗口后刷新模型。':'已打开创作页。关闭专用窗口后刷新模型。'})
 await ctx.waitForEvent('close',{timeout:900000});return
}
const results=require('./results.cjs')
if(task.recover){await verify();await page.waitForTimeout(3000);await results(page,task,send,task.eta,0);return}
await verify()
try{await box.waitFor({timeout:25000})}
catch(e){await verify();throw Error('[SYM_EDITOR] 未找到创作编辑器，请检查页面是否加载完整。')}
await verify()
const head=box.locator('[data-chatbox-part=header]'),foot=box.locator('[data-chatbox-part=footer]').last(),right=foot.locator(':scope > div').last()
if(await editor.count()!==1||await editor.evaluate(e=>!!e.querySelector('.node-mention')||[...e.childNodes].some(p=>p.innerText?.trim()&&!p.querySelector?.('[data-react-placeholder]')))||await head.locator('img:visible,video:visible').count())throw Error('检测到已有草稿或编辑器不唯一，未覆盖')
step='同步 Symphony 模型与参数'
const {info,verifySettings,verifyModel}=await require('./parameters.cjs')({box,foot,right,editor,page},task.values,!task.options)
if(task.options){send('参数',{info});return}
const {model,seconds}=info.values
const jsonInput=require('./sym_input.cjs')
const pieces=jsonInput.split(task.prompt,task.media,info.values)
send('上传参考素材')
step='展开上传菜单'
await head.locator('button').first().click()
step='选择上传媒体'
const [fc]=await Promise.all([page.waitForEvent('filechooser'),page.getByText(/^(Upload media|上传媒体|メディアをアップロード)$/).filter({visible:true}).click()])
const inputs=task.media
if(inputs?.[0]?.kind!=='image'||inputs?.[1]?.kind!=='video')throw Error('主图与原片类型不匹配')
const accept=(await fc.element().getAttribute('accept')||'').toLowerCase()
if(!fc.isMultiple()||!(/video\/(mp4|\*)|\.mp4/.test(accept)&&/image\/|\.png/.test(accept)))throw Error('当前上传区不接受混合视频及图片，已停止')
const indexes={image:0,video:0}
const labels=[]
for(const x of inputs){
 const hash=require('crypto').createHash('sha256')
 for await(const chunk of fs.createReadStream(x.path))hash.update(chunk)
 if(hash.digest('hex')!==x.hash)throw Error('素材校验后发生变化')
 if(x.kind==='video'&&(!x.seconds||x.seconds>15))throw Error('视频时长校验失败')
 labels.push(x.kind+' '+(++indexes[x.kind]))
}
step='等待网页接收素材'
await fc.setFiles(inputs.map(x=>x.path))
const attachments=head.locator('img:visible')
const normalized=s=>s.replace(/图片|画像/g,'image').replace(/视频|動画/g,'video').toLowerCase().replace(/\s+/g,'')
const imagesReady=async()=>{
 const found=(await head.innerText()).split('\n').map(normalized).filter(s=>/^(image|video)\d+$/.test(s))
 return labels.length===found.length&&labels.every((x,i)=>found[i]===normalized(x))&&await attachments.evaluateAll((els,n)=>els.length===n&&els.every(x=>x.complete&&x.naturalWidth>0),inputs.length)
}
for(let i=0;i<65&&!await imagesReady();i++)await page.waitForTimeout(1000)
if(!await imagesReady())throw Error('网页未完整显示图片和视频分类，请检查素材限制后重试')
const initialImages=await attachments.evaluateAll(xs=>xs.map(x=>x.currentSrc))
for(const [i,x] of inputs.entries()){
 if(x.kind!=='video')continue
 await editor.hover()
 await page.waitForTimeout(450)
 const before=await page.locator('video:visible').evaluateAll(xs=>xs.map(x=>x.currentSrc).filter(Boolean))
 const label=labels[i]
 const thumb=await attachments.evaluateAll((els,label)=>els.findIndex(e=>{
  let el=e.parentElement
  while(el&&el.querySelectorAll('img').length===1){
   if(el.innerText?.toLowerCase().replace(/视频|動画/g,'video').replace(/\s/g,'')===label)return true
   el=el.parentElement
  }
  return false
 }),normalized(label))
 if(thumb<0)throw Error('无法核实视频预览标签 '+label)
 await attachments.nth(thumb).hover()
 let preview
 for(let n=0;n<75&&!preview;n++){
  if(n&&n%20===0){await editor.hover();await page.waitForTimeout(650);await attachments.nth(thumb).hover()}
  await page.waitForTimeout(400)
  preview=await page.locator('video:visible').evaluateAll((els,b)=>els.filter(v=>!b.includes(v.currentSrc)&&v.readyState>=2&&v.videoWidth>0&&v.currentTime>0&&!v.paused).map(v=>v.duration)[0],before)
 }
 if(!preview||preview>15||Math.abs(preview-x.seconds)>.15)throw Error(label+' 网页预览未播放或时长不符，请重试')
}
step='定位指令框'
await editor.hover()
await page.waitForTimeout(500)
await editor.click()
for(let i=0;i<labels.length;i++){
 step='绑定参考'+(i+1)
 await page.keyboard.insertText(pieces[i]+' ')
 await page.keyboard.insertText('@')
 const label=labels[i],num=label.split(' ')[1],type=inputs[i].kind==='video'?'Video|视频|動画':'Image|图片|画像'
 // Match only the picker, never a label in the uploaded thumbnails.
 await page.waitForTimeout(350)
 const outside=page.getByText(new RegExp('^('+type+')\\s*'+num+'$','i')).filter({visible:true}).filter({hasNot:page.locator('img')})
 const handle=await head.elementHandle()
 const pick=async()=>{
  for(const el of (await outside.all()).reverse()){
   if(await el.evaluate((e,h)=>!h.contains(e),handle))return el
  }
 }
 let option
 for(let j=0;j<25&&!option;j++){option=await pick();if(!option)await page.waitForTimeout(120)}
 if(!option)throw Error('未找到素材选项 '+label)
 await option.click()
 await editor.locator('.node-mention').nth(i).waitFor()

}

step='核对指令和报价'
await page.keyboard.insertText(pieces.at(-1))
await page.waitForTimeout(2000)
const button=right.locator('.KsIconButton:visible').filter({has:page.locator('[name=arrow-up-small]')})
const norm=x=>x.replace(/\s/g,'')
async function check(){
 await verify()
 await verifySettings()
 const refs=await editor.locator('.node-mention').allInnerTexts()
 if(refs.length!==labels.length||refs.some((x,i)=>normalized(x).replace('@','')!==normalized(labels[i])))throw Error('素材编号或指令未完整填入')
 await jsonInput.verifyEditor(editor,task.prompt)
 if(!await imagesReady()||JSON.stringify(initialImages)!==JSON.stringify(await attachments.evaluateAll(xs=>xs.map(x=>x.currentSrc))))throw Error('参考素材已变化，请重新核验')
 if(await button.count()!==1||await button.evaluate(x=>x.disabled||x.getAttribute('aria-disabled')==='true'))throw Error('生成按钮未就绪')
 const price=right.locator('.KsButton:visible').filter({has:page.locator('.KsIconCoin')})
 if(await price.count()!==1)throw Error('无法核验积分单位，未提交')
 const amount=(await price.innerText()).trim()
 if(!/^\d+$/.test(amount)||!new RegExp('Credits\\s*'+amount+'\\s*credits?|'+amount+'\\s*积分','i').test(await right.textContent()))throw Error('网页没有明确显示本次积分')
 return amount+' 积分'
}
const cost=await check()
send('已验证上传',{labels})
send('待确认',{cost,model,values:info.values,eta:info.eta})
if((await input.next()).value!=='confirm')return
if(await check()!==cost)throw Error('本次积分变化，请重新确认')
const baseline=await results(page,task,send,null,true)
if(task.attempt&&baseline>0)throw Error('该编号已在历史记录出现，停止重复提交')
await verifyModel()
step='提交生成'
send('提交中')
await button.click({timeout:6000})
send('已提交 · 等待平台成片')
step='等待平台回传'
await results(page,task,send,info.eta,baseline)
})().catch(e=>send('暂停',{reason:taskDebug(e) || step+' · '+safeMessage(e)})).finally(async()=>{if(ctx)await ctx.close();process.exit()})

