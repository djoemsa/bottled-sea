import { createRequire } from "module";
const require = createRequire(import.meta.url);
const { chromium } = require("C:/Users/LENOVO/AppData/Roaming/npm/node_modules/@playwright/mcp/node_modules/playwright");
import path from "path";

async function verifyBlogPosts() {
  console.log("=== VERIFYING BLOG POSTS PREVIEW STANDALONE ===");
  const browser = await chromium.launch({
    headless: true,
    executablePath: "C:/Users/LENOVO/AppData/Local/ms-playwright/chromium-1248/chrome-win64/chrome.exe"
  });

  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const previewPath = "file:///" + path.resolve("library/neiden/blog-posts/preview.html").replace(/\\/g, "/");
  console.log(`Navigating to ${previewPath}...`);

  await page.goto(previewPath, { waitUntil: "domcontentloaded" });
  await page.waitForTimeout(1000);

  // 1. Initial State of Blog Card
  console.log("1. Checking Initial Blog Card State...");
  const initialCard = await page.evaluate(() => {
    const card = document.querySelector('.c-wgiqan .c-A3VmB');
    if (!card) return null;
    const imgWrapper = card.querySelector('.c-zuc7zp');
    const metaPill = card.querySelector('.c-kh7oam');
    const authorBlock = card.querySelector('.c-algssw');

    return {
      wrapperHeight: imgWrapper ? parseFloat(window.getComputedStyle(imgWrapper).height) : 0,
      pillOpacity: metaPill ? parseFloat(window.getComputedStyle(metaPill).opacity) : 0,
      authorOpacity: authorBlock ? parseFloat(window.getComputedStyle(authorBlock).opacity) : 1,
      authorFilter: authorBlock ? window.getComputedStyle(authorBlock).filter : ''
    };
  });
  console.log("Initial Card State:", initialCard);

  const initialPass = initialCard &&
    initialCard.wrapperHeight >= 300 &&
    initialCard.pillOpacity >= 0.9 &&
    initialCard.authorOpacity <= 0.1 &&
    initialCard.authorFilter.includes('blur(8px)');
  console.log(`Initial Blog Card State: ${initialPass ? 'PASS' : 'FAIL'}`);

  // 2. Hover Interaction on Blog Card
  console.log("2. Hovering over Blog Card...");
  await page.hover('.c-wgiqan');
  await page.waitForTimeout(700);

  const hoveredCard = await page.evaluate(() => {
    const card = document.querySelector('.c-wgiqan .c-A3VmB');
    if (!card) return null;
    const imgWrapper = card.querySelector('.c-zuc7zp');
    const metaPill = card.querySelector('.c-kh7oam');
    const authorBlock = card.querySelector('.c-algssw');

    return {
      wrapperHeight: imgWrapper ? parseFloat(window.getComputedStyle(imgWrapper).height) : 0,
      pillOpacity: metaPill ? parseFloat(window.getComputedStyle(metaPill).opacity) : 1,
      pillFilter: metaPill ? window.getComputedStyle(metaPill).filter : '',
      authorOpacity: authorBlock ? parseFloat(window.getComputedStyle(authorBlock).opacity) : 0,
      authorFilter: authorBlock ? window.getComputedStyle(authorBlock).filter : ''
    };
  });
  console.log("Hovered Card State:", hoveredCard);

  const hoverCardPass = hoveredCard &&
    hoveredCard.wrapperHeight <= 260 &&
    hoveredCard.pillOpacity <= 0.1 &&
    hoveredCard.pillFilter.includes('blur(7px)') &&
    hoveredCard.authorOpacity >= 0.9 &&
    hoveredCard.authorFilter.includes('blur(0px)');
  console.log(`Blog Card Hover Interaction: ${hoverCardPass ? 'PASS' : 'FAIL'}`);

  // 3. CTA Button Hover Micro-Interactions
  console.log("3. Checking CTA Button ('Read all posts') Hover Micro-Interactions...");
  await page.hover('.c-1ns0qiv-container .c-iUlh2');
  await page.waitForTimeout(400);

  const buttonState = await page.evaluate(() => {
    const button = document.querySelector('.c-1ns0qiv-container .c-iUlh2');
    const link = button ? (button.querySelector('.c-1g5vs1s') || button) : null;
    const arrow = button ? button.querySelector('.c-6idv9f') : null;
    return {
      bgColor: link ? window.getComputedStyle(link).backgroundColor : '',
      arrowTransform: arrow ? arrow.style.transform : ''
    };
  });
  console.log("Button Hover State:", buttonState);

  const buttonPass = (buttonState.bgColor.includes('240, 43, 66') || buttonState.bgColor.includes('ef2b42')) &&
    buttonState.arrowTransform.includes('-180deg');
  console.log(`CTA Button Hover: ${buttonPass ? 'PASS' : 'FAIL'}`);

  const allPassed = initialPass && hoverCardPass && buttonPass;
  console.log("\n=================================");
  console.log(`OVERALL BLOG POSTS VERIFICATION: ${allPassed ? '100% PASS' : 'FAILED'}`);
  console.log("=================================\n");

  await browser.close();
  if (!allPassed) {
    process.exit(1);
  }
}

verifyBlogPosts().catch((err) => {
  console.error("Verification failed:", err);
  process.exit(1);
});
