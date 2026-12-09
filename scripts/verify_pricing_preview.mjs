import { createRequire } from "module";
const require = createRequire(import.meta.url);
const { chromium } = require("C:/Users/LENOVO/AppData/Roaming/npm/node_modules/@playwright/mcp/node_modules/playwright");
import path from "path";

async function verifyPricing() {
  console.log("=== VERIFYING PRICING PREVIEW STANDALONE ===");
  const browser = await chromium.launch({
    headless: true,
    executablePath: "C:/Users/LENOVO/AppData/Local/ms-playwright/chromium-1248/chrome-win64/chrome.exe"
  });

  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const previewPath = "file:///" + path.resolve("library/neiden/pricing/preview.html").replace(/\\/g, "/");
  console.log(`Navigating to ${previewPath}...`);

  await page.goto(previewPath, { waitUntil: "domcontentloaded" });
  await page.waitForTimeout(1000);

  // 1. Billing Toggle (Monthly / Annual)
  console.log("1. Checking Billing Cycle Toggle Switch...");
  const initialKnobTransform = await page.evaluate(() => {
    const knob = document.querySelector('.c-r8pzg5');
    return knob ? knob.style.transform : null;
  });
  console.log("Initial Knob Transform (Annual):", initialKnobTransform);

  // Click Monthly
  const monthlyLabel = page.locator('.c-1ojjhmx');
  await monthlyLabel.click();
  await page.waitForTimeout(400);

  const monthlyKnobTransform = await page.evaluate(() => {
    const knob = document.querySelector('.c-r8pzg5');
    return knob ? knob.style.transform : null;
  });
  console.log("Monthly Knob Transform:", monthlyKnobTransform);

  const toggleToMonthlyPass = monthlyKnobTransform === 'translateX(0px)';
  console.log(`Toggle to Monthly: ${toggleToMonthlyPass ? 'PASS' : 'FAIL'}`);

  // Check Monthly Odometer Targets (-180px for $3,500)
  const monthlyThousandsTransform = await page.evaluate(() => {
    const container = document.querySelector('.c-tez2nv-container');
    if (!container) return null;
    const strip = container.querySelector('div[style*="will-change: transform"]');
    return strip ? strip.style.transform : null;
  });
  console.log("Plan 1 Thousands Transform (Monthly $3,500):", monthlyThousandsTransform);
  const monthlyOdometerPass = monthlyThousandsTransform && monthlyThousandsTransform.includes('-180px');
  console.log(`Monthly Odometer Roll to $3,500: ${monthlyOdometerPass ? 'PASS' : 'FAIL'}`);

  // Click Annual
  const annualLabel = page.locator('.c-kelna1');
  await annualLabel.click();
  await page.waitForTimeout(400);

  const annualKnobTransform = await page.evaluate(() => {
    const knob = document.querySelector('.c-r8pzg5');
    return knob ? knob.style.transform : null;
  });
  console.log("Annual Knob Transform:", annualKnobTransform);

  const toggleToAnnualPass = annualKnobTransform === 'translateX(20px)';
  console.log(`Toggle to Annual: ${toggleToAnnualPass ? 'PASS' : 'FAIL'}`);

  // Check Annual Odometer Targets (-120px for $2,500)
  const annualThousandsTransform = await page.evaluate(() => {
    const container = document.querySelector('.c-tez2nv-container');
    if (!container) return null;
    const strip = container.querySelector('div[style*="will-change: transform"]');
    return strip ? strip.style.transform : null;
  });
  console.log("Plan 1 Thousands Transform (Annual $2,500):", annualThousandsTransform);
  const annualOdometerPass = annualThousandsTransform && annualThousandsTransform.includes('-120px');
  console.log(`Annual Odometer Roll to $2,500: ${annualOdometerPass ? 'PASS' : 'FAIL'}`);

  // 2. CTA Button Hover Gestures (Brand Red #ef2b42, -180deg Arrow, Text Roll)
  console.log("2. Checking Pricing CTA Button Hover Gestures...");
  const firstButton = page.locator('.c-iUlh2').first();
  await firstButton.scrollIntoViewIfNeeded();
  await firstButton.hover();
  await page.waitForTimeout(300);

  const buttonHoverState = await page.evaluate(() => {
    const btn = document.querySelector('.c-iUlh2');
    if (!btn) return null;
    const link = btn.querySelector('.c-1g5vs1s') || btn;
    const arrow = btn.querySelector('.c-6idv9f');
    const csLink = window.getComputedStyle(link);
    const csArrow = arrow ? window.getComputedStyle(arrow) : null;
    return {
      bgColor: csLink.backgroundColor,
      arrowTransform: csArrow ? csArrow.transform : null
    };
  });
  console.log("Button Hover State:", buttonHoverState);
  const buttonPass = buttonHoverState && buttonHoverState.bgColor.includes('240, 43, 66') && buttonHoverState.arrowTransform && buttonHoverState.arrowTransform !== 'none';
  console.log(`CTA Button Hover (Brand Red & Arrow Rotation): ${buttonPass ? 'PASS' : 'FAIL'}`);

  // 3. Feature Rows Hover Gesture (Brand Red Dot)
  console.log("3. Checking Feature Accordion Rows...");
  const firstRow = page.locator('.c-501tfi').first();
  await firstRow.scrollIntoViewIfNeeded();
  await firstRow.hover();
  await page.waitForTimeout(300);

  const rowDotColor = await page.evaluate(() => {
    const dot = document.querySelector('.c-501tfi .c-1dubgc4');
    return dot ? window.getComputedStyle(dot).backgroundColor : null;
  });
  console.log("Feature Row Dot on Hover:", rowDotColor);
  const rowPass = rowDotColor && rowDotColor.includes('240, 43, 66');
  console.log(`Feature Row Dot Hover: ${rowPass ? 'PASS' : 'FAIL'}`);

  const allPassed = toggleToMonthlyPass && monthlyOdometerPass && toggleToAnnualPass && annualOdometerPass && buttonPass && rowPass;
  console.log("\n=================================");
  console.log(`OVERALL PRICING VERIFICATION: ${allPassed ? '100% PASS' : 'FAILED'}`);
  console.log("=================================\n");

  await browser.close();
  if (!allPassed) {
    process.exit(1);
  }
}

verifyPricing().catch((err) => {
  console.error("Verification failed:", err);
  process.exit(1);
});
