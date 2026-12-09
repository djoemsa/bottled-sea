import { createRequire } from "module";
const require = createRequire(import.meta.url);
const { chromium } = require("C:/Users/LENOVO/AppData/Roaming/npm/node_modules/@playwright/mcp/node_modules/playwright");
import path from "path";

async function verifyPortfolio() {
  console.log("=== VERIFYING PORTFOLIO PREVIEW STANDALONE ===");
  const browser = await chromium.launch({
    headless: true,
    executablePath: "C:/Users/LENOVO/AppData/Local/ms-playwright/chromium-1248/chrome-win64/chrome.exe"
  });

  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const previewPath = "file:///" + path.resolve("library/neiden/portfolio/preview.html").replace(/\\/g, "/");
  console.log(`Navigating to ${previewPath}...`);

  await page.goto(previewPath, { waitUntil: "domcontentloaded" });
  await page.waitForTimeout(1000);

  // 1. Marquee Ticker Running
  console.log("1. Checking Marquee Ticker...");
  const tickerActive = await page.evaluate(() => {
    const ticker = document.querySelector('.c-marquee-active');
    return ticker ? window.getComputedStyle(ticker).animationName : null;
  });
  console.log(`Marquee Animation Name: ${tickerActive}`);
  const tickerPass = !!tickerActive && tickerActive !== "none";
  console.log(`Ticker Running: ${tickerPass ? 'PASS' : 'FAIL'}`);

  // 2. CTA Button Hover & Character Roll
  console.log("2. Checking 'All projects' Button Hover State...");
  const button = await page.$('.c-1g5vs1s, [data-name="Default button"]');
  if (!button) {
    console.error("Button not found!");
    process.exit(1);
  }

  const preHoverColor = await page.evaluate(() => {
    const bg = document.querySelector('.c-1g5vs1s');
    return bg ? window.getComputedStyle(bg).backgroundColor : null;
  });
  console.log(`Pre-hover button bg: ${preHoverColor}`);

  // Scroll to button & Hover
  await button.scrollIntoViewIfNeeded();
  await page.waitForTimeout(200);
  await button.hover();
  await page.waitForTimeout(400);

  const postHover = await page.evaluate(() => {
    const bg = document.querySelector('.c-1g5vs1s');
    const arrow = document.querySelector('.c-6idv9f');
    const charSpans = Array.from(document.querySelectorAll('.c-1xskftr span span, .c-vgnr9t span span'));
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

  // 3. Project Card Hover Zoom
  console.log("3. Checking Project Card Image Hover Zoom...");
  const firstCard = await page.$('.c-C4xdA, [data-name="Project item"]');
  let zoomPass = false;
  if (firstCard) {
    await firstCard.scrollIntoViewIfNeeded();
    await page.waitForTimeout(200);

    const imgPreTransform = await page.evaluate(() => {
      const img = document.querySelector('.c-xg3b0x img, .c-xd5mhb img');
      return img ? window.getComputedStyle(img).transform : "none";
    });

    await firstCard.hover();
    await page.waitForTimeout(400);

    const imgPostTransform = await page.evaluate(() => {
      const img = document.querySelector('.c-xg3b0x img, .c-xd5mhb img');
      return img ? window.getComputedStyle(img).transform : "none";
    });

    console.log(`Card Image Pre-Hover Transform: ${imgPreTransform}`);
    console.log(`Card Image Post-Hover Transform: ${imgPostTransform}`);
    zoomPass = imgPostTransform.includes("matrix") && imgPostTransform !== "none";
    console.log(`Card Image Hover Zoom: ${zoomPass ? 'PASS' : 'FAIL'}`);
  }

  // 4. Showreel Video Modal Trigger
  console.log("4. Checking Showreel Video Modal...");
  const playButton = await page.$('.c-xnmp4m, [data-name="Cover"], .c-1nkbrk4-container');
  let modalPass = false;
  let escPass = false;
  if (playButton) {
    await playButton.scrollIntoViewIfNeeded();
    await page.waitForTimeout(200);
    await playButton.click();
    await page.waitForTimeout(500);

    const modalExists = await page.evaluate(() => {
      const m = document.getElementById('showreel-modal-overlay');
      const v = m ? m.querySelector('video') : null;
      return !!m && !!v && window.getComputedStyle(m).opacity === '1';
    });
    console.log(`Modal Opened and Visible: ${modalExists ? 'PASS' : 'FAIL'}`);
    modalPass = modalExists;

    // Test Escape key dismissal
    await page.keyboard.press('Escape');
    await page.waitForTimeout(400);

    const modalClosed = await page.evaluate(() => {
      const m = document.getElementById('showreel-modal-overlay');
      return !m || window.getComputedStyle(m).opacity === '0';
    });
    console.log(`Modal Closed on Escape: ${modalClosed ? 'PASS' : 'FAIL'}`);
    escPass = modalClosed;
  }

  await browser.close();

  if (tickerPass && hoverColorPass && arrowPass && zoomPass && modalPass && escPass) {
    console.log("\n>>> ALL PORTFOLIO PARITY ASSERTIONS PASSED! <<<");
  } else {
    console.error("\n>>> PORTFOLIO PARITY ASSERTIONS FAILED! <<<");
    process.exit(1);
  }
}

verifyPortfolio().catch(err => {
  console.error("Verification error:", err);
  process.exit(1);
});
