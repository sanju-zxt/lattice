const { chromium } = require('playwright');

const BASE = 'http://127.0.0.1:3000';
const API = 'http://127.0.0.1:8000';
const RICH_SCAN = 'bb10164a-d371-429a-a87c-ca2d5ae1ca17';

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function slowScroll(page, steps = 6, pause = 900) {
  for (let i = 1; i <= steps; i++) {
    await page.mouse.wheel(0, 300);
    await sleep(pause);
  }
  await page.evaluate(() => window.scrollTo({ top: 0, behavior: 'smooth' }));
  await sleep(pause);
}

async function swaggerRun(page, method, path, body) {
  const op = page.locator(`.opblock.opblock-${method}`).filter({ hasText: path }).first();
  await op.scrollIntoViewIfNeeded();
  await sleep(1800);
  await op.locator('.opblock-summary').click();
  await sleep(2000);
  await op.locator('button:has-text("Try it out")').first().click();
  await sleep(2000);
  if (body) {
    const ta = op.locator('textarea.body-param__text').first();
    if (await ta.count()) await ta.fill(body, { delay: 40 });
    await sleep(2000);
  }
  await op.locator('button:has-text("Execute")').first().click();
  await sleep(7000);
  const resp = op.locator('.responses-col-response, .response-col_description').first();
  if (await resp.count()) await resp.scrollIntoViewIfNeeded().catch(() => {});
  await sleep(4000);
}

async function main() {
  const browser = await chromium.launch({
    headless: true,
    args: ['--force-device-scale-factor=1', '--hide-scrollbars'],
  });
  const context = await browser.newContext({
    viewport: { width: 1280, height: 720 },
    recordVideo: { dir: __dirname, size: { width: 1280, height: 720 } },
  });
  const page = await context.newPage();
  const t0 = Date.now();
  const mark = () => `t=${((Date.now() - t0) / 1000).toFixed(1)}s`;

  // 1. Landing (0:00-0:15)
  await page.goto(BASE, { waitUntil: 'networkidle', timeout: 45000 });
  await sleep(8000);
  await slowScroll(page, 6, 1250);
  console.log('landing done', mark());

  // 2. Login (0:15-0:33)
  await page.goto(`${BASE}/login`, { waitUntil: 'networkidle' });
  await sleep(2500);
  await page.fill('input[type=email]', 'e2e@latticesecurity.io', { delay: 65 });
  await sleep(1500);
  await page.fill('input[type=password]', 'TestPass123!', { delay: 65 });
  await sleep(2000);
  await page.click('button:has-text("Sign in")');
  await page.waitForURL(/dashboard|\/$/, { timeout: 20000 }).catch(() => {});
  await sleep(4000);
  console.log('login done', mark());

  // 3. Dashboard (0:33-0:50)
  await page.goto(`${BASE}/dashboard`, { waitUntil: 'networkidle' });
  await sleep(7000);
  await slowScroll(page, 6, 1150);
  console.log('dashboard done', mark());

  // 4. Start a scan (0:50-1:07)
  await page.goto(`${BASE}/scan`, { waitUntil: 'networkidle' });
  await sleep(3000);
  await page.fill('input[placeholder="example.com"]', 'example.com', { delay: 140 });
  await sleep(3000);
  await page.click('button[type=submit]');
  await sleep(7000);
  console.log('scan started', mark());

  // 5. Rich results (1:07-1:32)
  await page.goto(`${BASE}/results/${RICH_SCAN}`, { waitUntil: 'networkidle', timeout: 45000 });
  await sleep(9000);
  await slowScroll(page, 13, 1150);
  console.log('results done', mark());

  // 6. Export (CBOM/PDF) (1:32-1:43)
  try {
    const btn = page.locator('button, a').filter({ hasText: /CBOM|Export|PDF|Download/i }).first();
    if (await btn.count()) {
      await btn.click({ timeout: 4000 });
      await sleep(5000);
      await page.goto(`${BASE}/results/${RICH_SCAN}`, { waitUntil: 'networkidle' });
      await sleep(3000);
    }
  } catch (e) { console.log('export click skipped', e.message); }
  console.log('export done', mark());

  // 7. Layer pages (1:43-2:03)
  await page.goto(`${BASE}/layer/zerotrust`, { waitUntil: 'networkidle' });
  await sleep(3500);
  await slowScroll(page, 4, 950);
  await page.goto(`${BASE}/layer/certs`, { waitUntil: 'networkidle' });
  await sleep(3500);
  await slowScroll(page, 4, 950);
  console.log('layers done', mark());

  // 8. Quantum proof — Shor (2:03-2:32)
  await page.goto(`${API}/docs`, { waitUntil: 'networkidle', timeout: 45000 });
  await sleep(3500);
  try {
    await swaggerRun(page, 'post', '/quantum/shor/factor', '{"number": 15}');
    console.log('shor done', mark());
  } catch (e) { console.log('shor ui failed', e.message); }

  // 9. Grover (2:32-2:50)
  try {
    await swaggerRun(page, 'get', '/quantum/grover', null);
    console.log('grover done', mark());
  } catch (e) { console.log('grover ui failed', e.message); }

  // 10. Close on dashboard (2:50-3:00)
  await page.goto(`${BASE}/dashboard`, { waitUntil: 'networkidle' });
  await sleep(16000);
  console.log('closing done', mark());

  await context.close();
  await browser.close();
  console.log('TOTAL', ((Date.now() - t0) / 1000).toFixed(1) + 's');
}

main().catch((e) => { console.error(e); process.exit(1); });
