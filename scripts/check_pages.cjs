// Screenshot pages at phone and desktop widths and report overflow and console errors.
// Usage: PLAYWRIGHT=<path to playwright> node check_pages.cjs <outdir> <page.html[?query]> [...]

const { chromium } = require(process.env.PLAYWRIGHT || "playwright");
const BASE = process.env.BASE || "http://127.0.0.1:8791/";

(async () => {
  const [outdir, ...pages] = process.argv.slice(2);
  const browser = await chromium.launch();
  const sizes = [
    { name: "phone", viewport: { width: 390, height: 844 }, isMobile: true, colorScheme: "light" },
    { name: "desk", viewport: { width: 1400, height: 1000 }, isMobile: false, colorScheme: "light" },
  ];
  if (process.env.DARK) sizes.push({ name: "phone-dark", viewport: { width: 390, height: 844 }, isMobile: true, colorScheme: "dark" });
  for (const page of pages) {
    for (const s of sizes) {
      const ctx = await browser.newContext({ viewport: s.viewport, deviceScaleFactor: 1, isMobile: s.isMobile, colorScheme: s.colorScheme });
      const p = await ctx.newPage();
      const errors = [];
      p.on("console", (m) => { if (m.type() === "error") errors.push(m.text()); });
      p.on("pageerror", (e) => errors.push(String(e)));
      await p.goto(BASE + page, { waitUntil: "networkidle", timeout: 60000 });
      await p.waitForTimeout(Number(process.env.WAIT || 800));
      const wide = await p.evaluate(() => [...document.querySelectorAll("body *")]
        .filter((e) => e.getBoundingClientRect().right > window.innerWidth + 1 && getComputedStyle(e).position !== "fixed")
        .map((e) => e.tagName.toLowerCase() + (e.className ? "." + String(e.className).split(" ")[0] : "")).slice(0, 6));
      const sw = await p.evaluate(() => document.documentElement.scrollWidth);
      const tag = page.replace(/[^a-z0-9]+/gi, "_").replace(/_html.*/, "");
      const h = Math.min(await p.evaluate(() => document.documentElement.scrollHeight), 7000);
      await p.setViewportSize({ width: s.viewport.width, height: h });
      await p.waitForTimeout(300);
      await p.screenshot({ path: `${outdir}/${tag}-${s.name}.png` });
      console.log(`${tag} ${s.name}: scrollWidth ${sw}${wide.length ? " overflow " + JSON.stringify(wide) : ""}${errors.length ? " ERRORS " + JSON.stringify(errors.slice(0, 3)) : ""}`);
      await ctx.close();
    }
  }
  await browser.close();
})();
