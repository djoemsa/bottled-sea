import { createRequire } from "module";
const require = createRequire(import.meta.url);
const { chromium } = require("C:/Users/LENOVO/AppData/Roaming/npm/node_modules/@playwright/mcp/node_modules/playwright");

async function inspectSections() {
  const browser = await chromium.launch({
    headless: true,
    executablePath: "C:/Users/LENOVO/AppData/Local/ms-playwright/chromium-1248/chrome-win64/chrome.exe"
  });

  const context = await browser.newContext({
    viewport: { width: 1440, height: 900 },
    userAgent: "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
  });
  const page = await context.newPage();

  await page.goto("http://localhost:8080/", { waitUntil: "domcontentloaded", timeout: 15000 });
  await page.waitForTimeout(2000);

  const sections = await page.evaluate(() => {
    const root = document.querySelector('.framer-wf15U') || document.querySelector('[data-name="Main"]');
    // find all <section> elements or direct container children
    const allSections = Array.from(document.querySelectorAll('section, [data-name$="Section"], [data-framer-name$="Section"]')).map(el => {
      const name = el.getAttribute('data-name') || el.getAttribute('data-framer-name') || '';
      const tag = el.tagName.toLowerCase();
      const rect = el.getBoundingClientRect();
      const absTop = Math.round(rect.top + window.scrollY);
      const height = Math.round(rect.height);
      const className = String(el.className || '').slice(0, 50);
      return { tag, name, className, absTop, height };
    });

    // Also find all elements inside .framer-wf15U with data-name
    const namedChildren = Array.from(root.querySelectorAll('[data-name]'))
      .filter(el => {
        // Only elements whose parent doesn't have data-name or is a high-level block
        const n = el.getAttribute('data-name');
        return el.tagName.toLowerCase() === 'section' || ['Hero', 'Services', 'Portfolio', 'Strategy', 'Reviews', 'About', 'FAQ', 'Contact', 'Footer', 'Navbar'].some(k => n.includes(k));
      })
      .map(el => ({
        tag: el.tagName.toLowerCase(),
        name: el.getAttribute('data-name'),
        className: String(el.className || '').slice(0, 50),
        absTop: Math.round(el.getBoundingClientRect().top + window.scrollY),
        height: Math.round(el.getBoundingClientRect().height)
      }));

    return { allSections, namedChildren };
  });

  console.log("Sections Found:", JSON.stringify(sections, null, 2));
  await browser.close();
}

inspectSections().catch(err => {
  console.error(err);
  process.exit(1);
});
