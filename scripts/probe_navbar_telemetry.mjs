import { createRequire } from "module";
const require = createRequire(import.meta.url);
const { chromium } = require("C:/Users/LENOVO/AppData/Roaming/npm/node_modules/@playwright/mcp/node_modules/playwright");

async function probeNavbarTelemetry() {
  const browser = await chromium.launch({
    headless: true,
    executablePath: "C:/Users/LENOVO/AppData/Local/ms-playwright/chromium-1248/chrome-win64/chrome.exe"
  });

  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await page.goto("http://localhost:8080/", { waitUntil: "domcontentloaded", timeout: 15000 });
  await page.waitForTimeout(2000);

  const initialNavbar = await page.evaluate(() => {
    const nav = document.querySelector('.framer-v6idnl') || document.querySelector('[data-name="Navbar"]');
    if (!nav) return { error: "Navbar not found" };

    const links = Array.from(nav.querySelectorAll('a')).map(a => ({
      href: a.href,
      text: a.innerText.trim(),
      className: a.className,
      style: {
        color: window.getComputedStyle(a).color,
        fontSize: window.getComputedStyle(a).fontSize
      }
    }));

    return {
      navClass: nav.className,
      style: {
        position: window.getComputedStyle(nav).position,
        backgroundColor: window.getComputedStyle(nav).backgroundColor,
        backdropFilter: window.getComputedStyle(nav).backdropFilter,
        height: window.getComputedStyle(nav).height
      },
      links
    };
  });
  console.log("Initial Navbar Telemetry:", JSON.stringify(initialNavbar, null, 2));

  // Test link hover
  const firstLink = await page.$('.framer-v6idnl a, [data-name="Navbar"] a');
  if (firstLink) {
    const beforeHover = await firstLink.evaluate(el => {
      const spans = Array.from(el.querySelectorAll('p, span, div')).map(s => ({
        text: s.textContent.trim(),
        transform: window.getComputedStyle(s).transform,
        opacity: window.getComputedStyle(s).opacity
      }));
      return {
        color: window.getComputedStyle(el).color,
        spans: spans.slice(0, 4)
      };
    });

    await firstLink.hover();
    await page.waitForTimeout(400);

    const afterHover = await firstLink.evaluate(el => {
      const spans = Array.from(el.querySelectorAll('p, span, div')).map(s => ({
        text: s.textContent.trim(),
        transform: window.getComputedStyle(s).transform,
        opacity: window.getComputedStyle(s).opacity
      }));
      return {
        color: window.getComputedStyle(el).color,
        spans: spans.slice(0, 4)
      };
    });
    console.log("Link Hover Telemetry:", { beforeHover, afterHover });
  }

  // Test scroll behavior
  await page.evaluate(() => window.scrollTo(0, 600));
  await page.waitForTimeout(500);

  const scrolledNavbar = await page.evaluate(() => {
    const nav = document.querySelector('.framer-v6idnl') || document.querySelector('[data-name="Navbar"]');
    if (!nav) return null;
    return {
      style: {
        position: window.getComputedStyle(nav).position,
        backgroundColor: window.getComputedStyle(nav).backgroundColor,
        backdropFilter: window.getComputedStyle(nav).backdropFilter,
        boxShadow: window.getComputedStyle(nav).boxShadow
      }
    };
  });
  console.log("Scrolled Navbar Telemetry:", scrolledNavbar);

  await browser.close();
}

probeNavbarTelemetry().catch(console.error);
