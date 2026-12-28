// Read-only result tracking. No generation or submission controls here.
module.exports=async function(page,task,send,eta,baseline){
 const {model,seconds}=task.values
 const cards=page.locator('.gen-item-enter-done')
 const structured=task.prompt.startsWith('{"素材":')
 // Rich mentions in history may be localized or rendered as thumbnail chips.
 const full=(structured?task.prompt.slice(task.prompt.indexOf(',"参数":')):task.prompt).replace(/\s/g,'')
 const unique=Boolean(structured&&task.attempt&&JSON.parse(task.prompt).任务编号===task.attempt)
 const match=()=>cards.evaluateAll((xs,[full,model])=>xs.flatMap((x,i)=>{
  const text=x.innerText.replace(/\s/g,'')
  return text.includes(full)&&text.includes(model.replace(/\s/g,''))?[i]:[]
 }),[full,model])
 if(baseline===true)return (await match()).length
 const m=eta?.match(/^(\d+(?:\.\d+)?)\s*(h|m|s|小时|分钟|秒)$/i)
 const estimate=m?Number(m[1])*({h:3600,m:60,s:1,'小时':3600,'分钟':60,'秒':1}[m[2]]):0
 const deadline=Date.now()+1000*Math.max(1800,estimate*1.5+600)
 const later=()=>send('稍后核对',{eta,seconds:Math.ceil(Math.max(1800,estimate*1.5+600))})
 let last='',missing=0
 while(Date.now()<deadline){
  await page.waitForTimeout(3500)
  if(!page.url().startsWith('https://ads.tiktok.com/creative/creativestudio/image-to-video')){
   if(new URL(page.url()).origin!=='https://ads.tiktok.com')throw Error('网页已离开创作中心，请核对登录状态')
   await page.goto('https://ads.tiktok.com/creative/creativestudio/image-to-video',{waitUntil:'domcontentloaded'})
   await page.waitForTimeout(6000)
  }
  const ids=await match()
  if(!ids.length||ids.length<=baseline){
   if(task.observe&&missing>=2)return later()
   if(++missing>5)throw Error('尚未找到与完整指令和模型匹配的任务，请稍后重新检查')
   continue
  }
  missing=0
  // Keep the actual DOM nodes, not a positional locator that follows list reordering.
  const handles=await cards.elementHandles()
  const matched=ids.map(i=>handles[i])
  const belongs=async card=>{
   const t=(await card.innerText()).replace(/\s/g,'')
   if(!t.includes(full)||!t.includes(model.replace(/\s/g,'')))throw Error('结果列表变化，请重新核对')
  }
  for(const card of matched)await belongs(card)
  const progress=await Promise.all(matched.map(async c=>{
   const t=(await c.innerText()).split(model).pop()
   if((await c.$$('video')).length===1)return '已出片'
   if(/failed|失败|rejected/i.test(t))return '失败'
   return t.match(/\d+\s*%/)?.[0]||'处理中'
  }))
  const note='平台任务 · '+progress.join(' / ')
  if(note!==last){send(note);last=note}
  if(progress.every(p=>p==='失败'))throw Error('网页显示生成失败，请核对平台记录')
  if(progress.some(p=>!['已出片','失败'].includes(p)))return later()
  const ready=matched.filter((_,i)=>progress[i]==='已出片')
  if(!ready.length||ready.length>6)throw Error('无法安全匹配结果')
  for(const [i,card] of ready.entries()){
   const video=await card.$('video')
   await video.scrollIntoViewIfNeeded()
   await video.hover()
   await page.waitForTimeout(1200)
   const actual=await video.evaluate(v=>v.duration)
   if(actual&&Math.abs(actual-seconds)>.2)throw Error('网页成片时长不符')
   await belongs(card)
   const buttons=await card.$$('button:visible:has([name*=download])')
   if(buttons.length!==1)throw Error('未找到唯一的下载按钮')
   const download=buttons[0]
   const [dl]=await Promise.all([page.waitForEvent('download',{timeout:45000}),download.click()])
   await belongs(card)
   await dl.saveAs(unique&&ids.length===1?task.file:task.file+'.'+i+'.mp4')
  }
  send(unique&&ids.length===1?'下载完成':'候选成片',{count:ready.length})
  return
 }
 throw Error('平台尚未完成，可稍后继续检查，无需重新生成')
}

