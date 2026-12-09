import { createRequire } from "module";
const require = createRequire(import.meta.url);
const { chromium } = require("C:/Users/LENOVO/AppData/Roaming/npm/node_modules/@playwright/mcp/node_modules/playwright");
import path from "path";

async function verifyQuote() {
  console.log("=== VERIFYING QUOTE PREVIEW STANDALONE ===");
  const browser = await chromium.launch({
    headless: true,
    executablePath: "C:/Users/LENOVO/AppData/Local/ms-playwright/chromium-1248/chrome-win64/chrome.exe"
  });

  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const previewPath = "file:///" + path.resolve("library/neiden/quote/preview.html").replace(/\\/g, "/");
  console.log(`Navigating to ${previewPath}...`);

  await page.goto(previewPath, { waitUntil: "domcontentloaded" });
  // Wait for 500ms startDelay + 60ms * 8 chars + 600ms transition to finish (~1600ms)
  await page.waitForTimeout(2000);

  // 1. Signature Character Unblur
  console.log("1. Checking Astrid Signature Character Unblur...");
  const signatureState = await page.evaluate(() => {
    const chars = document.querySelectorAll('.c-10bkaww p > span > span');
    if (!chars.length) return null;
    return Array.from(chars).map(c => ({
      text: c.textContent,
      opacity: window.getComputedStyle(c).opacity,
      filter: window.getComputedStyle(c).filter,
      transform: c.style.transform
    }));
  });
  console.log("Signature Chars State:", signatureState);
  const firstChar = signatureState && signatureState[0];
  const signaturePass = firstChar &&
    parseFloat(firstChar.opacity) >= 0.99 &&
    firstChar.filter.includes('blur(0px)') &&
    firstChar.transform.includes('scale(1)');
  console.log(`Signature Character Unblur: ${signaturePass ? 'PASS' : 'FAIL'}`);

  // 2. Statement Text Scroll Reveal
  console.log("2. Checking Statement Text Character Illumination...");
  const revealedCount = await page.evaluate(() => {
    const chars = document.querySelectorAll('.c-g9vvfp-container section span[style*="color"]');
    let whiteCount = 0;
    chars.forEach(c => {
      const color = window.getComputedStyle(c).color;
      if (color.includes('255, 255, 255') && !color.includes('0.1')) {
        whiteCount++;
      }
    });
    return {
      total: chars.length,
      whiteCount
    };
  });
  console.log("Statement Characters Revealed:", revealedCount);
  const textRevealPass = revealedCount.whiteCount > 0;
  console.log(`Statement Text Reveal: ${textRevealPass ? 'PASS' : 'FAIL'}`);

  // 3. Person Block Entrance
  console.log("3. Checking Person Block Slide Up...");
  const personState = await page.evaluate(() => {
    const person = document.querySelector('.c-8d5bho');
    return person ? {
      opacity: window.getComputedStyle(person).opacity,
      transform: person.style.transform
    } : null;
  });
  console.log("Person State:", personState);
  const personPass = personState &&
    parseFloat(personState.opacity) >= 0.99 &&
    personState.transform === 'translateY(0px)';
  console.log(`Person Block Entrance: ${personPass ? 'PASS' : 'FAIL'}`);

  const allPassed = signaturePass && textRevealPass && personPass;
  console.log("\n=================================");
  console.log(`OVERALL QUOTE VERIFICATION: ${allPassed ? '100% PASS' : 'FAILED'}`);
  console.log("=================================\n");

  await browser.close();
  if (!allPassed) {
    process.exit(1);
  }
}

verifyQuote().catch((err) => {
  console.error("Verification failed:", err);
  process.exit(1);
});
