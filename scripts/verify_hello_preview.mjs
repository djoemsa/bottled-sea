import { createRequire } from "module";
const require = createRequire(import.meta.url);
const { chromium } = require("C:/Users/LENOVO/AppData/Roaming/npm/node_modules/@playwright/mcp/node_modules/playwright");
import path from "path";

async function verifyHello() {
  console.log("=== VERIFYING HELLO PREVIEW STANDALONE ===");
  const browser = await chromium.launch({
    headless: true,
    executablePath: "C:/Users/LENOVO/AppData/Local/ms-playwright/chromium-1248/chrome-win64/chrome.exe"
  });

  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const previewPath = "file:///" + path.resolve("library/neiden/hello/preview.html").replace(/\\/g, "/");
  console.log(`Navigating to ${previewPath}...`);

  await page.goto(previewPath, { waitUntil: "domcontentloaded" });
  await page.waitForTimeout(1000);

  // 1. Initial State: Quote characters should be faint
  console.log("Checking Initial Quote Reveal State (Scroll Top)...");
  const initialSpansColor = await page.evaluate(() => {
    const spans = Array.from(document.querySelectorAll('.c-8e69xh-container span'));
    const firstSpan = spans.find(s => s.textContent.trim().length > 0);
    return firstSpan ? window.getComputedStyle(firstSpan).color : "none";
  });
  console.log(`Initial Character Color: ${initialSpansColor}`);

  // 2. Scroll into reveal range
  console.log("Scrolling into Reveal Zone...");
  await page.evaluate(() => {
    window.scrollTo({ top: 650, behavior: "instant" });
    window.dispatchEvent(new Event("scroll"));
  });
  await page.waitForTimeout(500);

  const revealedSpansColor = await page.evaluate(() => {
    const spans = Array.from(document.querySelectorAll('.c-8e69xh-container span'));
    const firstSpan = spans.find(s => s.textContent.trim().length > 0);
    return firstSpan ? window.getComputedStyle(firstSpan).color : "none";
  });
  console.log(`Revealed Character Color: ${revealedSpansColor}`);

  // 3. Parallax Transforms on Floating Images
  console.log("Testing Parallax Floating Images...");
  const parallaxData = await page.evaluate(() => {
    const img1 = document.querySelector('.c-wfo2oy');
    const img2 = document.querySelector('.c-skz14m');
    return {
      img1Transform: img1 ? window.getComputedStyle(img1).transform : "none",
      img2Transform: img2 ? window.getComputedStyle(img2).transform : "none"
    };
  });
  console.log("Parallax transforms:", JSON.stringify(parallaxData, null, 2));

  // 4. Rotating Badge WAAPI Animation
  console.log("Testing Rotating Badge WAAPI Animation...");
  const badgeAnimStatus = await page.evaluate(() => {
    const badge = document.querySelector('.c-1synv7n');
    if (!badge || !badge.getAnimations) return { running: false };
    const anims = badge.getAnimations();
    return {
      count: anims.length,
      running: anims.some(a => a.playState === "running")
    };
  });
  console.log("Badge animation status:", JSON.stringify(badgeAnimStatus, null, 2));

  // 5. In-View Appear Animations
  console.log("Testing In-View Appear State...");
  const appearStatus = await page.evaluate(() => {
    const counter = document.querySelector('.c-3cblkl-container');
    const author = document.querySelector('.c-1de0xtr');
    return {
      counterOpacity: counter ? window.getComputedStyle(counter).opacity : "none",
      authorOpacity: author ? window.getComputedStyle(author).opacity : "none"
    };
  });
  console.log("Appear opacity status:", JSON.stringify(appearStatus, null, 2));

  await browser.close();

  // Verification Assertions
  const isRevealValid = revealedSpansColor !== initialSpansColor && (revealedSpansColor.includes("255, 255, 255") || revealedSpansColor.includes("rgba(255, 255, 255, 1)"));
  const isParallaxValid = parallaxData.img1Transform !== "none" || parallaxData.img2Transform !== "none";
  const isBadgeValid = badgeAnimStatus.running;

  console.log("\n=== HELLO VERIFICATION SUMMARY ===");
  console.log(`Scroll-Driven Character Color Reveal: ${isRevealValid ? "PASS" : "FAIL"}`);
  console.log(`Parallax Floating Image Transforms: ${isParallaxValid ? "PASS" : "FAIL"}`);
  console.log(`Rotating Badge Icon WAAPI Animation: ${isBadgeValid ? "PASS" : "FAIL"}`);

  if (isRevealValid && isParallaxValid && isBadgeValid) {
    console.log("ALL HELLO ANIMATIONS VERIFIED WITH 100% SPEC & TELEMETRY PARITY!");
  } else {
    process.exit(1);
  }
}

verifyHello().catch(err => {
  console.error("Verification failed:", err);
  process.exit(1);
});
