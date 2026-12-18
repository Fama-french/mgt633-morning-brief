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
  fs.mkdirSync(`${OUT}/screens`, { recursive: true });
  const browser = await chromium.launch();
  const context = await browser.newContext({
    viewport: { width: W, height: H },
    recordVideo: { dir: OUT, size: { width: W, height: H } },
  });
  const page = await context.newPage();
  const t0 = Date.now();
  const marks = {};
  const mark = async (name) => {
    marks[name] = (Date.now() - t0) / 1000;
    console.log(name, marks[name].toFixed(2));
    await page.screenshot({ path: `${OUT}/screens/${name}.png` }).catch((e) => console.error('mark screenshot', name, e.message));
  };

  await page.goto(BASE, { waitUntil: 'networkidle' });
  await page.waitForTimeout(2000);
  await mark('app_loaded');

  // Default view (Daniel, alphabetically first) — hold so the viewer can read it
  await page.waitForTimeout(3000);
  await mark('daniel_default_seen');

  // Switch to Maya — the core personalization moment
  await clickText(page, 'Oil & Gas');
  await page.waitForTimeout(2500);
  await mark('maya_switched');

  // Scroll to and reveal the top story's source link
  await page.mouse.wheel(0, 500);
  await page.waitForTimeout(2000);
  await mark('maya_sources_visible');

  // Switch back to Daniel to show the brief changes with the same underlying snapshot
  await page.mouse.wheel(0, -500);
  await page.waitForTimeout(300);
  await clickText(page, 'Commercial Real Estate');
  await page.waitForTimeout(2500);
  await mark('daniel_switched_back');
  await page.mouse.wheel(0, 400);
  await page.waitForTimeout(2000);
  await mark('daniel_top_story_visible');

  // Needs-review queue — defense / trust & safety beat. Switch the "Morning"
  // selector to the safety-demonstration run and pick the real Maya brief
  // with the deliberate Brent digit swap (runs/defense-demo/2026-12-10_maya_oil_gas_number),
  // not the live run's own (different) needs-review item — this is the exact
  // case the narration describes.
  await page.mouse.wheel(0, -2000);
  await page.waitForTimeout(300);
  const morningCombo = page.getByRole('combobox', { name: 'Morning' });
  await morningCombo.click();
  await page.waitForTimeout(400);
  await page.getByRole('option', { name: 'Safety demonstrations (deliberately modified)', exact: true }).click();
  await page.waitForTimeout(1200);
  // Alphabetically first among the defense-demo fixtures, so .first() is the
  // real-run fixture (2026-12-10_maya_oil_gas_number), not the generic fixture_number.
  await page.getByRole('radio', { name: 'Demo: number check' }).first().click();
  // Selecting this fixture triggers a full Streamlit script rerun (new JSON read,
  // new page render pushed over the websocket); wait for its own distinctive text
  // ("Needs review (2)", only true for this fixture) rather than a fixed delay,
  // so we don't touch/scroll a DOM that's about to be replaced mid-interaction.
  await page.getByText('Needs review (2)', { exact: false }).first().waitFor({ state: 'visible', timeout: 10000 });
  await page.waitForTimeout(1000);
  await mark('review_queue_start');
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
    await page.waitForTimeout(1200);
    // Scroll to the specific Brent item (the second flagged card), not just the
    // expander header, so the on-screen figure matches the narration exactly.
    // Verify (and retry) rather than trust a single scrollIntoViewIfNeeded call,
    // since this beat is the one place the on-screen figure must match the
    // narration's "95.19 became 95.91" claim exactly.
    const brentItem = page.getByText('Brent spot jumped to 101.36 from 95.91', { exact: false }).first();
    let inView = false;
    for (let i = 0; i < 5 && !inView; i++) {
      await brentItem.scrollIntoViewIfNeeded();
      await page.waitForTimeout(300);
      inView = await brentItem.evaluate((el) => {
        const r = el.getBoundingClientRect();
        return r.top >= 0 && r.top < window.innerHeight * 0.6;
      });
    }
    if (!inView) console.error('brentItem never settled into view');
  } catch (e) { console.error('review toggle', e.message); }
  await page.waitForTimeout(2500);
  await mark('review_detail_visible');

  // Switch back to the real run before the profile/behind-the-scenes beats,
  // so those screens show the actual morning, not the safety-demo fixture.
  await page.mouse.wheel(0, -2000);
  await page.waitForTimeout(300);
  await morningCombo.click();
  await page.waitForTimeout(400);
  await page.getByRole('option', { name: 'Thursday, December 10, 2026', exact: true }).click();
  await page.waitForTimeout(1000);

  // My Profile
  await clickText(page, 'My Profile');
  await page.waitForTimeout(2500);
  await mark('profile_visible');

  // Behind the Scenes — token/model/verification detail
  await clickText(page, 'Behind the Scenes');
  await page.waitForTimeout(3000);
  await mark('behind_scenes_visible');

  await page.close();
  await context.close();
  await browser.close();

  fs.writeFileSync(`${OUT}/marks.json`, JSON.stringify(marks, null, 2));
  console.log('done, marks written');
}

run().catch((e) => { console.error(e); process.exit(1); });
