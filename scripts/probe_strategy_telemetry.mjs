import { createRequire } from "module";
const require = createRequire(import.meta.url);
const { chromium } = require("C:/Users/LENOVO/AppData/Roaming/npm/node_modules/@playwright/mcp/node_modules/playwright");
import fs from "fs";

async function probeStrategy() {
  console.log("=== PROBING STRATEGY SECTION ON LIVE SERVER ===");
  const browser = await chromium.launch({
    headless: true,
    executablePath: "C:/Users/LENOVO/AppData/Local/ms-playwright/chromium-1248/chrome-win64/chrome.exe"
  });

  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await page.goto("http://localhost:8080/", { waitUntil: "domcontentloaded" });
  await page.waitForTimeout(2000);

  // Scroll to Strategy section
  await page.evaluate(() => {
    const sec = document.querySelector('section.framer-igkuh9, section.c-igkuh9, #strategy');
    if (sec) sec.scrollIntoView({ behavior: 'instant' });
  });
  await page.waitForTimeout(1000);

  const telemetry = await page.evaluate(() => {
    const section = document.querySelector('section.framer-igkuh9, section.c-igkuh9, #strategy');
    if (!section) return { error: "Strategy section not found" };

    const buttons = Array.from(section.querySelectorAll('a, button, [role="button"], [data-name="Default button"]')).map(b => ({
      tagName: b.tagName,
      className: b.className,
      text: b.textContent.trim(),
      href: b.getAttribute('href'),
      dataName: b.getAttribute('data-name'),
      computedBg: window.getComputedStyle(b).backgroundColor,
      computedColor: window.getComputedStyle(b).color
    }));

    const animatedElements = Array.from(section.querySelectorAll('*')).filter(el => {
      const style = window.getComputedStyle(el);
      return (style.willChange && style.willChange.includes('transform')) || 
             (style.transform && style.transform !== 'none') ||
             (style.animation && style.animation !== 'none');
    }).map(el => ({
      tagName: el.tagName,
      className: el.className,
      dataName: el.getAttribute('data-name'),
      transform: window.getComputedStyle(el).transform,
      animation: window.getComputedStyle(el).animation,
      willChange: window.getComputedStyle(el).willChange
    }));

    const framerNodes = Array.from(section.querySelectorAll('[data-framer-name], [data-name]')).map(n => ({
      dataName: n.getAttribute('data-name'),
      dataFramerName: n.getAttribute('data-framer-name'),
      className: n.className
    }));

    return {
      sectionFound: true,
      sectionClass: section.className,
      buttons,
      animatedCount: animatedElements.length,
      animatedSample: animatedElements.slice(0, 20),
      framerNodesCount: framerNodes.length,
      framerNodes: framerNodes.slice(0, 30)
    };
  });

  console.log("Telemetry gathered:", JSON.stringify(telemetry, null, 2));
  fs.writeFileSync("library/neiden/strategy/strategy.telemetry.json", JSON.stringify(telemetry, null, 2));

  await browser.close();
}

probeStrategy().catch(err => {
  console.error("Probe error:", err);
  process.exit(1);
});
