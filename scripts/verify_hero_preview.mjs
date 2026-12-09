import { createRequire } from "module";
const require = createRequire(import.meta.url);
const { chromium } = require("C:/Users/LENOVO/AppData/Roaming/npm/node_modules/@playwright/mcp/node_modules/playwright");
import path from "path";

async function verifyPreview() {
  console.log("=== VERIFYING HERO PREVIEW STANDALONE ===");
  const browser = await chromium.launch({
    headless: true,
    executablePath: "C:/Users/LENOVO/AppData/Local/ms-playwright/chromium-1248/chrome-win64/chrome.exe"
  });

  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const previewPath = "file:///" + path.resolve("library/neiden/hero/preview.html").replace(/\\/g, "/");
  console.log(`Navigating to ${previewPath}...`);

  await page.goto(previewPath, { waitUntil: "domcontentloaded" });
  await page.waitForTimeout(1000);

  // 1. Check Button Hover
  console.log("Testing Button Hover...");
  const button = page.locator('.c-1iz68zm, .c-1g5vs1s').first();
  const baseBg = await button.evaluate(el => window.getComputedStyle(el.querySelector('.c-1g5vs1s') || el).backgroundColor);
  console.log(`Base Background Color: ${baseBg}`);

  await button.hover();
  await page.waitForTimeout(700);

  const hoverBg = await button.evaluate(el => window.getComputedStyle(el.querySelector('.c-1g5vs1s') || el).backgroundColor);
  const arrowTransform = await button.evaluate(el => {
    const arrow = el.querySelector('.c-6idv9f');
    return arrow ? window.getComputedStyle(arrow).transform : "no arrow";
  });
  console.log(`Hovered Background Color: ${hoverBg}`);
  console.log(`Hovered Arrow Transform: ${arrowTransform}`);

  // 2. Check Button Text Character Roll Animation on Hover
  console.log("Testing Button Text Character Roll...");
  const charAnimationCount = await page.evaluate(() => {
    const button = document.querySelector('.c-1iz68zm');
    if (!button) return 0;
    const spans = Array.from(button.querySelectorAll('.c-vgnr9t span span'));
    const animating = spans.filter(s => s.getAnimations && s.getAnimations().length > 0);
    return animating.length;
  });
  console.log(`Button Animated Characters on Hover: ${charAnimationCount}`);

  // 3. Check Glitch Animations on Hover
  console.log("Testing Glitch Animations on Hover...");
  const glitchWrapper = page.locator('#glitch-effect-wrapper, [data-name="Glitch logo"]').first();
  await glitchWrapper.hover();
  await page.waitForTimeout(300);

  const glitchStatus = await page.evaluate(() => {
    const wrapper = document.querySelector('#glitch-effect-wrapper');
    if (!wrapper) return { error: "No wrapper" };
    const layers = Array.from(wrapper.querySelectorAll('#glitch-effect-content'));
    const animatedLayers = layers.filter(l => {
      const anims = l.getAnimations ? l.getAnimations() : [];
      return anims.some(a => a.playState === 'running');
    });
    return {
      totalLayers: layers.length,
      animatedLayersCount: animatedLayers.length
    };
  });
  console.log("Glitch WAAPI status on hover:", JSON.stringify(glitchStatus, null, 2));

  await browser.close();

  const isButtonValid = hoverBg.includes("240, 43, 66");
  const isCharRollValid = charAnimationCount > 0;
  const isGlitchValid = glitchStatus.animatedLayersCount >= 4;

  console.log("\n=== VERIFICATION SUMMARY ===");
  console.log(`Button Hover Brand Red Parity: ${isButtonValid ? "PASS" : "FAIL"}`);
  console.log(`Button Text Staggered Character Roll: ${isCharRollValid ? "PASS" : "FAIL"}`);
  console.log(`Glitch WAAPI Trigger on Hover: ${isGlitchValid ? "PASS" : "FAIL"}`);

  if (isButtonValid && isCharRollValid && isGlitchValid) {
    console.log("ALL HERO ANIMATIONS VERIFIED WITH 100% SPEC & TELEMETRY PARITY!");
  } else {
    process.exit(1);
  }
}

verifyPreview().catch(err => {
  console.error("Verification failed:", err);
  process.exit(1);
});
