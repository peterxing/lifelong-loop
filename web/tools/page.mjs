// Reads web pages the way a person sees them, for pages that only fill themselves in inside a browser.
//   echo '["https://www.example.gov.sg/"]' | node tools/page.mjs     Prints {address: {status, text}}. Used by tools/fresh.py.
import { text } from 'node:stream/consumers';
import { chromium } from 'playwright-core';

const urls = JSON.parse(await text(process.stdin)), out = {};
const browser = await chromium.launch({ channel: 'msedge', headless: true });
const context = await browser.newContext({ locale: 'en-SG', viewport: { width: 1280, height: 1000 }, userAgent: `Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/${browser.version().split('.')[0]}.0.0.0 Safari/537.36 Edg/${browser.version().split('.')[0]}.0.0.0` });
await context.route('**/*', (r) => (['image', 'media', 'font'].includes(r.request().resourceType()) ? r.abort() : r.continue()));
const read = async (url) => {
  const page = await context.newPage();
  try {
    const r = await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 45000 });
    await page.waitForLoadState('networkidle', { timeout: 12000 }).catch(() => {});
    await page.waitForTimeout(700);
    // What's on show, then everything, since answers are often folded away until someone clicks.
    out[url] = { status: r?.status() ?? 0, text: await page.evaluate(() => { const seen = document.body.innerText; document.querySelectorAll('script, style, noscript, svg, template').forEach((e) => e.remove()); return `${seen}\n${[...document.body.querySelectorAll('*')].filter((e) => !e.children.length && e.textContent.trim()).map((e) => e.textContent.trim()).join('\n')}\n${document.body.textContent}`; }) };
    if (r && r.status() >= 400) out[url] = { status: r.status(), text: '', why: String(r.status()) };
  } catch (e) { out[url] = { status: 0, text: '', why: String(e.message ?? e).split('\n')[0].slice(0, 120) }; }
  await page.close();
};
const queue = [...urls];
await Promise.all(Array.from({ length: 4 }, async () => { while (queue.length) await read(queue.shift()); }));
await browser.close();
process.stdout.write(JSON.stringify(out));
