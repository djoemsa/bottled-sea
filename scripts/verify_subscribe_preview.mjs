import { createRequire } from "module";
const require = createRequire(import.meta.url);
const { chromium } = require("C:/Users/LENOVO/AppData/Roaming/npm/node_modules/@playwright/mcp/node_modules/playwright");
import path from "path";

async function verifySubscribe() {
  console.log("=== VERIFYING SUBSCRIBE PREVIEW STANDALONE ===");
  const browser = await chromium.launch({
    headless: true,
    executablePath: "C:/Users/LENOVO/AppData/Local/ms-playwright/chromium-1248/chrome-win64/chrome.exe"
  });

  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const previewPath = "file:///" + path.resolve("library/neiden/subscribe/preview.html").replace(/\\/g, "/");
  console.log(`Navigating to ${previewPath}...`);

  await page.goto(previewPath, { waitUntil: "domcontentloaded" });
  await page.waitForTimeout(1000);

  // 1. Initial State of Submit Button
  console.log("1. Checking Initial Submit Button State...");
  const initialButton = await page.evaluate(() => {
    const btn = document.querySelector('.c-1yzd089-container button') || document.querySelector('.c-SNLhH');
    const arrow = btn ? btn.querySelector('.c-1u6eyv-container') : null;
    return btn ? {
      bgColor: window.getComputedStyle(btn).backgroundColor,
      arrowTransform: arrow ? arrow.style.transform : ''
    } : null;
  });
  console.log("Initial Button State:", initialButton);

  const initialPass = initialButton &&
    (initialButton.bgColor.includes('0, 0, 0') || initialButton.bgColor.includes('rgba(0, 0, 0, 0)')) &&
    (!initialButton.arrowTransform || initialButton.arrowTransform.includes('none') || initialButton.arrowTransform.includes('0deg'));
  console.log(`Initial Button State: ${initialPass ? 'PASS' : 'FAIL'}`);

  // 2. Submit Button Hover Interaction
  console.log("2. Hovering over Submit Button...");
  await page.hover('.c-1yzd089-container button');
  await page.waitForTimeout(400);

  const hoveredButton = await page.evaluate(() => {
    const btn = document.querySelector('.c-1yzd089-container button') || document.querySelector('.c-SNLhH');
    const arrow = btn ? btn.querySelector('.c-1u6eyv-container') : null;
    return btn ? {
      bgColor: window.getComputedStyle(btn).backgroundColor,
      arrowTransform: arrow ? arrow.style.transform : ''
    } : null;
  });
  console.log("Hovered Button State:", hoveredButton);

  const hoverBtnPass = hoveredButton &&
    (hoveredButton.bgColor.includes('240, 43, 66') || hoveredButton.bgColor.includes('ef2b42')) &&
    hoveredButton.arrowTransform.includes('45deg');
  console.log(`Submit Button Hover Interaction: ${hoverBtnPass ? 'PASS' : 'FAIL'}`);

  // 3. Input Field Focus State
  console.log("3. Checking Input Field Focus State...");
  await page.focus('.c-1prtzvn input');
  await page.waitForTimeout(350);

  const focusState = await page.evaluate(() => {
    const wrapper = document.querySelector('.c-1prtzvn');
    return wrapper ? {
      border: window.getComputedStyle(wrapper).border,
      boxShadow: window.getComputedStyle(wrapper).boxShadow
    } : null;
  });
  console.log("Input Focus State:", focusState);

  const focusPass = focusState &&
    (focusState.border.includes('240, 43, 66') || focusState.boxShadow.includes('240, 43, 66') || focusState.border.includes('rgb(240, 43, 66)'));
  console.log(`Input Focus Interaction: ${focusPass ? 'PASS' : 'FAIL'}`);

  const allPassed = initialPass && hoverBtnPass && focusPass;
  console.log("\n=================================");
  console.log(`OVERALL SUBSCRIBE VERIFICATION: ${allPassed ? '100% PASS' : 'FAILED'}`);
  console.log("=================================\n");

  await browser.close();
  if (!allPassed) {
    process.exit(1);
  }
}

verifySubscribe().catch((err) => {
  console.error("Verification failed:", err);
  process.exit(1);
});
