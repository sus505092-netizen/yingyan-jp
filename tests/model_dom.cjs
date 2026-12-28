// Offline only. Every menu, rate, and response below is a test fixture.
// node tests/model_dom.cjs [directory containing node_modules/playwright-core]
const assert = require('node:assert/strict')
const fs = require('node:fs')
const path = require('node:path')
const {chromium} = require(require.resolve('playwright-core', {paths:[process.argv[2] || process.cwd()]}))
const readParameters = require('../classic/parameters.cjs')
const {access, navigate, pageAccess} = require('../classic/sym_access.cjs')
const model = s => 'Dreamina Seedance ' + s
const models = ['2.5', '2.5 Flash', '2.0', '2.0 Fast', '2.0 Mini'].map(model)
const sample = {model: models[4], seconds: 15, resolution: '720p', ratio: '9:16', audio: true}

async function menu(page, options = {}) {
  const {portal = false, reject = false, disabled = '', signal = '', timed = false} = options
  const rows = models.map((name, i) => {
    const attr = portal ? 'role=option' : 'slot=slot-item-render-' + i
    const click = reject ? '' : timed ? 'setTimeout(()=>active.innerText=this.firstElementChild.innerText,1150)' : 'active.innerText=this.firstElementChild.innerText'
    return '<div '+attr+' '+(i === 0 ? disabled : '')+' onclick="window.lastClick='+i+';choices.hidden=true;'+click+'">' +
      '<span>'+name+'</span><div>2 credits/s</div><div>5m</div>' +
      '<i name=filled-lock hidden>Locked</i><button disabled aria-disabled=true class=cursor-not-allowed>Info</button>' +
      (i===0 ? '<div>'+signal+'</div>' : '')+'</div>'
  }).join('')
  const list = '<div hidden id=choices>'+rows+'</div>'
  await page.setContent('<main><footer><button id=active onclick="choices.hidden=false">'+sample.model+'</button>' +
    (!portal ? list : '')+'<button onclick="prefs.hidden=!prefs.hidden">15s</button>'+
    '<div id=right><button class=KsButton><span class=KsIconCoin></span>30</button></div></footer>'+
    '<div hidden id=prefs><input role=slider type=range min=4 max=15 step=1 value=15><input type=text value=15>'+
    ['720p','9:16'].map(s=>'<div class=KsSelect aria-disabled=true><span class=value-field__texted__display>'+s+'</span></div>').join('')+
    '<button role=switch disabled aria-checked=true>Audio</button></div></main>'+(portal ? list : ''))
  await page.evaluate(()=>{window.lastClick=null})
  return {page,box:page.locator('main'), foot:page.locator('footer'), right:page.locator('#right')}
}
async function testUI(page, info) {
  const source = fs.readFileSync(path.join(__dirname,'../classic/board.js'),'utf8')
  await page.setContent('<div id=panel></div>')
  await page.addScriptTag({content:
    'let segment=0;const E=String,scope=()=>({doc:1}),parts=()=>[],btn=()=>"",opt=()=>"",req=async()=>window.fixture;'+
    'function paintOutput(){panel.innerHTML=settingsGrid(null,true)};'+
    source.slice(source.indexOf('let studioPrefs='),source.indexOf('function taskRing('))
  })
  const cache = {...info, values:sample, models:models.map((name,i)=>({name,reason:i===4?'':'平台锁定'}))}
  await page.evaluate(async cache=>{window.fixture=cache;await fetchPrefs(undefined,true)},cache)
  const option = page.locator('[data-key=model] option')
  assert.equal(await option.count(),5)
  assert.equal(await page.locator('[data-key=model] option:disabled').count(),0)
  assert((await option.allInnerTexts()).every(s=>s.includes('待核验')))
  await page.evaluate(async info=>{
    window.fixture=info
    window.fixture.models[3].availability='disabled'
    window.fixture.models[3].reason='Unavailable'
    await changeParam('model',info.values.model)
  },info)
  assert.equal(await page.locator('[data-key=model]').inputValue(),info.values.model)
  assert.equal(await option.nth(3).evaluate(x=>x.disabled),true,await page.locator("#panel").innerText())
  assert((await option.nth(0).innerText()).includes('已核验'))
  await page.evaluate(async name=>{await changeParam('model',name)},models[2])
  assert.equal(await page.locator('[data-key=model]').inputValue(),info.values.model)
  assert.match(await page.locator('#panel').innerText(),/同步失败/)
}
;(async()=>{
  const browser=await chromium.launch({channel:'chrome',headless:true})
  try {
    const page=await browser.newPage({offline:true})
    await page.route('**/*', route=>route.abort())
    page.setDefaultTimeout(2500)
    let result
    for (const [i,name] of models.entries()) {
      const context=await menu(page,{portal:i===1,timed:i===2})
      const answer=await readParameters(context,{...sample,model:name},true)
      assert.equal(await page.evaluate(()=>window.lastClick),i)
      assert.equal(answer.info.values.model,name)
      assert.equal(answer.info.models.filter(x=>x.availability==='verified').length,1)
      assert.equal(answer.info.models.filter(x=>x.availability==='unverified').length,4)
      assert.equal(answer.info.cost,'30 积分')
      if (i===0) {
        result=answer.info
        await answer.verifySettings()
        await page.locator('#active').evaluate(el=>{el.innerText='Dreamina Seedance other'})
        await assert.rejects(answer.verifySettings,/网页模型不一致/)
        await assert.rejects(answer.verifyModel,/网页模型不一致/)
      }
    }
    console.log('Offline menu: all five switches, portal, delayed selection, quote, post-upload model drift passed')
    for (const test of [{disabled:'aria-disabled=true'},{disabled:'disabled'},{signal:'Unavailable'}]){
      const ctx=await menu(page,test)
      await assert.rejects(readParameters(ctx,{model:models[0]}),/网页明确禁用|Unavailable/)
      assert.equal(await page.evaluate(()=>window.lastClick),null)
    }
    await assert.rejects(readParameters(await menu(page),{model:'missing'}),/网页未列出/)
    await assert.rejects(readParameters(await menu(page,{reject:true}),{model:models[0]}),/网页模型不一致/)
    await assert.rejects(readParameters(await menu(page),{...sample,seconds:16}),/不支持该时长/)
    console.log('Offline negatives: explicit disabled, missing, ignored selection and out-of-range duration passed')
    await testUI(page,result)
    console.log('UI: stale cached locks, verified selection, explicit disabled, response mismatch passed')
    const url='https://ads.tiktok.com/creative/creativestudio/image-to-video'
    assert.equal(access(url,'',false),null)
    assert.equal(access(url,'',true).code,'AUTH')
    assert.equal(access(url,'验证码',true).code,'CHALLENGE')
    assert.equal(access('https://example.org/','',false).code,'REDIRECT')
    const home='https://ads.tiktok.com/creative/creativestudio/home/private-id?token=test-value#fragment'
    const create='https://ads.tiktok.com/creative/creativestudio/create'
    const onRoute=url=>({url:()=>url,getByRole:page.getByRole.bind(page),getByText:page.getByText.bind(page),locator:page.locator.bind(page)})
    assert.equal(access(home,'',false,true).code,'LANDING')
    assert.equal(access(create,'',false,false).code,'REDIRECT')
    assert.equal(access(url+'/other','',false,true).code,'REDIRECT')
    assert.equal(access('https://ads.tiktok.com.example.org/creative/creativestudio/create','',false,true).code,'REDIRECT')
    assert.equal(access('https://user:private@ads.tiktok.com/creative/creativestudio/image-to-video','',false,true).code,'REDIRECT')
    await page.setContent('<button hidden>登录</button><script>setTimeout(()=>document.querySelector("button").hidden=false,200)</script>')
    const expired=await pageAccess(onRoute(home),true)
    assert.equal(expired.code,'AUTH')
    assert.doesNotMatch(expired.message,/private|token|test-value|fragment/)
    await page.setContent('<div data-chatbox-part=container><div data-chatbox-part=header></div><div contenteditable=true></div><div data-chatbox-part=footer>Dreamina Seedance 2.0</div></div>')
    assert.equal(await pageAccess(onRoute(create),true),null)
    assert.equal((await pageAccess(onRoute(home),true)).code,'LANDING')
    console.log('Offline routes: delayed login, sanitized landing, strict composer signature and unknown route rejection passed')
    let attempts=0
    await navigate({goto:async()=>{if(!attempts++)throw Error('net::ERR_CONNECTION_CLOSED');return {status:()=>200}},waitForTimeout:async()=>{}},()=>{})
    assert.equal(attempts,2)
    await assert.rejects(navigate({goto:async()=>({status:()=>403})},()=>{}),/SYM_DENIED/)
    console.log('Offline navigation: login, challenge, redirect, transient network retry and 403 passed')
  } finally {await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
