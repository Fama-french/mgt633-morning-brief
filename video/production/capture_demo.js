// Real Playwright-driven walkthrough of the Morning Brief app, recorded to video.
// One continuous recording; timestamps of each beat are logged so assemble_video.py
// can cut the matching segment for each narration scene. No invented UI, no fake data.
// Usage: node capture_demo.js <baseUrl> <outDir>
const { chromium } = require('playwright');
const fs = require('fs');

const BASE = process.argv[2] || 'http://localhost:8901';
const OUT = process.argv[3] || 'captures';
const W = 1920, H = 1080;

async function clickText(page, text) {
  await page.getByText(text, { exact: false }).first().click();
}

async function run() {
  fs.mkdirSync(OUT, { recursive: true });
  const browser = await chromium.launch();
  const context = await browser.newContext({
    viewport: { width: W, height: H },
    recordVideo: { dir: OUT, size: { width: W, height: H } },
  });
  const page = await context.newPage();
  const t0 = Date.now();
  const marks = {};
  const mark = (name) => { marks[name] = (Date.now() - t0) / 1000; console.log(name, marks[name].toFixed(2)); };

  await page.goto(BASE, { waitUntil: 'networkidle' });
  await page.waitForTimeout(2000);
  mark('app_loaded');

  // Default view (Daniel, alphabetically first) — hold so the viewer can read it
  await page.waitForTimeout(3000);
  mark('daniel_default_seen');

  // Switch to Maya — the core personalization moment
  await clickText(page, 'Oil & Gas');
  await page.waitForTimeout(2500);
  mark('maya_switched');

  // Scroll to and reveal the top story's source link
  await page.mouse.wheel(0, 500);
  await page.waitForTimeout(2000);
  mark('maya_sources_visible');

  // Switch back to Daniel to show the brief changes with the same underlying snapshot
  await page.mouse.wheel(0, -500);
  await page.waitForTimeout(300);
  await clickText(page, 'Commercial Real Estate');
  await page.waitForTimeout(2500);
  mark('daniel_switched_back');
  await page.mouse.wheel(0, 400);
  await page.waitForTimeout(2000);
  mark('daniel_top_story_visible');

  // Needs-review queue — defense / trust & safety beat. Switch to Maya, whose
  // real run has a needs_review item from the number-checker.
  await page.mouse.wheel(0, -2000);
  await page.waitForTimeout(300);
  await clickText(page, 'Oil & Gas');
  await page.waitForTimeout(1500);
  mark('review_queue_start');
  try {
    // The expander is a real <details>/<summary>; Streamlit's own JS owns the
    // toggle and a synthetic text click doesn't reliably fire it, so open the
    // <details> directly (DOM-only, no change to app behavior or content).
    const expanderHeader = page.locator('[data-testid="stExpander"]').filter({ hasText: 'Needs review' }).first();
    await expanderHeader.scrollIntoViewIfNeeded();
    await expanderHeader.evaluate((el) => {
      const details = el.querySelector('details') || (el.tagName === 'DETAILS' ? el : null);
      if (details) details.open = true;
    });
    await page.waitForTimeout(500);
    await expanderHeader.scrollIntoViewIfNeeded();
  } catch (e) { console.error('review toggle', e.message); }
  await page.waitForTimeout(2500);
  mark('review_detail_visible');

  // My Profile
  await clickText(page, 'My Profile');
  await page.waitForTimeout(2500);
  mark('profile_visible');

  // Behind the Scenes — token/model/verification detail
  await clickText(page, 'Behind the Scenes');
  await page.waitForTimeout(3000);
  mark('behind_scenes_visible');

  await page.close();
  await context.close();
  await browser.close();

  fs.writeFileSync(`${OUT}/marks.json`, JSON.stringify(marks, null, 2));
  console.log('done, marks written');
}

run().catch((e) => { console.error(e); process.exit(1); });
