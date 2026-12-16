// Chụp khung cuối từng mẫu showreel casewide. Dùng: node casewide_showreel.cjs <puppeteer-core> <chrome> <manifest.json>
// manifest: [{id, html, t, out}]. In mỗi mẫu một dòng JSON {id, errors}. Mỗi mẫu một trang để lỗi một cảnh không kéo cả bộ.
const { pathToFileURL } = require('url');
const fs = require('fs');
(async () => {
  const puppeteer = require(process.argv[2]);
  const manifest = JSON.parse(fs.readFileSync(process.argv[4], 'utf8'));
  const browser = await puppeteer.launch({ executablePath: process.argv[3], headless: true,
    args: ['--allow-file-access-from-files', '--no-sandbox'], defaultViewport: { width: 1920, height: 1080 } });
  for (const m of manifest) {
    const errors = [];
    const page = await browser.newPage();
    page.on('pageerror', e => errors.push(String(e.message || e)));
    try {
      await page.goto(pathToFileURL(m.html).href, { waitUntil: 'load', timeout: 60000 });
      await new Promise(r => setTimeout(r, 1500));
      await page.evaluate(() => document.fonts && document.fonts.ready);
      const ok = await page.evaluate((t) => {
        const tl = window.__timelines && window.__timelines.main;
        if (!tl) return false;
        tl.pause(); tl.seek(t, false); return true;
      }, m.t);
      if (!ok) errors.push('không có timeline main');
      await new Promise(r => setTimeout(r, 250));
      await page.screenshot({ path: m.out, type: 'jpeg', quality: 88 });
    } catch (e) { errors.push(String(e.message || e)); }
    await page.close().catch(() => {});
    process.stdout.write(JSON.stringify({ id: m.id, errors }) + '\n');
  }
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
