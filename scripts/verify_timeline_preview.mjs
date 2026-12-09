import { createRequire } from "module";
const require = createRequire(import.meta.url);
const { chromium } = require("C:/Users/LENOVO/AppData/Roaming/npm/node_modules/@playwright/mcp/node_modules/playwright");
import path from "path";

async function verifyTimeline() {
  console.log("=== VERIFYING TIMELINE PREVIEW STANDALONE ===");
  const browser = await chromium.launch({
    headless: true,
    executablePath: "C:/Users/LENOVO/AppData/Local/ms-playwright/chromium-1248/chrome-win64/chrome.exe"
  });

  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const previewPath = "file:///" + path.resolve("library/neiden/timeline/preview.html").replace(/\\/g, "/");
  console.log(`Navigating to ${previewPath}...`);

  await page.goto(previewPath, { waitUntil: "domcontentloaded" });
  await page.waitForTimeout(600);

  // 1. Initial active step (Step 0)
  console.log("1. Checking Initial Step 0 Active State & Cross-Fade Image...");
  const initialStepState = await page.evaluate(() => {
    const step0 = document.querySelector('.c-tmtepy-container');
    const img0 = document.querySelector('.c-1mlhdsq');
    const img1 = document.querySelector('.c-468eo9');
    const progressLine = document.querySelector('.c-8x6l7t');
    return {
      step0Active: step0 ? step0.classList.contains('is-active') : false,
      img0Opacity: img0 ? window.getComputedStyle(img0).opacity : null,
      img1Opacity: img1 ? window.getComputedStyle(img1).opacity : null,
      progressTransform: progressLine ? progressLine.style.transform : null
    };
  });
  console.log("Initial Step State:", initialStepState);
  const step0Pass = initialStepState.step0Active && parseFloat(initialStepState.img0Opacity) >= 0.99 && parseFloat(initialStepState.img1Opacity) < 0.05;
  console.log(`Initial Step 0 Active (Image 0 Opacity 1): ${step0Pass ? 'PASS' : 'FAIL'}`);

  // 2. Hover / Activate Step 1
  console.log("2. Hovering Step 1 (.c-120atwu-container)...");
  const step1 = page.locator('.c-120atwu-container');
  await step1.hover();
  await page.waitForTimeout(700);

  const step1State = await page.evaluate(() => {
    const step1 = document.querySelector('.c-120atwu-container');
    const img0 = document.querySelector('.c-1mlhdsq');
    const img1 = document.querySelector('.c-468eo9');
    const progressLine = document.querySelector('.c-8x6l7t');
    return {
      step1Active: step1 ? step1.classList.contains('is-active') : false,
      img0Opacity: img0 ? window.getComputedStyle(img0).opacity : null,
      img1Opacity: img1 ? window.getComputedStyle(img1).opacity : null,
      progressTransform: progressLine ? progressLine.style.transform : null
    };
  });
  console.log("Step 1 State:", step1State);
  const step1Pass = step1State.step1Active && step1State.img1Opacity === '1' && step1State.img0Opacity === '0' && step1State.progressTransform && step1State.progressTransform.includes('220');
  console.log(`Step 1 Activation & Image 1 Cross-Fade: ${step1Pass ? 'PASS' : 'FAIL'}`);

  // 3. Hover / Activate Step 3
  console.log("3. Hovering Step 3 (.c-28mzk4-container)...");
  const step3 = page.locator('.c-28mzk4-container');
  await step3.hover();
  await page.waitForTimeout(700);

  const step3State = await page.evaluate(() => {
    const step3 = document.querySelector('.c-28mzk4-container');
    const img3 = document.querySelector('.c-53rcj5');
    const progressLine = document.querySelector('.c-8x6l7t');
    return {
      step3Active: step3 ? step3.classList.contains('is-active') : false,
      img3Opacity: img3 ? window.getComputedStyle(img3).opacity : null,
      progressTransform: progressLine ? progressLine.style.transform : null
    };
  });
  console.log("Step 3 State:", step3State);
  const step3Pass = step3State.step3Active && step3State.img3Opacity === '1' && step3State.progressTransform && step3State.progressTransform.includes('680');
  console.log(`Step 3 Activation & Image 3 Cross-Fade: ${step3Pass ? 'PASS' : 'FAIL'}`);

  const allPassed = step0Pass && step1Pass && step3Pass;
  console.log("\n=================================");
  console.log(`OVERALL TIMELINE VERIFICATION: ${allPassed ? '100% PASS' : 'FAILED'}`);
  console.log("=================================\n");

  await browser.close();
  if (!allPassed) {
    process.exit(1);
  }
}

verifyTimeline().catch((err) => {
  console.error("Verification failed:", err);
  process.exit(1);
});
