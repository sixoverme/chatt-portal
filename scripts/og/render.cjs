// Render scripts/og/card.html to site/og-image.png at 1200x630.
// Usage: PLAYWRIGHT=<path to playwright> node scripts/og/render.cjs

const path = require("path");
const { chromium } = require(process.env.PLAYWRIGHT || "playwright");

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1200, height: 630 }, deviceScaleFactor: 1 });
  await page.goto("file://" + path.join(__dirname, "card.html"));
  await page.evaluate(() => document.fonts.ready);
  const out = path.join(__dirname, "..", "..", "site", "og-image.png");
  await page.screenshot({ path: out });
  await browser.close();
  console.log(out);
})();
