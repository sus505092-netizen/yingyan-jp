const assert = require('node:assert/strict')
const path = require('node:path')
const [pkg, out] = process.argv.slice(2)
const {chromium} = require(path.join(pkg, 'node_modules/playwright-core'))

;(async () => {
  const browser = await chromium.launch({channel: 'chrome', headless: true})
  try {
    const page = await browser.newPage({viewport: {width: 1440, height: 900}, locale: 'zh-CN'})
    page.setDefaultTimeout(7500)
    const origin = 'http://127.0.0.1:' + process.env.JP_PORT
    const errors = []
    await page.route('**/*', route => {
      const {origin: site, protocol} = new URL(route.request().url())
      if (site === origin || ['blob:', 'data:'].includes(protocol)) return route.continue()
      errors.push('external resource')
      return route.abort()
    })
    page.on('pageerror', e => errors.push(e.message))
    page.on('response', r => { if (r.status() >= 400) errors.push([new URL(r.url()).pathname, r.status()]) })
    await page.goto(origin)
    await page.waitForSelector('#products article')
    assert.equal(await page.locator('#products article').count(), 7)
    const nav = page.locator('nav button')
    assert.equal(await nav.count(), 5)
    async function capture(file) {
      await page.mouse.move(1400, 30)
      await page.waitForTimeout(520)
      await page.evaluate(async () => {
        await document.fonts.ready
        await Promise.all([...document.images].map(img => img.decode()))
      })
      const content = await page.locator('body').innerText()
      assert.doesNotMatch(content, /[A-Z]:[\\/]|@|(?:https?|file):\/\/|[0-9]{12,}/i)
      assert.deepEqual(await page.evaluate(() => [document.documentElement.scrollWidth - innerWidth,
        document.documentElement.scrollHeight - innerHeight, st.videos.length, st.jobs.length, st.docs.length]), [0,0,0,0,0])
      assert.deepEqual(errors, [])
      await page.screenshot({path: path.join(out, file + '.png')})
      console.log('Checked', file)
    }
    await capture('01-products')
    await nav.nth(1).click()
    await page.getByRole('button', {name: '选择多语言关键词'}).click()
    await page.locator('dialog #plan input').first().waitFor()
    await capture('02-collection')
    await page.locator('dialog .close').click()
    await nav.nth(2).click()
    await page.getByRole('button', {name: '区间筛选'}).click()
    await page.locator('dialog[open]').waitFor()
    await capture('03-research')
    await page.locator('dialog .close').click()
    await nav.nth(3).click()
    await capture('04-seedance')
    await nav.nth(4).click()
    await capture('05-production')
  } finally {await browser.close()}
})().catch(e => {console.error(e.message); process.exitCode = 1})
