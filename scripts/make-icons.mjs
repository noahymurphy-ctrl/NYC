// Renders the NYC trip app icons (cream tile, "NY" in EB Garamond) with the preinstalled Chromium.
// Usage: node scripts/make-icons.mjs
import { createRequire } from 'node:module'
import { mkdirSync } from 'node:fs'
const { chromium } = createRequire(import.meta.url)('playwright')

const out = new URL('../site/icons/', import.meta.url).pathname
mkdirSync(out, { recursive: true })
const tile = (size, scale) => `<!doctype html><html><head>
<link href="https://fonts.googleapis.com/css2?family=EB+Garamond:wght@400&display=block" rel="stylesheet">
<style>html,body{margin:0;width:${size}px;height:${size}px;background:#f3eee4}
div{width:100%;height:100%;display:grid;place-items:center;font:400 ${size * 0.5 * scale}px/1 "EB Garamond";letter-spacing:-.06em;color:#141413;padding-bottom:${size * 0.04}px;box-sizing:border-box}</style>
</head><body><div>NY</div></body></html>`
const icons = [['apple-touch-icon.png', 180, 1], ['icon-192.png', 192, 1], ['icon-512.png', 512, 1], ['icon-maskable-512.png', 512, 0.78]]
const browser = await chromium.launch()
const page = await browser.newPage()
for (const [name, size, scale] of icons) {
  await page.setViewportSize({ width: size, height: size })
  await page.setContent(tile(size, scale), { waitUntil: 'networkidle' })
  await page.evaluate(() => document.fonts.ready)
  await page.screenshot({ path: out + name })
}
await browser.close()
console.log('icons ->', out)
