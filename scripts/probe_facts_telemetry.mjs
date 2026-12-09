import { createRequire } from "module";
const require = createRequire(import.meta.url);
const { chromium } = require("C:/Users/LENOVO/AppData/Roaming/npm/node_modules/@playwright/mcp/node_modules/playwright");

async function probeFacts() {
  console.log("=== PROBING FACTS SECTION ON LOCAL LOSSLESS MIRROR ===");
  const browser = await chromium.launch({
    headless: true,
    executablePath: "C:/Users/LENOVO/AppData/Local/ms-playwright/chromium-1248/chrome-win64/chrome.exe"
  });

  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await page.goto("http://localhost:8080/", { waitUntil: "domcontentloaded" });
  await page.waitForTimeout(2000);

  // Scroll to facts
  const factsLocator = page.locator('section[data-framer-name="Facts"], .framer-1vmi2ol');
  console.log("Facts section count:", await factsLocator.count());

  await factsLocator.scrollIntoViewIfNeeded();
  await page.waitForTimeout(2000);

  // Extract transform states of the number columns
  const telemetry = await page.evaluate(() => {
    const factsSec = document.querySelector('section[data-framer-name="Facts"]') || document.querySelector('.framer-1vmi2ol');
    if (!factsSec) return { error: "Facts section not found" };

    const items = factsSec.querySelectorAll('.framer-fzmpwx, [data-framer-name="Fact item"]');
    const itemData = [];

    items.forEach((item, i) => {
      const title = item.querySelector('.framer-1mb1o5n p')?.textContent?.trim();
      const numContainer = item.querySelector('.framer-1v5ca02-container');
      const strips = numContainer ? Array.from(numContainer.querySelectorAll('div[style*="will-change: transform"], div[style*="transform"]')).map(d => ({
        transform: d.style.transform,
        computedTransform: window.getComputedStyle(d).transform,
        transition: window.getComputedStyle(d).transition,
        digitCount: d.children.length,
        digits: Array.from(d.children).map(c => c.textContent.trim())
      })) : [];

      itemData.push({
        index: i,
        title,
        strips
      });
    });

    // Also check hover styles on Fact items
    return {
      itemCount: items.length,
      items: itemData
    };
  });

  console.log("Facts Telemetry Result:\n", JSON.stringify(telemetry, null, 2));

  // Test hover on Fact item 0
  const firstFact = factsLocator.locator('.framer-XQ0cX, .framer-fzmpwx').first();
  await firstFact.hover();
  await page.waitForTimeout(500);

  const hoverState = await page.evaluate(() => {
    const firstItem = document.querySelector('.framer-XQ0cX');
    return firstItem ? {
      bgColor: window.getComputedStyle(firstItem).backgroundColor,
      borderColor: window.getComputedStyle(firstItem).borderColor
    } : null;
  });
  console.log("Hover state on Fact item:", hoverState);

  await browser.close();
}

probeFacts().catch(err => {
  console.error("Probe error:", err);
  process.exit(1);
});
