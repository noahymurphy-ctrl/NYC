// Renders the link-preview image (site/og.jpg, 1200x630) with the preinstalled Chromium.
// Usage: node scripts/make-og.mjs
import { createRequire } from 'node:module'
import { readFileSync } from 'node:fs'
const { chromium } = createRequire(import.meta.url)('playwright')
const dir = new URL('../site/', import.meta.url).pathname
const pic = id => 'data:image/jpeg;base64,' + readFileSync(`${dir}img/m/${id}.jpg`).toString('base64')
const html = `<!doctype html><html><head>
<link href="https://fonts.googleapis.com/css2?family=EB+Garamond:wght@400&family=Geist:wght@400;500&display=block" rel="stylesheet">
<style>
html,body{margin:0;width:1200px;height:630px;background:#f3eee4;overflow:hidden}
.t{position:absolute;left:72px;top:150px;font:400 150px/.8 "EB Garamond";letter-spacing:-.055em;color:#141413}
.d{position:absolute;left:76px;top:96px;font:500 22px "Geist";color:#8d897f;letter-spacing:.01em}
.l{position:absolute;left:76px;top:440px;font:400 26px/1.4 "Geist";color:#55524c;width:420px}
.s{position:absolute;left:76px;bottom:64px;font:500 20px "Geist";color:#141413;display:flex;gap:34px}
.s span{color:#8d897f;font-weight:400;margin-left:6px}
.c{position:absolute;width:300px;height:375px;border-radius:14px;overflow:hidden;box-shadow:0 2px 4px rgba(0,0,0,.08),0 18px 40px rgba(0,0,0,.18)}
.c img{width:100%;height:100%;object-fit:cover}
</style></head><body>
<div class="d">November 24 – 28, 2026</div>
<div class="t">New<br>York</div>
<div class="l">Five days, one pocket notebook, and a lot of walking.</div>
<div class="s"><div>107,058<span>steps</span></div><div>34<span>places</span></div></div>
<div class="c" style="left:820px;top:40px;transform:rotate(6deg)"><img src="${pic('0814')}"></div>
<div class="c" style="left:600px;top:200px;transform:rotate(-5deg)"><img src="${pic('0868')}"></div>
<div class="c" style="left:860px;top:250px;transform:rotate(2deg)"><img src="${pic('0927')}"></div>
</body></html>`
const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1200, height: 630 } })
await p.setContent(html, { waitUntil: 'networkidle' }); await p.evaluate(() => document.fonts.ready)
await p.screenshot({ path: dir + 'og.jpg', type: 'jpeg', quality: 86 }); await b.close()
console.log('og.jpg ->', dir)
