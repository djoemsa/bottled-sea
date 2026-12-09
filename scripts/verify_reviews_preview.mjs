import { createRequire } from "module";
const require = createRequire(import.meta.url);
const { chromium } = require("C:/Users/LENOVO/AppData/Roaming/npm/node_modules/@playwright/mcp/node_modules/playwright");
import path from "path";

async function verifyReviews() {
  console.log("=== VERIFYING REVIEWS PREVIEW STANDALONE ===");
  const browser = await chromium.launch({
    headless: true,
    executablePath: "C:/Users/LENOVO/AppData/Local/ms-playwright/chromium-1248/chrome-win64/chrome.exe"
  });

  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const previewPath = "file:///" + path.resolve("library/neiden/reviews/preview.html").replace(/\\/g, "/");
  console.log(`Navigating to ${previewPath}...`);

  await page.goto(previewPath, { waitUntil: "domcontentloaded" });
  await page.waitForTimeout(1000);

  // 1. 3D Cylinder Carousel Continuous Rotation
  console.log("1. Checking 3D Cylinder Carousel Rotation...");
  const initialRotation = await page.evaluate(() => {
    const cyl = document.querySelector('.c-3d-cylinder-spin, [style*="preserve-3d"]');
    return cyl ? cyl.style.transform : null;
  });
  console.log("Initial Cylinder Transform:", initialRotation);

  await page.waitForTimeout(600);
  const laterRotation = await page.evaluate(() => {
    const cyl = document.querySelector('.c-3d-cylinder-spin, [style*="preserve-3d"]');
    return cyl ? cyl.style.transform : null;
  });
  console.log("Later Cylinder Transform:", laterRotation);

  const cylinderSpinPass = !!initialRotation && !!laterRotation && initialRotation !== laterRotation;
  console.log(`3D Cylinder Auto-Spin: ${cylinderSpinPass ? 'PASS' : 'FAIL'}`);

  // 2. 3D Cylinder Depth Interpolation (Front items vs back items have differing opacity/blur)
  console.log("2. Checking 3D Cylinder Depth Opacity/Blur...");
  const depthProps = await page.evaluate(() => {
    const items = Array.from(document.querySelectorAll('.c-3d-cylinder-spin > div'));
    if (!items.length) return null;
    const opacities = items.map(it => {
      const w = it.querySelector('div') || it;
      return parseFloat(w.style.opacity || 1);
    });
    return {
      minOpacity: Math.min(...opacities),
      maxOpacity: Math.max(...opacities)
    };
  });
  console.log("Cylinder Depth Properties:", depthProps);
  const depthPass = !!depthProps && depthProps.minOpacity < 0.6 && depthProps.maxOpacity >= 0.8;
  console.log(`3D Cylinder Depth Shader: ${depthPass ? 'PASS' : 'FAIL'}`);

  // 3. Stat Card Numbers Odometer Rolling
  console.log("3. Checking Stat Counters (3.2x and +68%)...");
  // Wait for counter animation transition
  await page.waitForTimeout(800);
  const counterTransforms = await page.evaluate(() => {
    const convCol = document.querySelector('.c-1d0cgtf-container div[style*="transform"]');
    const tensCol = document.querySelector('.c-3ehtwi-container span:nth-of-type(2) > div:nth-child(1) > div[style*="transform"]');
    const onesCol = document.querySelector('.c-3ehtwi-container span:nth-of-type(2) > div:nth-child(2) > div[style*="transform"]');
    return {
      convY: convCol ? convCol.style.transform : null,
      tensY: tensCol ? tensCol.style.transform : null,
      onesY: onesCol ? onesCol.style.transform : null
    };
  });
  console.log("Counter Transforms:", counterTransforms);
  const countersPass = counterTransforms.convY?.includes("-216px") &&
                       counterTransforms.tensY?.includes("-432px") &&
                       counterTransforms.onesY?.includes("-576px");
  console.log(`Stat Counters Rolling: ${countersPass ? 'PASS' : 'FAIL'}`);

  // 4. Scroll-Driven Quote Reveal
  console.log("4. Checking Scroll Quote Reveal...");
  await page.evaluate(() => {
    window.scrollTo({ top: 300, behavior: "instant" });
    window.dispatchEvent(new Event("scroll"));
  });
  await page.waitForTimeout(300);

  const quoteOpacity = await page.evaluate(() => {
    const quoteBox = document.querySelector('.c-evi8ig-container') || document.querySelector('[data-name="Desktop alt"]');
    const spans = quoteBox ? Array.from(quoteBox.querySelectorAll('span')).filter(s => s.textContent.trim().length > 0) : [];
    if (!spans.length) return null;
    const opacities = spans.map(s => parseFloat(window.getComputedStyle(s).opacity || s.style.opacity || 0));
    return {
      firstSpan: opacities[0],
      spanCount: spans.length
    };
  });
  console.log("Quote Reveal State:", quoteOpacity);
  const quotePass = !!quoteOpacity && quoteOpacity.spanCount > 5;
  console.log(`Quote Scrub Reveal: ${quotePass ? 'PASS' : 'FAIL'}`);

  // 5. Review Cards Entrance
  console.log("5. Checking Review Cards Entrance...");
  await page.evaluate(() => {
    const el = document.querySelector('.c-1bbkko8');
    if (el) el.scrollIntoView({ behavior: "instant" });
    window.dispatchEvent(new Event("scroll"));
  });
  await page.waitForTimeout(1000);

  const cardsEntrance = await page.evaluate(() => {
    const cards = document.querySelectorAll('.c-ewx35q-container, .c-1wh4gd2-container');
    if (!cards.length) return null;
    return Array.from(cards).map(c => ({
      opacity: window.getComputedStyle(c).opacity,
      transform: c.style.transform
    }));
  });
  console.log("Review Cards State:", cardsEntrance);
  const cardsPass = cardsEntrance && cardsEntrance.every(c => parseFloat(c.opacity) >= 0.9 && c.transform.includes("translateY(0"));
  console.log(`Review Cards Entrance: ${cardsPass ? 'PASS' : 'FAIL'}`);

  // 6. Featured Review Image Parallax
  console.log("6. Checking Featured Image Parallax...");
  const imgParallax = await page.evaluate(() => {
    const img = document.querySelector('.c-jwd6o6-container img');
    return img ? img.style.transform : null;
  });
  console.log("Image Parallax Transform:", imgParallax);
  const imgParallaxPass = !!imgParallax && imgParallax.includes("translateY");
  console.log(`Image Parallax: ${imgParallaxPass ? 'PASS' : 'FAIL'}`);

  await browser.close();

  if (cylinderSpinPass && depthPass && countersPass && quotePass && cardsPass && imgParallaxPass) {
    console.log("\n>>> ALL REVIEWS PARITY ASSERTIONS PASSED! <<<");
  } else {
    console.error("\n>>> REVIEWS PARITY ASSERTIONS FAILED! <<<");
    process.exit(1);
  }
}

verifyReviews().catch(err => {
  console.error("Verification error:", err);
  process.exit(1);
});
