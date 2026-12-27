// Local Chrome smoke test using the built-in DevTools protocol. No browser test package required.
import { spawn } from 'node:child_process'
import { existsSync, mkdtempSync, readFileSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'

const root = 'http://127.0.0.1:8080'
const api = 'http://127.0.0.1:8000'
const chromePath = process.env.CHROME_PATH || 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe'
const profileDir = mkdtempSync(join(tmpdir(), 'twiggy-browser-'))
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms))
const tokenResponse = await fetch(api + '/api/eval/token', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ diet: 'veg', allergens: [], city: 'Bengaluru', budget: 1000 }) })
if (!tokenResponse.ok) throw new Error('API token setup failed')
const token = (await tokenResponse.json()).token
const auth = { 'Content-Type': 'application/json', Authorization: 'Bearer ' + token }
await fetch(api + '/api/cart/items', { method: 'PUT', headers: auth, body: JSON.stringify({ dish_id: 'D0001', quantity: 1 }) })
const confirmation = await (await fetch(api + '/api/orders/preview', { method: 'POST', headers: auth, body: '{}' })).json()
const placed = await fetch(api + '/api/orders', { method: 'POST', headers: auth, body: JSON.stringify({ confirmation_id: confirmation.confirmation_id }) })
if (!placed.ok) throw new Error('Test order setup failed')

