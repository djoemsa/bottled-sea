import { createRequire } from "module";
const require = createRequire(import.meta.url);
const { chromium } = require("C:/Users/LENOVO/AppData/Roaming/npm/node_modules/@playwright/mcp/node_modules/playwright");
import path from "path";

async function verifyOurTeam() {
  console.log("=== VERIFYING OUR TEAM PREVIEW STANDALONE ===");
  const browser = await chromium.launch({
    headless: true,
    executablePath: "C:/Users/LENOVO/AppData/Local/ms-playwright/chromium-1248/chrome-win64/chrome.exe"
  });

  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const previewPath = "file:///" + path.resolve("library/neiden/our-team/preview.html").replace(/\\/g, "/");
  console.log(`Navigating to ${previewPath}...`);

  await page.goto(previewPath, { waitUntil: "domcontentloaded" });
  await page.waitForTimeout(600);

  // 1. Ticker Marquee ("Behind Neiden.")
  console.log("1. Checking Ticker Marquee Motion...");
  const marqueeState = await page.evaluate(() => {
    const marquee = document.querySelector('.c-1hgelcp .c-marquee-active');
    return marquee ? {
      animName: window.getComputedStyle(marquee).animationName,
      display: window.getComputedStyle(marquee).display
    } : null;
  });
  console.log("Marquee State:", marqueeState);
  const marqueePass = marqueeState && marqueeState.animName.includes('c-marquee-scroll');
  console.log(`Heading Ticker Marquee: ${marqueePass ? 'PASS' : 'FAIL'}`);

  // 2. Member Card Hover Gesture
  console.log("2. Hovering Team Member Card 0 (Lars Nyström)...");
  const firstCard = page.locator('.c-NWp2c').first();
  await firstCard.scrollIntoViewIfNeeded();
  await firstCard.hover();
  // Wait for 0.6s transition to settle
  await page.waitForTimeout(700);

  const cardHoverState = await page.evaluate(() => {
    const card = document.querySelector('.c-NWp2c');
    if (!card) return null;
    const bgImg = card.querySelector('.c-ll7l55');
    const fgPhoto = card.querySelector('.c-1q4oxwv');
    const quote = card.querySelector('.c-1o4s4el');
    const social = card.querySelector('.c-itikn2');
    return {
      dataName: card.getAttribute('data-name'),
      bgOpacity: bgImg ? window.getComputedStyle(bgImg).opacity : null,
      fgTransform: fgPhoto ? fgPhoto.style.transform : null,
      fgFilter: fgPhoto ? fgPhoto.style.filter : null,
      quoteOpacity: quote ? window.getComputedStyle(quote).opacity : null,
      socialOpacity: social ? window.getComputedStyle(social).opacity : null
    };
  });
  console.log("Card Hover State:", cardHoverState);
  const cardHoverPass = cardHoverState &&
    parseFloat(cardHoverState.bgOpacity) >= 0.99 &&
    cardHoverState.fgTransform && cardHoverState.fgTransform.includes('1.2') &&
    parseFloat(cardHoverState.quoteOpacity) >= 0.99 &&
    parseFloat(cardHoverState.socialOpacity) >= 0.99;
  console.log(`Member Card Hover (Photo Zoom, Quote & Social Reveal): ${cardHoverPass ? 'PASS' : 'FAIL'}`);

  // 3. Social Link Hover Gesture (Branded Colors)
  console.log("3. Hovering Social Links...");
  const dribbbleLink = firstCard.locator('.c-1y1rod5-container a');
  await dribbbleLink.hover();
  await page.waitForTimeout(300);

  const dribbbleColor = await page.evaluate(() => {
    const svg = document.querySelector('.c-NWp2c .c-1y1rod5-container svg');
    return svg ? svg.style.getPropertyValue('--21h8s6') || window.getComputedStyle(svg).color : null;
  });
  console.log("Dribbble Hover Color:", dribbbleColor);
  const dribbblePass = dribbbleColor && dribbbleColor.includes('212, 53, 169');
  console.log(`Dribbble Branded Hover: ${dribbblePass ? 'PASS' : 'FAIL'}`);

  const instagramLink = firstCard.locator('.c-1x6n1pw-container a');
  await instagramLink.hover();
  await page.waitForTimeout(300);

  const instagramColor = await page.evaluate(() => {
    const svg = document.querySelector('.c-NWp2c .c-1x6n1pw-container svg');
    return svg ? svg.style.getPropertyValue('--21h8s6') || window.getComputedStyle(svg).color : null;
  });
  console.log("Instagram Hover Color:", instagramColor);
  const instagramPass = instagramColor && instagramColor.includes('222, 47, 105');
  console.log(`Instagram Branded Hover: ${instagramPass ? 'PASS' : 'FAIL'}`);

  const allPassed = marqueePass && cardHoverPass && dribbblePass && instagramPass;
  console.log("\n=================================");
  console.log(`OVERALL OUR TEAM VERIFICATION: ${allPassed ? '100% PASS' : 'FAILED'}`);
  console.log("=================================\n");

  await browser.close();
  if (!allPassed) {
    process.exit(1);
  }
}

verifyOurTeam().catch((err) => {
  console.error("Verification failed:", err);
  process.exit(1);
});
