import { createRequire } from "module";
const require = createRequire(import.meta.url);
const path = require("path");
const { chromium } = require("C:/Users/LENOVO/AppData/Roaming/npm/node_modules/@playwright/mcp/node_modules/playwright");

async function verifyContactFormPreview() {
  const browser = await chromium.launch({
    headless: true,
    executablePath: "C:/Users/LENOVO/AppData/Local/ms-playwright/chromium-1248/chrome-win64/chrome.exe"
  });

  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const previewPath = "file:///" + path.resolve("library/neiden/contact-form/preview.html").replace(/\\/g, "/");

  console.log("Navigating to:", previewPath);
  await page.goto(previewPath, { waitUntil: "domcontentloaded", timeout: 15000 });
  await page.waitForTimeout(1500);

  // 1. Verify Entrance Animations
  const entranceCheck = await page.evaluate(() => {
    const el = document.querySelector('.c-1j4nuum');
    const inputLabel = document.querySelector('.c-1qp2kpj');
    return {
      titleOpacity: el ? window.getComputedStyle(el).opacity : null,
      titleTransform: el ? window.getComputedStyle(el).transform : null,
      labelOpacity: inputLabel ? window.getComputedStyle(inputLabel).opacity : null,
      labelTransform: inputLabel ? window.getComputedStyle(inputLabel).transform : null
    };
  });
  console.log("1. Entrance Animation Telemetry:", entranceCheck);
  if (parseFloat(entranceCheck.titleOpacity) < 0.95 || parseFloat(entranceCheck.labelOpacity) < 0.95) {
    throw new Error("Entrance animation failed: opacity is not settled: " + JSON.stringify(entranceCheck));
  }

  // 2. Verify Dynamic Oslo Clock
  const clockText = await page.evaluate(() => {
    const clockEl = document.querySelector('.c-uhd1hi p, .c-uhd1hi');
    return clockEl ? clockEl.textContent.trim() : null;
  });
  console.log("2. Oslo Clock Telemetry:", clockText);
  if (!clockText || !clockText.includes(':')) {
    throw new Error("Dynamic clock not updating correctly: " + clockText);
  }

  // 3. Verify Input Focus
  const inputCheck = await page.evaluate(async () => {
    const input = document.querySelector('.c-ayw55u input, .c-ayw55u');
    if (!input) return { error: "Input not found" };
    input.focus();
    return {
      focused: document.activeElement === input,
      borderColor: window.getComputedStyle(input).getPropertyValue('--framer-input-border-color')
    };
  });
  console.log("3. Input Focus Telemetry:", inputCheck);

  // 4. Verify Submit Button Hover
  const submitBtn = await page.$('.c-w0Qo5, button[type="submit"]');
  if (!submitBtn) throw new Error("Submit button not found");

  const beforeHover = await submitBtn.evaluate(btn => ({
    bg: window.getComputedStyle(btn).backgroundColor,
    innerBg: window.getComputedStyle(btn.querySelector('.c-1a66xb5')).backgroundColor
  }));

  await submitBtn.hover();
  await page.waitForTimeout(400);

  const afterHover = await submitBtn.evaluate(btn => ({
    bg: window.getComputedStyle(btn).backgroundColor,
    innerBg: window.getComputedStyle(btn.querySelector('.c-1a66xb5')).backgroundColor
  }));
  console.log("4. Submit Button Hover Telemetry:", { beforeHover, afterHover });

  if (afterHover.innerBg !== 'rgb(240, 43, 66)') {
    throw new Error("Inner button background failed to turn Brand Red on hover: " + afterHover.innerBg);
  }

  // 5. Verify Form Submission Lifecycle
  await submitBtn.click();
  await page.waitForTimeout(1000);

  const submitLifecycle = await page.evaluate(() => {
    const btn = document.querySelector('.c-w0Qo5, button[type="submit"]');
    const inner = btn ? btn.querySelector('.c-1a66xb5') : null;
    return {
      state: btn ? btn.dataset.state : null,
      innerBg: inner ? window.getComputedStyle(inner).backgroundColor : null,
      text: btn ? btn.innerText : null
    };
  });
  console.log("5. Form Submission Lifecycle Telemetry:", submitLifecycle);

  if (submitLifecycle.state !== 'success') {
    throw new Error("Form submission lifecycle failed: " + JSON.stringify(submitLifecycle));
  }

  // 6. Verify Social Link Hover
  const socialLink = await page.$('.c-1c9q9js a[href*="instagram"], .c-11l2pzx a[href*="instagram"]');
  if (socialLink) {
    await socialLink.hover();
    await page.waitForTimeout(300);
    const socialTransform = await socialLink.evaluate(el => window.getComputedStyle(el).transform);
    console.log("6. Social Link Hover Transform:", socialTransform);
    if (!socialTransform || socialTransform === 'none') {
      throw new Error("Social link hover scale failed");
    }
  }

  console.log("All Contact Form Verifications 100% PASSED!");
  await browser.close();
}

verifyContactFormPreview().catch(err => {
  console.error("Verification FAILED:", err);
  process.exit(1);
});
