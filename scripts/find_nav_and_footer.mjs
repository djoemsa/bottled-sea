import { createRequire } from "module";
const require = createRequire(import.meta.url);
const { chromium } = require("C:/Users/LENOVO/AppData/Roaming/npm/node_modules/@playwright/mcp/node_modules/playwright");

async function findNavAndFooter() {
  const browser = await chromium.launch({
    headless: true,
    executablePath: "C:/Users/LENOVO/AppData/Local/ms-playwright/chromium-1248/chrome-win64/chrome.exe"
  });

  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await page.goto("http://localhost:8080/", { waitUntil: "domcontentloaded", timeout: 15000 });
  await page.waitForTimeout(2000);

  const elements = await page.evaluate(() => {
    const navs = Array.from(document.querySelectorAll('nav, [data-name*="Nav" i], [data-framer-name*="Nav" i], [class*="nav" i]')).map(el => ({
      tag: el.tagName,
      name: el.getAttribute('data-name') || el.getAttribute('data-framer-name'),
      className: String(el.className).slice(0, 50),
      top: Math.round(el.getBoundingClientRect().top + window.scrollY),
      height: Math.round(el.getBoundingClientRect().height)
    }));

    const footers = Array.from(document.querySelectorAll('footer, [data-name*="Footer" i], [data-framer-name*="Footer" i], [class*="footer" i]')).map(el => ({
      tag: el.tagName,
      name: el.getAttribute('data-name') || el.getAttribute('data-framer-name'),
      className: String(el.className).slice(0, 50),
      top: Math.round(el.getBoundingClientRect().top + window.scrollY),
      height: Math.round(el.getBoundingClientRect().height)
    }));

    // Also look at bottom of .framer-wf15U
    const lastElements = Array.from(document.querySelector('.framer-wf15U')?.children || []).slice(-5).map(el => ({
      tag: el.tagName,
      name: el.getAttribute('data-name') || el.getAttribute('data-framer-name'),
      className: String(el.className).slice(0, 50),
      top: Math.round(el.getBoundingClientRect().top + window.scrollY),
      height: Math.round(el.getBoundingClientRect().height)
    }));

    return { navs, footers, lastElements };
  });

  console.log("Found:", JSON.stringify(elements, null, 2));
  await browser.close();
}

findNavAndFooter().catch(console.error);
