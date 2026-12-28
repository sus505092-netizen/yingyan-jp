// Read and operate the visible Symphony composer only.
module.exports=async function({box,foot,right,editor,page},want={},strict=false){
 const wait=(ms=420)=>page.waitForTimeout(ms)
 const trigger=foot.getByText(/^Dreamina Seedance/i).filter({visible:true}).first()
 const title=async()=> (await trigger.innerText()).split('\n')[0].trim()
 await trigger.waitFor()
 const current=await title()
 await trigger.click()
 const rows=foot.locator('[slot^=slot-item-render]:visible')
 await rows.first().waitFor();await wait()
 const models=await rows.evaluateAll(xs=>xs.map((x,index)=>{
  const lines=x.innerText.split('\n').map(s=>s.trim()).filter(Boolean)
  const name=lines[0],rate=lines.find(s=>/credits?\/s|积分\/秒/i.test(s)),eta=lines.find(s=>/^\d+(\.\d+)?\s*(s|m|h|秒|分钟|小时)$/i.test(s))
  const disabled=x.matches('[aria-disabled=true]')||x.querySelector('[aria-disabled=true],[name=filled-lock],.cursor-not-allowed')
  return {index,name,rate,eta,reason:disabled?(lines.find(s=>/繁忙|充值|locked|busy/i.test(s))||'平台锁定'):''}
 }).filter(x=>/Seedance/i.test(x.name)))
 const target=want.model?models.find(x=>x.name===want.model):models.find(x=>x.name===current&&!x.reason)||models.find(x=>!x.reason)
 if(!target||target.reason)throw Error('模型不可用 · '+(target?.reason||'网页未列出，请刷新模型'))
 if(target.name!==current)await rows.nth(target.index).click()
 else await rows.nth(target.index).getByText(current,{exact:true}).first().click()
 await wait(800)
 const model=target.name
 if(await title()!==model)throw Error('网页模型切换未生效')
 const duration=foot.getByText(/^\d+\s*(s|秒)$/).filter({visible:true})
 const values={model},choices={}
 async function settings(apply){
  if(await title()!==model)throw Error('网页模型已变化')
  await duration.click();await wait()
  const slider=box.locator('[role=slider]:visible').first()
  const selects=box.locator('.KsSelect:visible')
  const read=async (el)=>el.locator('.value-field__texted__display:visible').innerText()
  async function pick(el,key,re,def){
   const now=await read(el)
   const locked=await el.evaluate(x=>x.disabled===true||x.matches('[aria-disabled=true]'))
   if(!apply){if(now!==values[key])throw Error('网页参数变化 '+key);return}
   let list=[now]
   if(!locked){
    await el.click();await wait()
    const options=page.getByText(re).filter({visible:true})
    const map=new Map()
    for(const x of await options.all()){
     if(await x.evaluate(t=>!t.classList.contains('value-field__texted__display')&&!t.closest('[aria-disabled=true],.cursor-not-allowed,[disabled]')))map.set((await x.innerText()).trim(),x)
    }
    list=[...new Set([now,...map.keys()])]
    const next=want[key]??(list.includes(want.previous?.[key])?want.previous[key]:list.includes(def)?def:now)
    if(next!==now&&map.has(next))await map.get(next).click()
    else await box.getByText(/^(Video preference|视频偏好设置|動画設定)$/).first().click()
    await wait()
   }
   choices[key]=list
   values[key]=await read(el)
   if(want[key]!=null&&String(want[key])!==values[key])throw Error('平台不支持或未应用 '+want[key])
  }
  const sliding=!!await slider.count()
  if(sliding){
   const limits=await slider.evaluate(x=>({min:Number(x.min),max:Number(x.max),step:Number(x.step)}))
   const {min,max,step}=limits
   const n=box.locator('input[type=text]:visible:enabled')
   if(!(min>0&&max>=min&&step>0))throw Error('时长范围无法读取')
   const valid=v=>Number.isFinite(v)&&v>=min&&v<=max&&Math.abs((v-min)/step-Math.round((v-min)/step))<1e-5
   const seconds=apply?want.seconds??(valid(want.previous?.seconds)?want.previous.seconds:valid(15)?15:Number(await n.inputValue())):values.seconds
   if(!valid(seconds))throw Error('不支持该时长，可选 '+min+'–'+max+' 秒')
   if(apply&&Number(await n.inputValue())!==seconds){await n.fill(String(seconds));await n.press('Tab');await wait(600)}
   if(Number(await n.inputValue())!==seconds)throw Error('时长设置未生效')
   choices.range=limits;values.seconds=seconds
  }else{
   await pick(selects.first(),'slot',/^\d+\s*(s|秒)$/,'15s')
   values.seconds=parseFloat(values.slot)
  }
  await pick(selects.nth(-2),'resolution',/^\d+p$/i)
  await pick(selects.last(),'ratio',/^[1-9]\d?:[1-9]\d?$/,'9:16')
  const sw=box.locator('button[role=switch]:visible')
  const audio=async()=>{const v=await sw.getAttribute('aria-checked');if(!['true','false'].includes(v))throw Error('无法核对音频状态');return v==='true'}
  const locked=await sw.isDisabled()
  const desired=apply?want.audio??(locked?await audio():want.previous?.audio??true):values.audio
  if(apply&&!locked&&await audio()!==desired){await sw.click();await wait()}
  if(await audio()!==desired)throw Error('音频开关已锁定或未生效')
  values.audio=desired;choices.audio=locked?[desired]:[true,false]
  await duration.click();await wait(650)
  if(parseFloat(await duration.innerText())!==values.seconds)throw Error('页面时长不一致')
 }
 await settings(true)
 if(strict&&Object.keys(values).some(k=>values[k]!==want[k]))throw Error('平台参数与工作台不符')
 const price=right.locator('.KsButton:visible').filter({has:page.locator('.KsIconCoin')})
 const amount=await price.count()===1?(await price.innerText()).trim():''
 return {info:{models,values,choices,cost:/^\d+$/.test(amount)?amount+' 积分':null,eta:target.eta},verifySettings:()=>settings(false)}
}
