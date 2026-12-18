// Screenshot each title-card/diagram slide in graphics.html at 1920x1080.
// Usage: node render_graphics.js
const { chromium } = require('playwright');
const path = require('path');

const SLIDES = ['s_cover', 's_pipeline', 's_before_after', 's_defense', 's_economics', 's_outro'];

async function run() {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
  const fileUrl = 'file://' + path.resolve(__dirname, 'graphics.html');
  await page.goto(fileUrl);
  for (const id of SLIDES) {
    await page.evaluate((ids) => {
      for (const s of document.querySelectorAll('.slide')) s.style.display = 'none';
      document.getElementById(ids).style.display = 'flex';
    }, id);
    await page.screenshot({ path: path.resolve(__dirname, 'assets', `${id}.png`) });
  }
  await browser.close();
  console.log('done');
}

run().catch((e) => { console.error(e); process.exit(1); });
