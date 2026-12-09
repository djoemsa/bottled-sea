import { createRequire } from "module";
const require = createRequire(import.meta.url);
const { chromium } = require("C:/Users/LENOVO/AppData/Roaming/npm/node_modules/@playwright/mcp/node_modules/playwright");
import path from "path";

async function verifyFeatures() {
  console.log("=== VERIFYING FEATURES PREVIEW STANDALONE ===");
  const browser = await chromium.launch({
    headless: true,
    executablePath: "C:/Users/LENOVO/AppData/Local/ms-playwright/chromium-1248/chrome-win64/chrome.exe"
  });

  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const previewPath = "file:///" + path.resolve("library/neiden/features/preview.html").replace(/\\/g, "/");
  console.log(`Navigating to ${previewPath}...`);

  await page.goto(previewPath, { waitUntil: "domcontentloaded" });
  await page.waitForTimeout(1000);

  // 1. Accordion Item Hover & Click in Card 1
  console.log("1. Checking Card 1 Accordion Hover & Click Gestures...");
  const item1 = page.locator('.c-1qxm42o-container');
  await item1.scrollIntoViewIfNeeded();
  await item1.hover();
  await page.waitForTimeout(300);

  const dot1ColorHover = await page.evaluate(() => {
    const dot = document.querySelector('.c-1qxm42o-container .c-1dubgc4');
    return dot ? window.getComputedStyle(dot).backgroundColor : null;
  });
  console.log("Item 1 Dot Background on Hover:", dot1ColorHover);
  const hoverPass = dot1ColorHover && (dot1ColorHover.includes('240, 43, 66') || dot1ColorHover.includes('rgb(240, 43, 66)'));
  console.log(`Accordion Hover Gesture: ${hoverPass ? 'PASS' : 'FAIL'}`);

  // Click Item 3 to activate
  const item3 = page.locator('.c-1mayh1q-container');
  await item3.click();
  await page.waitForTimeout(300);

  const item3Active = await page.evaluate(() => {
    const item = document.querySelector('.c-1mayh1q-container');
    const dot = item ? item.querySelector('.c-1dubgc4') : null;
    const tooltip = item ? item.querySelector('.c-717ya1') : null;
    return {
      isActiveClass: item ? item.classList.contains('is-active') : false,
      dotColor: dot ? window.getComputedStyle(dot).backgroundColor : null,
      tooltipPresent: !!tooltip && tooltip.style.display !== 'none'
    };
  });
  console.log("Item 3 Click State:", item3Active);
  const clickPass = item3Active.isActiveClass && item3Active.tooltipPresent;
  console.log(`Accordion Click Toggle: ${clickPass ? 'PASS' : 'FAIL'}`);

  // 2. Card 2 Infinite Ticker Marquee Velocity
  console.log("2. Checking Card 2 Infinite Ticker Marquee Animation...");
  const initialMarqueeTransform = await page.evaluate(() => {
    const ul = document.querySelector('.c-1289wu8-container .c-marquee-active');
    return ul ? ul.style.transform : null;
  });
  console.log("Initial Marquee Transform:", initialMarqueeTransform);

  await page.waitForTimeout(600);
  const laterMarqueeTransform = await page.evaluate(() => {
    const ul = document.querySelector('.c-1289wu8-container .c-marquee-active');
    return ul ? ul.style.transform : null;
  });
  console.log("Later Marquee Transform:", laterMarqueeTransform);

  const marqueePass = !!initialMarqueeTransform && !!laterMarqueeTransform && initialMarqueeTransform !== laterMarqueeTransform;
  console.log(`Ticker Marquee Motion: ${marqueePass ? 'PASS' : 'FAIL'}`);

  // 3. Card 2 Radar Pulse Dot
  console.log("3. Checking Card 2 Pulsing Green Radar Dot...");
  const radarPulse = await page.evaluate(() => {
    const ring = document.querySelector('.c-1ggnq5p-container .neiden-radar-animated-ring');
    if (!ring) return null;
    const cs = window.getComputedStyle(ring);
    return {
      animationName: cs.animationName,
      color: cs.backgroundColor
    };
  });
  console.log("Radar Pulse Ring Properties:", radarPulse);
  const radarPass = radarPulse && radarPulse.animationName && radarPulse.animationName.includes('neidenRadarPulse');
  console.log(`Radar Pulse Animation: ${radarPass ? 'PASS' : 'FAIL'}`);

  // 4. Card 5 Odometer Rolling Digits (+68%)
  console.log("4. Checking Card 5 Odometer Rolling Digits Counter (+68%)...");
  const card5 = page.locator('.c-z4fpur-container');
  await card5.scrollIntoViewIfNeeded();
  await page.waitForTimeout(1600); // Wait for 1.5s rollout

  const odometerTransforms = await page.evaluate(() => {
    const container = document.querySelector('.c-z4fpur-container .c-19ozna5-container');
    if (!container) return null;
    const strips = Array.from(container.querySelectorAll('div[style*="transform: translateY"]'));
    return strips.map(s => s.style.transform);
  });
  console.log("Odometer Transforms after in-view:", odometerTransforms);

  const odometerPass = odometerTransforms && odometerTransforms.some(t => t.includes('-504px')) && odometerTransforms.some(t => t.includes('-672px'));
  console.log(`Odometer Roll to 68%: ${odometerPass ? 'PASS' : 'FAIL'}`);

  // 5. Card 6 Animated Chevrons
  console.log("5. Checking Card 6 Animated Chevrons...");
  const chevronPass = await page.evaluate(() => {
    const card6 = document.querySelector('.c-1kq08jz-container');
    const svgs = card6 ? card6.querySelectorAll('.c-1uiydz4 svg, .c-g6fyk2, .c-ijtzbq, .c-35fevn, .c-17ig0lk') : [];
    return svgs.length >= 3;
  });
  console.log(`Chevrons Parity: ${chevronPass ? 'PASS' : 'FAIL'}`);

  const allPassed = hoverPass && clickPass && marqueePass && radarPass && odometerPass && chevronPass;
  console.log("\n=================================");
  console.log(`OVERALL VERIFICATION: ${allPassed ? '100% PASS' : 'FAILED'}`);
  console.log("=================================\n");

  await browser.close();
  if (!allPassed) {
    process.exit(1);
  }
}

verifyFeatures().catch((err) => {
  console.error("Verification failed:", err);
  process.exit(1);
});