const chrome = spawn(chromePath, ['--headless=new', '--no-first-run', '--disable-gpu', '--remote-allow-origins=*', '--remote-debugging-port=0', `--user-data-dir=${profileDir}`, '--window-size=1440,900', root], { stdio: 'ignore' })
let socket
try {
  const portFile = join(profileDir, 'DevToolsActivePort')
  for (let i = 0; i < 80 && !existsSync(portFile); i++) await sleep(100)
  if (!existsSync(portFile)) throw new Error('Chrome did not start')
  const port = Number(readFileSync(portFile, 'utf8').split('\n')[0])
  let page
  for (let i = 0; i < 40; i++) {
    const pages = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json()
    page = pages.find(x => x.type === 'page' && x.url.startsWith(root))
    if (page) break
    await sleep(100)
  }
  if (!page) throw new Error('Storefront tab did not open')
  socket = new WebSocket(page.webSocketDebuggerUrl)
  await new Promise((resolve, reject) => { socket.addEventListener('open', resolve, { once: true }); socket.addEventListener('error', reject, { once: true }) })
  let id = 0
  const pending = new Map()
  socket.addEventListener('message', event => {
    const response = JSON.parse(event.data)
    if (response.id && pending.has(response.id)) {
      const { resolve, reject } = pending.get(response.id)
      pending.delete(response.id)
      response.error ? reject(new Error(response.error.message)) : resolve(response.result)
    }
  })
  function command(method, params = {}) {
    const requestId = ++id
    return new Promise((resolve, reject) => { pending.set(requestId, { resolve, reject }); socket.send(JSON.stringify({ id: requestId, method, params })) })
  }
  async function evaluate(expression) {
    const result = await command('Runtime.evaluate', { expression, returnByValue: true, awaitPromise: true })
    if (result.exceptionDetails) throw new Error(JSON.stringify(result.exceptionDetails))
    return result.result.value
  }
  async function waitFor(expression) {
    for (let i = 0; i < 50; i++) { if (await evaluate(expression)) return; await sleep(120) }
    throw new Error(`Browser element missing: ${expression}`)
  }
  await command('Runtime.enable')
  await command('Page.enable')
  await command('Page.addScriptToEvaluateOnNewDocument', { source: `
    class TwiggySpeechMock {
      start() { setTimeout(() => { this.onresult?.({ results: [{ 0: { transcript: 'two spicy dosas' }, isFinal: true }] }); this.onend?.() }, 30) }
      stop() { this.onend?.() }
    }
    Object.defineProperty(window, 'SpeechRecognition', { configurable: true, value: TwiggySpeechMock });
    Object.defineProperty(window, 'webkitSpeechRecognition', { configurable: true, value: TwiggySpeechMock });
  ` })
  await waitFor('location.origin === "http://127.0.0.1:8080"')
  await evaluate(`localStorage.setItem('twiggy_token', ${JSON.stringify(token)})`)
  await command('Page.reload', { ignoreCache: true })
  await waitFor(`!!document.querySelector('[aria-label="Open your profile"]')`)
  await waitFor('document.body.innerText.includes("Explore restaurants")')
  await evaluate(`document.querySelector('[aria-label="Open your profile"]').click()`)
  await waitFor(`!!document.querySelector('[aria-label="Your profile"]')`)
  if (!await evaluate(`!!document.querySelector('[aria-label="Your profile"] textarea')`)) throw new Error('Address editor missing')
  await evaluate(`document.querySelector('[aria-label="Close profile"]').click()`)
  await waitFor('!!document.querySelector(".order-card-button")')
  await evaluate('document.querySelector(".order-card-button").click()')
  await waitFor(`!!document.querySelector('[aria-label="Order bill and tracking"]')`)
  const receipt = await evaluate(`document.querySelector('[aria-label="Order bill and tracking"]').innerText`)
  if (!receipt.includes('Mysore Masala Dosa') || !receipt.includes('343')) throw new Error('Bill content missing')
  await evaluate(`document.querySelector('[aria-label="Close receipt"]').click()`)
  if (!await evaluate(`!!document.querySelector('[aria-label="Speak your order"]')`)) throw new Error('Chat microphone missing')
  await evaluate(`document.querySelector('[aria-label="Speak your order"]').click()`)
  await waitFor(`document.querySelector('#chat-input').value === 'two spicy dosas'`)
  if (await evaluate(`document.querySelectorAll('.chat-row.user').length`)) throw new Error('Voice sent the draft without review')
  await waitFor(`!!document.querySelector('[aria-label="Group restaurant"] option:nth-child(2)')`)
  await evaluate(`{ const choice = document.querySelector('[aria-label="Group restaurant"]'); choice.value = 'R001'; choice.dispatchEvent(new Event('change', { bubbles: true })); }`)
  await waitFor(`!![...document.querySelectorAll('.bonus-group button')].find(x => x.textContent.includes('Create invite link') && !x.disabled)`)
  await evaluate(`[...document.querySelectorAll('.bonus-group button')].find(x => x.textContent.includes('Create invite link')).click()`)
  await waitFor(`!!document.querySelector('[aria-label="Share link"]')`)
  const invite = await evaluate(`document.querySelector('[aria-label="Share link"]').value`)
  const code = new URL(invite).searchParams.get('group')
  const guestToken = (await (await fetch(api + '/api/eval/token', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ diet: 'veg', allergens: [], city: 'Bengaluru', budget: 1000 }) })).json()).token
  const contribution = await fetch(`${api}/api/groups/${code}/items`, { method: 'POST', headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + guestToken }, body: JSON.stringify({ guest_name: 'Browser guest', dish_id: 'D0001', quantity: 1 }) })
  if (!contribution.ok) throw new Error('Guest contribution failed')
  await evaluate(`[...document.querySelectorAll('.bonus-group button')].find(x => x.textContent.includes('Refresh choices')).click()`)
  await waitFor(`document.querySelector('.bonus-group').innerText.includes('Browser guest')`)
  await evaluate(`[...document.querySelectorAll('.bonus-group button')].find(x => x.textContent.includes('Move group items')).click()`)
  await waitFor(`document.querySelector('.cart-panel').innerText.includes('Mysore Masala Dosa')`)
  const shot = await command('Page.captureScreenshot', { format: 'png' })
  const desktop = join(tmpdir(), 'twiggy-dashboard-desktop.png')
  writeFileSync(desktop, Buffer.from(shot.data, 'base64'))
  await command('Emulation.setDeviceMetricsOverride', { width: 390, height: 844, deviceScaleFactor: 1, mobile: true })
  await sleep(250)
  const mobileShot = await command('Page.captureScreenshot', { format: 'png' })
  const mobile = join(tmpdir(), 'twiggy-dashboard-mobile.png')
  writeFileSync(mobile, Buffer.from(mobileShot.data, 'base64'))
  const mobileWidth = await evaluate('document.documentElement.scrollWidth')
  if (mobileWidth > 390) throw new Error(`Mobile horizontal overflow: ${mobileWidth}px`)
  for (const width of [360, 768, 800, 1024, 1440]) {
    await command('Emulation.setDeviceMetricsOverride', { width, height: 900, deviceScaleFactor: 1, mobile: width <= 768 })
    await sleep(120)
    const layout = await evaluate(`(() => { const panel = document.querySelector('.chat-panel').getBoundingClientRect(); const footer = document.querySelector('.chat-footer').getBoundingClientRect(); return { pageWidth: document.documentElement.scrollWidth, panelTop: panel.top, panelBottom: panel.bottom, footerBottom: footer.bottom, bodyOverflow: getComputedStyle(document.querySelector('.chat-body')).overflowY } })()`)
    if (layout.pageWidth > width) throw new Error(`Horizontal overflow at ${width}px: ${layout.pageWidth}px`)
    if (layout.footerBottom > layout.panelBottom + 2 || layout.bodyOverflow !== 'auto') throw new Error(`Chat composer or scrolling failed at ${width}px: ${JSON.stringify(layout)}`)
    if (width >= 800 && layout.footerBottom > 902) throw new Error(`Chat input below viewport at ${width}px: ${JSON.stringify(layout)}`)
  }
  console.log(`Browser smoke passed: profile, bill, simulated speech draft, group invite/guest/refresh/cart, responsive width. Screenshots: ${desktop}, ${mobile}`)
} finally {
  socket?.close()
  chrome.kill()
}
