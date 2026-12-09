import { createRequire } from "module";
const require = createRequire(import.meta.url);
const { chromium } = require("C:/Users/LENOVO/AppData/Roaming/npm/node_modules/@playwright/mcp/node_modules/playwright");
import fs from "fs";

async function probePortfolio() {
  console.log("=== PROBING PORTFOLIO SECTION ON LIVE SERVER ===");
  const browser = await chromium.launch({
    headless: true,
    executablePath: "C:/Users/LENOVO/AppData/Local/ms-playwright/chromium-1248/chrome-win64/chrome.exe"
  });

  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await page.goto("http://localhost:8080/", { waitUntil: "domcontentloaded" });
  await page.waitForTimeout(2000);

  // Scroll to Portfolio section
  await page.evaluate(() => {
    const portfolioSec = document.querySelector('section.framer-1eh6nam, section.c-1eh6nam, section[data-name="Portfolio"]');
    if (portfolioSec) portfolioSec.scrollIntoView({ behavior: 'instant' });
  });
  await page.waitForTimeout(1000);

  const telemetry = await page.evaluate(() => {
    const section = document.querySelector('section.framer-1eh6nam, section.c-1eh6nam, section[data-name="Portfolio"]');
    if (!section) return { error: "Portfolio section not found" };

    // Inspect buttons, interactive cards, links, video triggers, badges
    const buttons = Array.from(section.querySelectorAll('a, button, [role="button"], [data-name="Default button"]')).map(b => ({
      tagName: b.tagName,
      className: b.className,
      text: b.textContent.trim(),
      href: b.getAttribute('href'),
      dataName: b.getAttribute('data-name'),
      computedBg: window.getComputedStyle(b).backgroundColor,
      computedColor: window.getComputedStyle(b).color
    }));

    // Project cards / items
    const projectCards = Array.from(section.querySelectorAll('[data-name="Project item"], [data-name="Card"], [data-name="Project card"], .c-1e8qg27, .c-1d0y242')).map(card => {
      const img = card.querySelector('img');
      const video = card.querySelector('video');
      return {
        className: card.className,
        dataName: card.getAttribute('data-name'),
        hasImg: !!img,
        imgSrc: img ? img.src : null,
        hasVideo: !!video,
        videoSrc: video ? video.src : null,
        cursor: window.getComputedStyle(card).cursor
      };
    });

    // Sub-elements with will-change or transform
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

    // Find any data-framer-component-type or framer wrappers
    const framerNodes = Array.from(section.querySelectorAll('[data-framer-name], [data-name]')).map(n => ({
      dataName: n.getAttribute('data-name'),
      dataFramerName: n.getAttribute('data-framer-name'),
      className: n.className
    }));

    return {
      sectionFound: true,
      sectionClass: section.className,
      buttons,
      projectCardsCount: projectCards.length,
      projectCards: projectCards.slice(0, 10),
      animatedCount: animatedElements.length,
      animatedSample: animatedElements.slice(0, 15),
      framerNodesCount: framerNodes.length,
      framerNodes: framerNodes.slice(0, 25)
    };
  });

  console.log("Telemetry gathered:", JSON.stringify(telemetry, null, 2));
  fs.writeFileSync("library/neiden/portfolio/portfolio.telemetry.json", JSON.stringify(telemetry, null, 2));

  await browser.close();
}

probePortfolio().catch(err => {
  console.error("Probe error:", err);
  process.exit(1);
});
