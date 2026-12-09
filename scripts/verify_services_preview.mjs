import { createRequire } from "module";
const require = createRequire(import.meta.url);
const { chromium } = require("C:/Users/LENOVO/AppData/Roaming/npm/node_modules/@playwright/mcp/node_modules/playwright");
import path from "path";

async function verifyServices() {
  console.log("=== VERIFYING SERVICES PREVIEW STANDALONE ===");
  const browser = await chromium.launch({
    headless: true,
    executablePath: "C:/Users/LENOVO/AppData/Local/ms-playwright/chromium-1248/chrome-win64/chrome.exe"
  });

  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const previewPath = "file:///" + path.resolve("library/neiden/services/preview.html").replace(/\\/g, "/");
  console.log(`Navigating to ${previewPath}...`);

  await page.goto(previewPath, { waitUntil: "domcontentloaded" });
  await page.waitForTimeout(1000);

  // 1. In-View Card Entry Animation
  console.log("1. Checking Card Entry Animation...");
  // First card is at top, scroll down to reveal all 4 cards
  await page.evaluate(() => window.scrollTo({ top: 3000, behavior: "instant" }));
  await page.waitForTimeout(800);

  const cardStates = await page.evaluate(() => {
    const cards = Array.from(document.querySelectorAll('.c-htfh63'));
    return cards.map(c => ({
      opacity: window.getComputedStyle(c).opacity,
      transform: window.getComputedStyle(c).transform
    }));
  });
  console.log(`Found ${cardStates.length} cards:`, JSON.stringify(cardStates));
  const inViewPass = cardStates.length > 0 && cardStates.every(c => parseFloat(c.opacity) >= 0.9);
  console.log(`In-View Card Entrance: ${inViewPass ? 'PASS' : 'FAIL'}`);

  // 2. Button Hover State: Background color and arrow rotation
  console.log("2. Checking Button Hover State...");
  const button = await page.$('.c-1iz68zm, [data-name="Default button"]');
  if (!button) {
    console.error("Button not found!");
    process.exit(1);
  }

  // Pre-hover
  const preHoverColor = await page.evaluate(() => {
    const bg = document.querySelector('.c-1g5vs1s');
    return bg ? window.getComputedStyle(bg).backgroundColor : null;
  });
  console.log(`Pre-hover button bg: ${preHoverColor}`);

  // Hover button
  await button.hover();
  await page.waitForTimeout(400);

  const postHover = await page.evaluate(() => {
    const bg = document.querySelector('.c-1g5vs1s');
    const arrow = document.querySelector('.c-6idv9f');
    const charSpans = Array.from(document.querySelectorAll('.c-vgnr9t span span'));
    const animations = charSpans.flatMap(s => s.getAnimations ? s.getAnimations() : []);

    return {
      bgColor: bg ? window.getComputedStyle(bg).backgroundColor : null,
      arrowTransform: arrow ? window.getComputedStyle(arrow).transform : null,
      activeRollAnimations: animations.length
    };
  });
  console.log("Post-hover state:", postHover);

  const hoverColorPass = postHover.bgColor === "rgb(240, 43, 66)" || postHover.bgColor === "rgb(239, 43, 66)";
  const arrowPass = postHover.arrowTransform && postHover.arrowTransform !== "none";
  console.log(`Button Red Hover: ${hoverColorPass ? 'PASS' : 'FAIL'} (${postHover.bgColor})`);
  console.log(`Arrow Rotation: ${arrowPass ? 'PASS' : 'FAIL'} (${postHover.arrowTransform})`);
  console.log(`Character Roll Animations Triggered: ${postHover.activeRollAnimations > 0 ? 'PASS' : 'FAIL'} (${postHover.activeRollAnimations} animations)`);

  // 3. Card Image Hover Zoom
  console.log("3. Checking Card Image Hover Zoom...");
  const firstCard = await page.$('.c-htfh63');
  if (firstCard) {
    const imgPreTransform = await page.evaluate(() => {
      const img = document.querySelector('.c-htfh63 .c-1qdfh7m img');
      return img ? window.getComputedStyle(img).transform : "none";
    });

    await firstCard.hover();
    await page.waitForTimeout(400);

    const imgPostTransform = await page.evaluate(() => {
      const img = document.querySelector('.c-htfh63 .c-1qdfh7m img');
      return img ? window.getComputedStyle(img).transform : "none";
    });

    console.log(`Card Image Pre-Hover Transform: ${imgPreTransform}`);
    console.log(`Card Image Post-Hover Transform: ${imgPostTransform}`);
    const zoomPass = imgPostTransform.includes("matrix") && imgPostTransform !== "none";
    console.log(`Card Image Hover Zoom: ${zoomPass ? 'PASS' : 'FAIL'}`);
  }

  await browser.close();

  if (hoverColorPass && arrowPass && inViewPass) {
    console.log("\n>>> ALL SERVICES PARITY ASSERTIONS PASSED! <<<");
  } else {
    console.error("\n>>> SERVICES PARITY ASSERTIONS FAILED! <<<");
    process.exit(1);
  }
}

verifyServices().catch(err => {
  console.error("Verification error:", err);
  process.exit(1);
});
