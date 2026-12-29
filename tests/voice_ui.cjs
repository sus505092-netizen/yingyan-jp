// Run only against an isolated replay server with an old, untranscribed draft.
// Usage: node tests/voice_ui.cjs <installed-app> <draft-id>. JP_PORT must be ephemeral.
const [pkg,oldId] = process.argv.slice(2)
const path = require('node:path')
const assert = require('node:assert/strict')
const {chromium} = require(path.join(pkg,'node_modules/playwright-core'))
const port = Number(process.env.JP_PORT)
if(!Number.isInteger(port)||port<1024||port>65535||[17981,17982].includes(port)||!Number.isInteger(Number(oldId))){
  throw Error('Supply isolated JP_PORT and a legacy draft id')
}
const origin='http://127.0.0.1:'+port
const enabled=['/state','/records','/progress','/direction','/materials','/clip','/parameters','/create','/symphonyJSON']
;(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true})
  try{
    const page=await browser.newPage({viewport:{width:1600,height:950}})
    page.setDefaultTimeout(15000)
    const errors=[]
    let creations=0
    page.on('pageerror',e=>errors.push(e.message))
    await page.route('**/*',route=>{
      const req=route.request(),url=new URL(req.url())
      if(url.origin!==origin)return route.abort()
      if(req.method()==='POST'){
        if(!enabled.includes(url.pathname))return route.abort()
        const body=req.postDataJSON()
        if(url.pathname==='/parameters'&&!body.read)return route.abort()
        if(url.pathname==='/materials'&&body.items)return route.abort()
        if(url.pathname==='/create')creations++
      }
      return route.continue()
    })
    await page.goto(origin)
    await page.waitForFunction(()=>typeof st!=='undefined'&&st?.products?.length)
    await page.locator('nav button').nth(3).click()
    const history=page.locator('select').filter({hasText:'历史指令'})
    const original=async()=>{
      await history.selectOption(oldId)
      await page.waitForSelector('.bench[data-doc="'+oldId+'"] .inspect:has-text("查看依据")')
    }
    await original()
    const editor=page.locator('.part:visible')
    const old=await editor.inputValue()
    const oldStatus=await page.innerText('.inspect')
    assert.match(oldStatus,/未核实|待核实/)
    assert.doesNotMatch(oldStatus,/无口播/)
    assert.match(await page.locator('.pane:visible small:visible').innerText(),/本段未编写台词/)
    await page.click('.inspect')
    await page.locator('.directorTabs button').nth(3).click()
    assert.match(await page.innerText('.auditView'),/重新识别口播/)
    await page.click('dialog .close')
    await editor.fill(old+'\n编辑保留')
    await page.click('#voiceRetry')
    assert.equal(creations,0)
    assert.match(await page.innerText('#toast'),/先保存/)
    assert.equal(await editor.inputValue(),old+'\n编辑保留')
    await page.reload()
    await page.waitForFunction(()=>typeof st!=='undefined'&&st?.products?.length)
    await page.locator('nav button').nth(3).click()
    await original()
    const checkLayout=async()=>{
      for(const [width,height] of [[1366,768],[1600,900],[1920,1080]]){
        await page.setViewportSize({width,height})
        await page.waitForTimeout(500)
        const valid=await page.evaluate(()=>{
          const panel=document.querySelector('.zone.compose')
          const retry=panel.querySelector('#voiceRetry')
          const parts=panel.querySelector('.part:not([hidden])')
          const copy=panel.querySelector('#symCopy')
          return !!parts&&parts.clientHeight>26&&retry.offsetWidth>0&&
            copy.getBoundingClientRect().bottom<=innerHeight&&
            panel.scrollWidth<=panel.clientWidth+1&&panel.scrollHeight<=panel.clientHeight+1
        })
        assert.ok(valid,'Check desktop layout '+width+'x'+height)
      }
    }
    await checkLayout()
    if(process.env.JP_VOICE_CHECK_OLD){
      assert.deepEqual(errors,[])
      console.log('PASS historical speech status, edit protection, layout')
      return
    }
    const first=page.waitForResponse(r=>new URL(r.url()).pathname==='/materials')
    await page.click('#voiceRetry')
    await first
    await page.waitForFunction(()=>!document.querySelector('#voiceRetry')||!document.querySelector('#voiceRetry').disabled)
    if(await page.locator('#voiceRetry:has-text("当前素材")').count())await page.click('#voiceRetry')
    await page.waitForFunction(id=>{
      const bench=document.querySelector('.bench')
      if(bench?.querySelector('.compose .tag')?.textContent==='需要处理')throw Error('Original analysis failed. Check the isolated server and speech engine.')
      return bench&&Number(bench.dataset.doc)>Number(id)&&document.querySelector('.part')&&viewReport?.语音识别
    },oldId,{timeout:180000})
    assert.equal(creations,1)
    assert.match(await page.innerText('.inspect'),/已转写/)
    await page.click('.inspect')
    await page.locator('.directorTabs button').nth(3).click()
    const cues=await page.locator('.voiceCue').count()
    assert.ok(cues>0)
    assert.equal(cues,await page.evaluate(()=>viewReport.语音识别.片段.length))
    assert.ok(await page.locator('.voiceCue').evaluateAll(nodes=>nodes.every(el=>el.querySelector('time').textContent.includes('–')&&el.querySelector('span').textContent.trim())))
    assert.equal(await page.locator('.voiceCue small').count(),await page.evaluate(()=>viewReport.话术对应?.length||0))
    await page.click('dialog .close')
    await checkLayout()
    await page.waitForSelector('select[data-key=model]')
    const segments=page.locator('#creation .seg > button')
    const total=await segments.count()
    let lines=0
    for(let i=0;i<total;i++){
      await segments.nth(i).click()
      const text=await editor.inputValue()
      const sourceWords=[...text.matchAll(/^口播：(.+)$/gm)].map(m=>m[1]).filter(x=>x!=='无')
      await page.click('#symView')
      await page.waitForFunction(()=>document.querySelector('.pane:not([hidden]) .symPreview')?.value.startsWith('{'))
      const out=JSON.parse(await page.locator('.symPreview:visible').inputValue())
      const spoken=out.分镜.filter(shot=>shot.口播&&shot.口播!=='无')
      if(sourceWords.length){
        assert.equal(out.参数.音频,true,'Test needs audio enabled in saved studio options')
        assert.ok(spoken.length,'Japanese lines were dropped before submission preview')
        assert.ok(spoken.every(shot=>/[ぁ-んァ-ン]/.test(shot.口播)))
        assert.match(await page.locator('.pane:visible small:visible').innerText(),/日语口播/)
      }
      lines+=spoken.length
      await page.click('#symView')
      assert.equal(await editor.inputValue(),text)
    }
    assert.ok(lines>0)
    await original()
    assert.equal(await editor.inputValue(),old)
    assert.deepEqual(errors,[])
    console.log('PASS reanalysis, timed cues, original preserved, three desktop sizes, segments',total,'preview lines',lines,'source cues',cues)
  }finally{await browser.close()}
})().catch(e=>{console.error(e.stack);process.exitCode=1})
