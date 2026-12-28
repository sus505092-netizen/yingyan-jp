// Real product form + app server. Delay real scan responses to reproduce interleaved edits.
const assert = require('node:assert/strict')
const path = require('node:path')
const [pkg, home] = process.argv.slice(2)
const {chromium} = require(path.join(pkg, 'node_modules/playwright-core'))
const origin = 'http://127.0.0.1:' + process.env.JP_PORT
const fields = ['name', 'category', 'selling', 'prohibited', 'rule', 'kw']

;(async () => {
  const browser = await chromium.launch({channel: 'chrome', headless: true})
  try {
    const page = await browser.newPage({viewport: {width: 1600, height: 900}, locale: 'zh-CN'})
    page.setDefaultTimeout(9500)
    const errors = []
    await page.route('**/*', route => {
      const url = new URL(route.request().url())
      if (url.origin === origin || ['blob:', 'data:'].includes(url.protocol)) return route.continue()
      errors.push('external resource')
      return route.abort()
    })
    page.on('pageerror', e => errors.push(e.message))
    page.on('response', r => {
      if (r.status() >= 400) errors.push([new URL(r.url()).pathname, r.status()])
    })
    const el = id => page.locator('#' + id)
    const values = () => page.evaluate(names =>
      Object.fromEntries(names.map(k => [k, document.getElementById(k).value])), fields)
    const choose = file => el('product-photo').setInputFiles(path.join(home, 'data', file))
    const transfer = (type, file) => el('photo-dropzone').evaluate(async (zone, {type, file}) => {
      const blob = await (await fetch('/data/' + file)).blob()
      const transfer = new DataTransfer()
      transfer.items.add(new File([blob], 'product.' + file.split('.').pop(), {type: blob.type}))
      zone.dispatchEvent(type === 'paste' ?
        new ClipboardEvent(type, {clipboardData: transfer, bubbles: true}) :
        new DragEvent(type, {dataTransfer: transfer, bubbles: true}))
    }, {type, file})
    const ready = name => page.waitForFunction(expected =>
      document.getElementById('name').value === expected &&
      ['ready', 'review'].includes(document.getElementById('photo-status').dataset.state), name)
    const open = async () => {
      await page.locator('.bar button[onclick="product(0)"]').click()
      await el('new-product').waitFor()
    }
    const cancel = async () => {
      await page.locator('dialog .close').click()
      await el('new-product').waitFor({state: 'hidden'})
    }
    async function holdScan(file) {
      let release, fetched
      const gate = new Promise(resolve => {release = resolve})
      const done = new Promise(resolve => {fetched = resolve})
      await page.route('**/product-scan', async route => {
        const response = await route.fetch()
        fetched()
        await gate
        await route.fulfill({response})
      }, {times: 1})
      await choose(file)
      await page.locator('#photo-status[data-state="scanning"]').waitFor()
      await done
      return async () => {
        const received = page.waitForResponse(origin + '/product-scan')
        release()
        await (await received).finished()
        await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))))
      }
    }
    async function checkLayout(width, height) {
      await page.setViewportSize({width, height})
      await page.mouse.move(width - 20, 30)
      await page.waitForTimeout(450)
      const view = await page.evaluate(async () => {
        await document.fonts.ready
        await Promise.all([...document.images].filter(i => i.src && i.clientWidth > 0).map(i => i.decode()))
        const d = document.querySelector('dialog[open]')
        const b = document.querySelector('#product-save').getBoundingClientRect()
        return [d.scrollWidth <= d.clientWidth + 1, d.scrollHeight <= d.clientHeight + 1,
          b.bottom <= innerHeight && b.right <= innerWidth, st.videos.length, st.jobs.length, st.docs.length]
      })
      assert.deepEqual(view, [true, true, true, 0, 0, 0], width + 'x' + height + ' layout')
    }

    await page.goto(origin)
    await page.locator('#products article').first().waitFor()
    assert.equal(await page.locator('#products article').count(), 7)
    await open()
    await choose('2.png')
    await ready('蝴蝶枕')
    const auto = await values()
    for (const k of fields) assert.ok(auto[k].trim(), 'Not filled: ' + k)
    // This verified sample is already in the clean catalog. Review its variant name only.
    const name = '蝴蝶枕 · 米白款'
    await el('name').fill(name)
    await el('name').blur()
    assert.deepEqual(await values(), {...auto, name})
    await checkLayout(1600, 900)
    const visible = (await page.locator('body').innerText()) + JSON.stringify(auto)
    assert.doesNotMatch(visible, /[A-Z]:[\\/]|@|(?:https?|file):\/\/|[0-9]{12,}/i)
    assert.deepEqual(errors, [])
    await page.screenshot({path: path.join(home, '07-product.png')})
    await checkLayout(1366, 768)
    await checkLayout(1920, 1080)
    await cancel()
    console.log('PASS: automatic six-field scan, preview, three desktop sizes and cancel')

    await open()
    await el('product-photo').setInputFiles({name: 'broken.jpg', mimeType: 'image/jpeg', buffer: Buffer.from('invalid')})
    await page.locator('#photo-status[data-state="error"]').waitFor()
    assert.ok((await el('photo-status').innerText()).trim())
    const neutral = await page.evaluate(() => {
      const canvas = document.createElement('canvas')
      canvas.width = canvas.height = 200
      const ctx = canvas.getContext('2d')
      ctx.fillStyle = '#fafafa'
      ctx.fillRect(0, 0, 200, 200)
      return canvas.toDataURL().split(',')[1]
    })
    await el('product-photo').setInputFiles({name:'ambiguous.png',mimeType:'image/png',buffer:Buffer.from(neutral,'base64')})
    await page.locator('#photo-status[data-state="review"]').waitFor()
    assert.equal((await values()).name, '')
    await checkLayout(1366, 768)
    await el('photo-kind').selectOption('水杯')
    await ready('水杯')
    assert.ok(Object.values(await values()).every(Boolean))
    await el('photo-kind').selectOption('电热水壶')
    await ready('电热水壶')
    assert.ok((await values()).kw.includes('電気'))
    console.log('PASS: blank photo abstention and category correction')
    await transfer('drop', '1.jpg')
    await ready('矫姿带')
    await el('photo-clear').click()
    assert.ok(Object.values(await values()).every(x => x === ''))
    const releaseOld = await holdScan('1.jpg')
    await transfer('paste', '2.png')
    await ready('蝴蝶枕')
    await releaseOld()
    assert.deepEqual(await values(), auto)
    const releaseCancelled = await holdScan('1.jpg')
    await cancel()
    await open()
    await releaseCancelled()
    assert.ok(Object.values(await values()).every(x => x === ''))
    console.log('PASS: invalid image recovery, drag, clear, paste and delayed obsolete responses')

    await cancel()
    await page.locator('.bar input').fill('矫姿带')
    assert.equal(await page.locator('#products article').count(), 1)
    await open()
    const release = await holdScan('2.png')
    const custom = '蝴蝶轮廓，中央圆孔'
    await el('selling').fill(custom)
    await release()
    await ready('蝴蝶枕')
    assert.deepEqual(await values(), {...auto, selling: custom})
    const retry = page.waitForResponse(origin + '/product-scan')
    await el('photo-retry').click()
    await retry
    await ready('蝴蝶枕')
    assert.deepEqual(await values(), {...auto, selling: custom})
    const duplicate = page.waitForResponse(origin + '/product')
    await el('product-save').click()
    assert.ok((await (await duplicate).json()).error)
    await page.locator('#product-note.warning').waitFor()
    assert.deepEqual(await values(), {...auto, selling: custom})
    await el('name').fill(name)
    await el('product-save').click()
    const card = page.locator('#products article[data-p="8"]')
    await card.waitFor()
    await page.reload()
    await card.waitFor()
    assert.equal(await card.locator('h3').innerText(), name)
    await card.locator('.photo img').evaluate(img => img.decode())
    await card.locator('.photo').click()
    assert.deepEqual(await values(), {...auto, selling: custom, name})
    assert.ok(await page.locator('dialog .term').evaluateAll(ts => ts.some(t => t.value.trim())))
    assert.deepEqual(errors, [])
    console.log('PASS: in-flight edits, retry, duplicate handling, save, filter reset, photo reload, editor and search terms')
  } finally {await browser.close()}
})().catch(e => {console.error(e.stack); process.exitCode = 1})
