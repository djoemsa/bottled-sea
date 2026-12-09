import { createRequire } from "module";
const require = createRequire(import.meta.url);
const { chromium } = require("C:/Users/LENOVO/AppData/Roaming/npm/node_modules/@playwright/mcp/node_modules/playwright");
import path from "path";

async function verifyFaq() {
  console.log("=== VERIFYING FAQ PREVIEW STANDALONE ===");
  const browser = await chromium.launch({
    headless: true,
    executablePath: "C:/Users/LENOVO/AppData/Local/ms-playwright/chromium-1248/chrome-win64/chrome.exe"
  });

  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const previewPath = "file:///" + path.resolve("library/neiden/faq/preview.html").replace(/\\/g, "/");
  console.log(`Navigating to ${previewPath}...`);

  await page.goto(previewPath, { waitUntil: "domcontentloaded" });
  await page.waitForTimeout(1000);

  // 1. Initial State of Accordion Items
  console.log("1. Checking Initial Accordion State...");
  const initialItems = await page.evaluate(() => {
    const item1 = document.querySelector('.c-175z3gi-container');
    const item2 = document.querySelector('.c-1530pym-container');
    const svg1 = item1 ? item1.querySelector('.c-b36wkg-container svg') : null;
    const svg2 = item2 ? item2.querySelector('.c-b36wkg-container svg') : null;

    return {
      item1: item1 ? {
        height: parseFloat(item1.style.height || window.getComputedStyle(item1).height),
        dataName: item1.querySelector('.c-i9pMe')?.getAttribute('data-name'),
        svgTransform: svg1 ? svg1.style.transform : ''
      } : null,
      item2: item2 ? {
        height: parseFloat(item2.style.height || window.getComputedStyle(item2).height),
        dataName: item2.querySelector('.c-i9pMe')?.getAttribute('data-name'),
        svgTransform: svg2 ? svg2.style.transform : ''
      } : null
    };
  });
  console.log("Initial Items State:", initialItems);

  const initialPass = initialItems.item1 && initialItems.item1.height >= 400 &&
    initialItems.item1.dataName === 'Active' &&
    initialItems.item1.svgTransform.includes('45deg') &&
    initialItems.item2 && initialItems.item2.height <= 100 &&
    initialItems.item2.dataName === 'Inactive' &&
    initialItems.item2.svgTransform.includes('0deg');
  console.log(`Initial Accordion State: ${initialPass ? 'PASS' : 'FAIL'}`);

  // 2. Click Item 2 to Expand
  console.log("2. Clicking Item 2 to expand...");
  await page.click('.c-1530pym-container .c-i9pMe');
  await page.waitForTimeout(600);

  const item2Expanded = await page.evaluate(() => {
    const item2 = document.querySelector('.c-1530pym-container');
    const svg2 = item2 ? item2.querySelector('.c-b36wkg-container svg') : null;
    return item2 ? {
      height: parseFloat(item2.style.height || window.getComputedStyle(item2).height),
      dataName: item2.querySelector('.c-i9pMe')?.getAttribute('data-name'),
      svgTransform: svg2 ? svg2.style.transform : ''
    } : null;
  });
  console.log("Item 2 Expanded State:", item2Expanded);

  const item2ExpandPass = item2Expanded && item2Expanded.height >= 400 &&
    item2Expanded.dataName === 'Active' &&
    item2Expanded.svgTransform.includes('45deg');
  console.log(`Item 2 Expand Interaction: ${item2ExpandPass ? 'PASS' : 'FAIL'}`);

  // 3. Click Item 2 again to Collapse
  console.log("3. Clicking Item 2 again to collapse...");
  await page.click('.c-1530pym-container .c-i9pMe');
  await page.waitForTimeout(600);

  const item2Collapsed = await page.evaluate(() => {
    const item2 = document.querySelector('.c-1530pym-container');
    const svg2 = item2 ? item2.querySelector('.c-b36wkg-container svg') : null;
    return item2 ? {
      height: parseFloat(item2.style.height || window.getComputedStyle(item2).height),
      dataName: item2.querySelector('.c-i9pMe')?.getAttribute('data-name'),
      svgTransform: svg2 ? svg2.style.transform : ''
    } : null;
  });
  console.log("Item 2 Collapsed State:", item2Collapsed);

  const item2CollapsePass = item2Collapsed && item2Collapsed.height <= 100 &&
    item2Collapsed.dataName === 'Inactive' &&
    item2Collapsed.svgTransform.includes('0deg');
  console.log(`Item 2 Collapse Interaction: ${item2CollapsePass ? 'PASS' : 'FAIL'}`);

  // 4. CTA Button Hover Micro-Interactions
  console.log("4. Checking CTA Button Hover Micro-Interactions...");
  await page.hover('.c-iUlh2');
  await page.waitForTimeout(400);

  const buttonState = await page.evaluate(() => {
    const button = document.querySelector('.c-iUlh2');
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

  const allPassed = initialPass && item2ExpandPass && item2CollapsePass && buttonPass;
  console.log("\n=================================");
  console.log(`OVERALL FAQ VERIFICATION: ${allPassed ? '100% PASS' : 'FAILED'}`);
  console.log("=================================\n");

  await browser.close();
  if (!allPassed) {
    process.exit(1);
  }
}

verifyFaq().catch((err) => {
  console.error("Verification failed:", err);
  process.exit(1);
});
