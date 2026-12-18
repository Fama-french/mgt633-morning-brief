// One-off screenshot capture of the redesigned Morning Brief app for design QA.
// Usage: node screenshot.js <baseUrl> <outDir>
const { chromium } = require('playwright');

const BASE = process.argv[2] || 'http://localhost:8777';
const OUT = process.argv[3] || '../../app/screenshots';
const SIZES = [
  { name: '1440x900', width: 1440, height: 900 },
  { name: '1920x1080', width: 1920, height: 1080 },
  { name: '1280x720', width: 1280, height: 720 },
];

async function clickByText(page, text) {
  const el = page.getByText(text, { exact: false }).first();
  await el.click();
  await page.waitForTimeout(900);
}

async function run() {
  const browser = await chromium.launch();
  for (const size of SIZES) {
    const page = await browser.newPage({ viewport: { width: size.width, height: size.height } });
    await page.goto(BASE, { waitUntil: 'networkidle' });
    await page.waitForTimeout(1500);

    // Default: Morning Brief page, first analyst (Daniel, alphabetically first)
    await page.screenshot({ path: `${OUT}/${size.name}_01_brief_daniel.png`, fullPage: true });

    // Switch analyst to Maya via the segmented control (the core personalization moment)
    try {
      await clickByText(page, 'Oil & Gas');
      await page.screenshot({ path: `${OUT}/${size.name}_02_brief_maya.png`, fullPage: true });
    } catch (e) { console.error('maya switch failed', e.message); }

    // Needs review expander (should already be expanded if queue non-empty, else click it)
    try {
      const reviewToggle = page.getByText('Needs review', { exact: false }).first();
      await reviewToggle.scrollIntoViewIfNeeded();
      await page.screenshot({ path: `${OUT}/${size.name}_03_review_queue.png`, fullPage: true });
    } catch (e) { console.error('review shot failed', e.message); }

    // My Profile page
    try {
      await page.getByText('My Profile', { exact: false }).first().click();
      await page.waitForTimeout(900);
      await page.screenshot({ path: `${OUT}/${size.name}_04_my_profile.png`, fullPage: true });
    } catch (e) { console.error('profile shot failed', e.message); }

    // Behind the Scenes page
    try {
      await page.getByText('Behind the Scenes', { exact: false }).first().click();
      await page.waitForTimeout(900);
      await page.screenshot({ path: `${OUT}/${size.name}_05_behind_the_scenes.png`, fullPage: true });
    } catch (e) { console.error('scenes shot failed', e.message); }

    await page.close();
  }
  await browser.close();
}

run().then(() => console.log('done')).catch((e) => { console.error(e); process.exit(1); });
