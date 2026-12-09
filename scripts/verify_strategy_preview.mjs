import { createRequire } from "module";
const require = createRequire(import.meta.url);
const { chromium } = require("C:/Users/LENOVO/AppData/Roaming/npm/node_modules/@playwright/mcp/node_modules/playwright");
import path from "path";

async function verifyStrategy() {
  console.log("=== VERIFYING STRATEGY PREVIEW STANDALONE ===");
  const browser = await chromium.launch({
    headless: true,
    executablePath: "C:/Users/LENOVO/AppData/Local/ms-playwright/chromium-1248/chrome-win64/chrome.exe"
  });

  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const previewPath = "file:///" + path.resolve("library/neiden/strategy/preview.html").replace(/\\/g, "/");
  console.log(`Navigating to ${previewPath}...`);

  await page.goto(previewPath, { waitUntil: "domcontentloaded" });
  await page.waitForTimeout(1000);

  // 1. Initial State (Step 1 - Discovery)
  console.log("1. Checking Step 1 (Top-Left 0,0)...");
  const step1State = await page.evaluate(() => {
    const pill = document.querySelector('.c-1p15bx4');
    const f1Heading = document.querySelector('.c-z6f24t h4');
    return {
      pillTransform: pill ? pill.style.transform : null,
      headingColor: f1Heading ? window.getComputedStyle(f1Heading).color : null
    };
  });
  console.log("Step 1 State:", step1State);
  const step1Pass = step1State.pillTransform.includes("0%") && step1State.headingColor.includes("255, 255, 255");
  console.log(`Step 1 Active: ${step1Pass ? 'PASS' : 'FAIL'}`);

  // 2. Scroll to Step 2 (STRATEGY)
  console.log("2. Scrolling to Step 2 (Top-Right 100%, 0)...");
  await page.evaluate(() => {
    window.scrollTo({ top: 800, behavior: "instant" });
    window.dispatchEvent(new Event("scroll"));
  });
  await page.waitForTimeout(600);

  const step2State = await page.evaluate(() => {
    const pill = document.querySelector('.c-1p15bx4');
    const f2Heading = document.querySelector('.c-1y53hix h4');
    return {
      pillTransform: pill ? pill.style.transform : null,
      headingColor: f2Heading ? window.getComputedStyle(f2Heading).color : null
    };
  });
  console.log("Step 2 State:", step2State);
  const step2Pass = step2State.pillTransform.includes("100%") && step2State.headingColor.includes("255, 255, 255");
  console.log(`Step 2 Active: ${step2Pass ? 'PASS' : 'FAIL'}`);

  // 3. Scroll to Step 3 (CREATING)
  console.log("3. Scrolling to Step 3 (Bottom-Right 100%, 100%)...");
  await page.evaluate(() => {
    window.scrollTo({ top: 1200, behavior: "instant" });
    window.dispatchEvent(new Event("scroll"));
  });
  await page.waitForTimeout(600);

  const step3State = await page.evaluate(() => {
    const pill = document.querySelector('.c-1p15bx4');
    const f3Heading = document.querySelector('.c-14p3y8y h4');
    return {
      pillTransform: pill ? pill.style.transform : null,
      headingColor: f3Heading ? window.getComputedStyle(f3Heading).color : null
    };
  });
  console.log("Step 3 State:", step3State);
  const step3Pass = step3State.pillTransform.includes("100%, 100%") && step3State.headingColor.includes("255, 255, 255");
  console.log(`Step 3 Active: ${step3Pass ? 'PASS' : 'FAIL'}`);

  // 4. Scroll to Step 4 (GROWTH)
  console.log("4. Scrolling to Step 4 (Bottom-Left 0%, 100%)...");
  await page.evaluate(() => {
    window.scrollTo({ top: 1800, behavior: "instant" });
    window.dispatchEvent(new Event("scroll"));
  });
  await page.waitForTimeout(600);

  const step4State = await page.evaluate(() => {
    const pill = document.querySelector('.c-1p15bx4');
    const f4Heading = document.querySelector('.c-z7l9lz h4');
    return {
      pillTransform: pill ? pill.style.transform : null,
      headingColor: f4Heading ? window.getComputedStyle(f4Heading).color : null
    };
  });
  console.log("Step 4 State:", step4State);
  const step4Pass = step4State.pillTransform.includes("0%, 100%") && step4State.headingColor.includes("255, 255, 255");
  console.log(`Step 4 Active: ${step4Pass ? 'PASS' : 'FAIL'}`);

  // 5. Quote Parallax
  console.log("5. Checking Quote Symbol Parallax...");
  const quoteParallax = await page.evaluate(() => {
    const q = document.querySelector('.c-1ppb0cg');
    return q ? q.style.transform : null;
  });
  console.log(`Quote Parallax Transform: ${quoteParallax}`);
  const parallaxPass = !!quoteParallax && quoteParallax !== "none";
  console.log(`Quote Parallax: ${parallaxPass ? 'PASS' : 'FAIL'}`);

  // 6. In-View Avatar
  console.log("6. Checking Avatar Appearance...");
  const avatarVisible = await page.evaluate(() => {
    const av = document.querySelector('.c-1czv50o-container');
    return av ? window.getComputedStyle(av).opacity : null;
  });
  console.log(`Avatar Opacity: ${avatarVisible}`);
  const avatarPass = parseFloat(avatarVisible) >= 0.9;
  console.log(`Avatar Visible: ${avatarPass ? 'PASS' : 'FAIL'}`);

  await browser.close();

  if (step1Pass && step2Pass && step3Pass && step4Pass && parallaxPass && avatarPass) {
    console.log("\n>>> ALL STRATEGY PARITY ASSERTIONS PASSED! <<<");
  } else {
    console.error("\n>>> STRATEGY PARITY ASSERTIONS FAILED! <<<");
    process.exit(1);
  }
}

verifyStrategy().catch(err => {
  console.error("Verification error:", err);
  process.exit(1);
});
