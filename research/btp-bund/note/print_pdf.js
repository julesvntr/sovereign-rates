// Print research/btp-bund/note/note.html to docs/research/btp-bund-note.pdf (A4) with Playwright.
const path = require('path');
const { chromium } = require('playwright');

(async () => {
  const here = __dirname;
  const out = path.resolve(here, '../../../docs/research/btp-bund-note.pdf');
  const browser = await chromium.launch();
  const page = await browser.newPage();
  await page.goto('file://' + path.join(here, 'note.html'));
  await page.evaluate(() => document.fonts.ready);
  await page.pdf({ path: out, format: 'A4', printBackground: true, preferCSSPageSize: true });
  await browser.close();
  console.log('wrote ' + out);
})();
