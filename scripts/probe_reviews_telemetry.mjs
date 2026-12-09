import { createRequire } from "module";
const require = createRequire(import.meta.url);
const { chromium } = require("C:/Users/LENOVO/AppData/Roaming/npm/node_modules/@playwright/mcp/node_modules/playwright");
import fs from "fs";

async function probeReviews() {
  console.log("=== PROBING REVIEWS SECTION ON LIVE SERVER ===");
  const browser = await chromium.launch({
    headless: true,
    executablePath: "C:/Users/LENOVO/AppData/Local/ms-playwright/chromium-1248/chrome-win64/chrome.exe"
  });

  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await page.goto("http://localhost:8080/", { waitUntil: "domcontentloaded" });
  await page.waitForTimeout(2000);

  // Scroll to Reviews section
  await page.evaluate(() => {
    const sec = document.querySelector('section.framer-acqz3s, section.c-acqz3s, section[data-framer-name="Reviews"]');
    if (sec) sec.scrollIntoView({ behavior: 'instant' });
  });
  await page.waitForTimeout(1000);

  const telemetry = await page.evaluate(() => {
    const section = document.querySelector('section.framer-acqz3s, section.c-acqz3s, section[data-framer-name="Reviews"]');
    if (!section) return { error: "Reviews section not found" };

    const animatedElements = Array.from(section.querySelectorAll('*')).filter(el => {
      const style = window.getComputedStyle(el);
      return (style.willChange && style.willChange.includes('transform')) || 
             (style.transform && style.transform !== 'none') ||
             (style.animation && style.animation !== 'none');
    }).map(el => ({
      tagName: el.tagName,
      className: el.className,
      dataName: el.getAttribute('data-name'),
      dataFramerName: el.getAttribute('data-framer-name'),
      transform: window.getComputedStyle(el).transform,
      animation: window.getComputedStyle(el).animation,
      willChange: window.getComputedStyle(el).willChange
    }));

    const framerNodes = Array.from(section.querySelectorAll('[data-framer-name], [data-name]')).map(n => ({
      dataName: n.getAttribute('data-name'),
      dataFramerName: n.getAttribute('data-framer-name'),
      className: n.className
    }));

    // Check review cards / carousel items
    const reviewCards = Array.from(section.querySelectorAll('[data-framer-name="Item"], [data-framer-name="Review"], .framer-1a3y7k4, .framer-e9wdfd, .framer-10m6n74')).map(c => ({
      className: c.className,
      dataFramerName: c.getAttribute('data-framer-name'),
      text: c.textContent.trim().slice(0, 80),
      transform: window.getComputedStyle(c).transform
    }));

    return {
      sectionFound: true,
      sectionClass: section.className,
      reviewCardsCount: reviewCards.length,
      reviewCards: reviewCards.slice(0, 10),
      animatedCount: animatedElements.length,
      animatedSample: animatedElements.slice(0, 20),
      framerNodesCount: framerNodes.length,
      framerNodes: framerNodes.slice(0, 30)
    };
  });

  console.log("Telemetry gathered:", JSON.stringify(telemetry, null, 2));
  fs.writeFileSync("library/neiden/reviews/reviews.telemetry.json", JSON.stringify(telemetry, null, 2));

  await browser.close();
}

probeReviews().catch(err => {
  console.error("Probe error:", err);
  process.exit(1);
});
