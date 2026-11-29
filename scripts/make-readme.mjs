// Renders the images used by README.md into .github/readme/ (light + dark versions).
// Only photos without people. Usage: node scripts/make-readme.mjs  (needs Playwright)
import { createRequire } from 'node:module'
import { readFileSync, mkdirSync } from 'node:fs'
const { chromium } = createRequire(import.meta.url)('playwright')
const root = new URL('../', import.meta.url).pathname
const out = root + '.github/readme/'
mkdirSync(out, { recursive: true })
const win = {}; new Function('window', readFileSync(root + 'site/data.js', 'utf8'))(win)
const T = win.TRIP
const pic = (id, dir = '.') => 'data:image/jpeg;base64,' + readFileSync(`${root}site/img/${dir}/${id}.jpg`).toString('base64')
const cap = id => T.photos.find(p => p.id === id)

const theme = {
  light: { bg: '#f3eee4', ink: '#141413', mid: '#55524c', soft: '#8d897f', line: '#d9d2c3', land: '#e9e2d4' },
  dark: { bg: '#141413', ink: '#f3eee4', mid: '#bdb7aa', soft: '#8d897f', line: '#34322e', land: '#1f1e1c' },
}
const head = c => `<!doctype html><html><head>
<link href="https://fonts.googleapis.com/css2?family=EB+Garamond:wght@400;500&family=Geist:wght@400;500&display=block" rel="stylesheet">
<style>html,body{margin:0;background:${c.bg};color:${c.ink};overflow:hidden}
.eb{font-family:"EB Garamond"} .g{font-family:"Geist"}
.ph{border-radius:12px;overflow:hidden;box-shadow:0 1px 2px rgba(0,0,0,.08),0 14px 34px rgba(0,0,0,.16)}
.ph img{width:100%;height:100%;object-fit:cover;display:block}</style></head><body>`

// 1. Banner: title + a fan of photos
const banner = c => head(c) + `
<div style="position:relative;width:1600px;height:640px">
  <div class="g" style="position:absolute;left:96px;top:104px;font-size:24px;font-weight:500;color:${c.soft}">November 24 – 28, 2026</div>
  <div class="eb" style="position:absolute;left:88px;top:150px;font-size:190px;line-height:.82;letter-spacing:-.05em">New<br>York</div>
  <div class="g" style="position:absolute;left:96px;top:480px;font-size:28px;line-height:1.4;color:${c.mid};width:600px">Five days, one pocket notebook, and a lot of walking.</div>
  ${[['0748', 700, 70, -6], ['0814', 930, 40, 3], ['0803', 1160, 90, -2], ['0868', 820, 330, 4], ['0842', 1100, 350, -4]]
    .map(([id, x, y, r]) => `<div class="ph" style="position:absolute;left:${x}px;top:${y}px;width:260px;height:${y > 200 ? 250 : 310}px;transform:rotate(${r}deg)"><img src="${pic(id)}"></div>`).join('')}
</div></body></html>`

// 2. Map: boroughs, routes and a dot for every place
const map = c => {
  const P = Object.fromEntries(T.places.map(p => [p.id, p]))
  const routes = Object.values(T.routes).map(r => `<polyline points="${r.map(id => `${P[id].x},${P[id].y}`).join(' ')}" fill="none" stroke="${c.ink}" stroke-opacity=".28" stroke-width="2" stroke-linejoin="round"/>`).join('')
  const pad = 30
  return head(c) + `
<div style="position:relative;width:1600px;height:1000px">
  <svg viewBox="${-pad} ${-pad} ${T.map.w + 2 * pad} ${T.map.h + 2 * pad}" style="position:absolute;left:560px;top:20px;height:960px">
    ${T.map.boroughs.map(b => `<path d="${b.d}" fill="${c.land}" stroke="${c.line}" stroke-width="1.5"/>`).join('')}
    ${routes}
    ${T.places.map(p => `<circle cx="${p.x}" cy="${p.y}" r="${p.id === 'home' ? 9 : 6}" fill="${p.id === 'home' ? c.bg : c.ink}" stroke="${c.ink}" stroke-width="${p.id === 'home' ? 3 : 0}"/>`).join('')}
  </svg>
  <div class="g" style="position:absolute;left:96px;top:120px;font-size:22px;font-weight:500;color:${c.soft};letter-spacing:.02em">THE MAP</div>
  <div class="eb" style="position:absolute;left:92px;top:160px;font-size:88px;line-height:.95;letter-spacing:-.03em">${T.places.length} places,<br>two boroughs,<br>a lot of walking.</div>
  <div class="g" style="position:absolute;left:96px;top:500px;font-size:24px;line-height:1.5;color:${c.mid};width:440px">Every stop is a dot. On the site, zoom in for names and photos, filter by day, or play the whole trip.</div>
  <div class="g" style="position:absolute;left:96px;bottom:110px;display:flex;flex-direction:column;gap:14px;font-size:22px">
    ${T.days.map(d => `<div style="display:flex;gap:18px;align-items:baseline"><span style="width:120px;color:${c.soft}">${d.label}</span><span class="eb" style="font-size:30px">${d.steps.toLocaleString('en-US')}</span><span style="color:${c.soft}">steps</span></div>`).join('')}
  </div>
</div></body></html>`
}

// 3. Photo strip with captions
const STRIP = ['0855', '0757', '0862', '0969', '0850', '0965']
const strip = (c, ids) => head(c) + `
<div style="display:flex;gap:28px;padding:40px 56px 48px;width:max-content">
  ${ids.map(id => `<figure style="margin:0;width:340px">
    <div class="ph" style="height:425px"><img src="${pic(id)}"></div>
    <figcaption class="eb" style="margin-top:18px;font-size:28px;line-height:1.15">${cap(id).caption}</figcaption>
    <div class="g" style="margin-top:6px;font-size:18px;color:${c.soft}">${cap(id).place}</div>
  </figure>`).join('')}
</div></body></html>`

const b = await chromium.launch()
for (const [mode, c] of Object.entries(theme)) {
  const page = await b.newPage({ viewport: { width: 1600, height: 1000 }, deviceScaleFactor: 1 })
  const shot = async (html, name, w, h) => {
    await page.setViewportSize({ width: w, height: h })
    await page.setContent(html, { waitUntil: 'networkidle' }); await page.evaluate(() => document.fonts.ready)
    await page.screenshot({ path: `${out}${name}-${mode}.jpg`, type: 'jpeg', quality: 84 })
  }
  await shot(banner(c), 'banner', 1600, 640)
  await shot(map(c), 'map', 1600, 1000)
  await shot(strip(c, STRIP.slice(0, 3)), 'photos-1', 1188, 590)
  await shot(strip(c, STRIP.slice(3)), 'photos-2', 1188, 590)
  await page.close()
}
await b.close()
console.log('README images ->', out)
