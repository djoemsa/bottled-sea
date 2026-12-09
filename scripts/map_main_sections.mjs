import { createRequire } from "module";
const require = createRequire(import.meta.url);
const { chromium } = require("C:/Users/LENOVO/AppData/Roaming/npm/node_modules/@playwright/mcp/node_modules/playwright");

async function mapAllSections() {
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

  const tree = await page.evaluate(() => {
    // Look at document.querySelectorAll('[data-name="Main"] > *') or similar
    const mainContainer = document.querySelector('[data-name="Main"]') || document.querySelector('#main') || document.body;
    const directChildren = Array.from(mainContainer.children).map(child => {
      const name = child.getAttribute('data-name') || child.getAttribute('data-framer-name') || child.tagName;
      const tag = child.tagName.toLowerCase();
      const rect = child.getBoundingClientRect();
      const absTop = Math.round(rect.top + window.scrollY);
      const height = Math.round(rect.height);
      const className = String(child.className || '').slice(0, 40);
      return { tag, name, className, absTop, height };
    });
    return { container: mainContainer.tagName, directChildren };
  });

  console.log("Direct Children:", JSON.stringify(tree, null, 2));
  await browser.close();
}

mapAllSections().catch(err => {
  console.error("Map error:", err);
  process.exit(1);
});
