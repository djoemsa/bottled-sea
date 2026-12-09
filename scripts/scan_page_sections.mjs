import { createRequire } from "module";
const require = createRequire(import.meta.url);
const { chromium } = require("C:/Users/LENOVO/AppData/Roaming/npm/node_modules/@playwright/mcp/node_modules/playwright");

async function scanPage() {
  const browser = await chromium.launch({
    headless: true,
    executablePath: "C:/Users/LENOVO/AppData/Local/ms-playwright/chromium-1248/chrome-win64/chrome.exe"
  });

  const context = await browser.newContext({
    viewport: { width: 1440, height: 900 },
    userAgent: "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
  });
  const page = await context.newPage();

  console.log("Connecting to http://localhost:8080/...");
  await page.goto("http://localhost:8080/", { waitUntil: "domcontentloaded", timeout: 15000 });
  await page.waitForTimeout(3000);

  const sections = await page.evaluate(() => {
    const mainEl = document.querySelector('main, #main, body');
    const directSections = Array.from(document.querySelectorAll('section, [data-name]')).map(el => {
      const dataName = el.getAttribute('data-name');
      const dataFramerName = el.getAttribute('data-framer-name');
      const tag = el.tagName.toLowerCase();
      const id = el.id || '';
      const className = el.className ? String(el.className).slice(0, 50) : '';
      return { tag, id, dataName, dataFramerName, className };
    });

    // Group high-level sections (e.g. data-framer-name on sections or major containers)
    const majorElements = Array.from(document.querySelectorAll('section, div[id], [data-framer-component-type="Navigation"], [data-framer-name]'))
      .filter(el => {
        const name = el.getAttribute('data-framer-name') || el.getAttribute('data-name');
        return name && ['Section', 'Hero', 'Services', 'Portfolio', 'Strategy', 'Reviews', 'About', 'FAQ', 'Contact', 'Footer', 'Navigation', 'Navbar'].some(k => name.toLowerCase().includes(k.toLowerCase()));
      })
      .map(el => ({
        tag: el.tagName.toLowerCase(),
        id: el.id,
        name: el.getAttribute('data-framer-name') || el.getAttribute('data-name'),
        className: String(el.className || '').slice(0, 60),
        rect: {
          y: Math.round(el.getBoundingClientRect().top + window.scrollY),
          height: Math.round(el.getBoundingClientRect().height)
        }
      }));

    return { totalElements: directSections.length, majorElements };
  });

  console.log("Scan Result:", JSON.stringify(sections, null, 2));
  await browser.close();
}

scanPage().catch(err => {
  console.error("Scan error:", err);
  process.exit(1);
});
