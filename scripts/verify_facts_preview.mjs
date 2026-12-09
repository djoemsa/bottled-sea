import { createRequire } from "module";
const require = createRequire(import.meta.url);
const { chromium } = require("C:/Users/LENOVO/AppData/Roaming/npm/node_modules/@playwright/mcp/node_modules/playwright");
import path from "path";

async function verifyFacts() {
  console.log("=== VERIFYING FACTS PREVIEW STANDALONE ===");
  const browser = await chromium.launch({
    headless: true,
    executablePath: "C:/Users/LENOVO/AppData/Local/ms-playwright/chromium-1248/chrome-win64/chrome.exe"
  });

  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const previewPath = "file:///" + path.resolve("library/neiden/facts/preview.html").replace(/\\/g, "/");
  console.log(`Navigating to ${previewPath}...`);

  await page.goto(previewPath, { waitUntil: "domcontentloaded" });
  // Wait for 1.5s animation + stagger delays to settle
  await page.waitForTimeout(2500);

  // 1. Check Card 1 (150+)
  console.log("1. Checking Card 1 Odometer Strips (150+)...");
  const card1Strips = await page.evaluate(() => {
    const card = document.querySelector('.c-1tjt2xk-container');
    if (!card) return null;
    const strips = card.querySelectorAll('.c-1v5ca02-container div[style*="will-change: transform"]');
    return Array.from(strips).map(s => s.style.transform);
  });
  console.log("Card 1 Strip Transforms:", card1Strips);
  const card1Pass = card1Strips && card1Strips[0] === 'translateY(-72px)' && card1Strips[1] === 'translateY(-360px)';
  console.log(`Card 1 Odometer (150+): ${card1Pass ? 'PASS' : 'FAIL'}`);

  // 2. Check Card 2 (92%)
  console.log("2. Checking Card 2 Odometer Strips (92%)...");
  const card2Strips = await page.evaluate(() => {
    const card = document.querySelector('.c-l3o9yn-container');
    if (!card) return null;
    const strips = card.querySelectorAll('.c-1v5ca02-container div[style*="will-change: transform"]');
    return Array.from(strips).map(s => s.style.transform);
  });
  console.log("Card 2 Strip Transforms:", card2Strips);
  const card2Pass = card2Strips && card2Strips[0] === 'translateY(-648px)' && card2Strips[1] === 'translateY(-144px)';
  console.log(`Card 2 Odometer (92%): ${card2Pass ? 'PASS' : 'FAIL'}`);

  // 3. Check Card 3 (12,800,000+)
  console.log("3. Checking Card 3 Odometer Strips (12,800,000+)...");
  const card3Strips = await page.evaluate(() => {
    const card = document.querySelector('.c-1rcrak8-container');
    if (!card) return null;
    const strips = card.querySelectorAll('.c-1v5ca02-container div[style*="will-change: transform"]');
    return Array.from(strips).map(s => s.style.transform);
  });
  console.log("Card 3 Strip Transforms:", card3Strips);
  const card3Pass = card3Strips && card3Strips[0] === 'translateY(-72px)' && card3Strips[1] === 'translateY(-144px)' && card3Strips[2] === 'translateY(-576px)';
  console.log(`Card 3 Odometer (12,800,000+): ${card3Pass ? 'PASS' : 'FAIL'}`);

  // 4. Check Card Hover Interaction
  console.log("4. Checking Card Hover Interaction...");
  const firstCard = page.locator('.c-XQ0cX').first();
  await firstCard.hover();
  await page.waitForTimeout(300);

  const hoverState = await page.evaluate(() => {
    const card = document.querySelector('.c-XQ0cX');
    const num = card ? card.querySelector('.c-1v5ca02-container') : null;
    return {
      borderColor: card ? window.getComputedStyle(card).borderColor : null,
      numTransform: num ? num.style.transform : null
    };
  });
  console.log("Card Hover State:", hoverState);
  const hoverPass = hoverState && hoverState.borderColor && hoverState.numTransform && hoverState.numTransform.includes('1.025');
  console.log(`Card Hover Gesture: ${hoverPass ? 'PASS' : 'FAIL'}`);

  const allPassed = card1Pass && card2Pass && card3Pass && hoverPass;
  console.log("\n=================================");
  console.log(`OVERALL FACTS VERIFICATION: ${allPassed ? '100% PASS' : 'FAILED'}`);
  console.log("=================================\n");

  await browser.close();
  if (!allPassed) {
    process.exit(1);
  }
}

verifyFacts().catch((err) => {
  console.error("Verification failed:", err);
  process.exit(1);
});
