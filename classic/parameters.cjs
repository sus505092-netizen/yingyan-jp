// Read and operate the visible Symphony composer only.
async function chooseModel(page,foot,requested){
 const trigger=foot.getByText(/^(?:Dreamina\s+)?Seedance\b/i).filter({visible:true}).first()
 const title=async()=> (await trigger.innerText()).split('\n')[0].trim()
 await trigger.waitFor().catch(()=>{throw Error('网页未显示 Seedance 模型选择器，请检查创作页和登录状态')})
 const current=await title()
 await trigger.click()
 // Some builds portal the menu outside the composer. Prefer the option
 // wrappers, never a nested badge, tooltip or disabled auxiliary button.
 const slots=page.locator('[slot^=slot-item-render]:visible').filter({hasText:/Seedance/i})
 const roles=page.locator('[role=option]:visible,[role=menuitem]:visible,[role=menuitemradio]:visible').filter({hasText:/Seedance/i})
 await slots.or(roles).first().waitFor().catch(()=>{throw Error('未读到网页模型列表，请刷新模型')})
 await page.waitForTimeout(420)
 const rows=await (await slots.count()?slots:roles).elementHandles()
 const models=(await Promise.all(rows.map((row,index)=>row.evaluate((x,index)=>{
  const lines=x.innerText.split('\n').map(s=>s.trim()).filter(Boolean)
  const name=lines.find(s=>/^(?:Dreamina\s+)?Seedance\b/i.test(s))
  const rate=lines.find(s=>/credits?\s*\/\s*s|积分\s*\/\s*秒/i.test(s))
  const eta=lines.find(s=>/^\d+(\.\d+)?\s*(s|m|h|秒|分钟|小时)$/i.test(s))
  const option='[role=option],[role=menuitem],[role=menuitemradio],[role=button],button'
  const owner=x.closest(option)||[...x.querySelectorAll(option)].find(y=>name&&y.getClientRects().length&&y.innerText.includes(name))
  const disabled=[x,owner].some(y=>y?.matches(':disabled,[disabled],[aria-disabled=true],[data-disabled=true],[data-disabled=""]'))
  const reason=lines.find(s=>/^(?:locked|temporarily unavailable|unavailable|disabled|upgrade required|已锁定|暂不可用|不可用|未开放|需升级|利用不可|ロック中)$/i.test(s))||(disabled?'网页明确禁用该模型':'')
  return {index,name,rate,eta,availability:reason?'disabled':'unverified',reason}
 },index)))).filter(x=>x.name)
 // No fallback to another model for an explicit selection or a paid job.
 const model=requested||current
 const found=models.filter(x=>x.name===model)
 if(found.length!==1)throw Error(model+(found.length?' · 网页列出多个同名模型':' · 网页未列出，请刷新模型'))
 const target=found[0]
 if(target.reason)throw Error(model+' · '+target.reason)
 const row=rows[target.index]
 if(!(await row.innerText()).split('\n').some(s=>s.trim()===model))throw Error('网页模型列表已变化，请重新选择')
 // A control in the centre of a row may be a separate tooltip or CTA.
 // Click the label when available, without overriding actionability checks.
 const label=await row.$('text='+JSON.stringify(model))
 const control=label&&await label.isVisible()?label:row
 try{await control.click({timeout:5000})}
 catch(e){throw Error('网页未接受模型选择 · '+model+'，请检查当前选项状态后重试')}
 // Never use the still-visible menu item as proof of selection.
 await slots.or(roles).first().waitFor({state:'hidden',timeout:5000}).catch(()=>{throw Error('模型列表未收起，未能确认网页选中 '+model)})
 await page.waitForTimeout(800)
 for(let n=0;n<12&&await title()!==model;n++)await page.waitForTimeout(200)
 const verify=async()=>{
  const actual=await title()
  if(actual!==model)throw Error('网页模型不一致，要求 '+model+'，实际 '+actual+'。未提交')
 }
 await verify()
 target.availability='verified'
 return {model,models,target,verify}
}
module.exports=async function({box,foot,right,editor,page},want={},strict=false){
 const wait=(ms=420)=>page.waitForTimeout(ms)
 if(strict&&!want?.model)throw Error('缺少目标模型，请重新同步模型和报价')
 const {model,models,target,verify}=await chooseModel(page,foot,want.model)
 const duration=foot.getByText(/^\d+\s*(s|秒)$/).filter({visible:true})
 const values={model},choices={}
 async function settings(apply){
  await verify()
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
  await verify()
 }
 await settings(true)
 if(strict&&Object.keys(values).some(k=>values[k]!==want[k]))throw Error('平台参数与工作台不符')
 const price=right.locator('.KsButton:visible').filter({has:page.locator('.KsIconCoin')})
 const amount=await price.count()===1?(await price.innerText()).trim():''
 return {info:{models,values,choices,cost:/^\d+$/.test(amount)?amount+' 积分':null,eta:target.eta},verifySettings:()=>settings(false),verifyModel:verify}
}
