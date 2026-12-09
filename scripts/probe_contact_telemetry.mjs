import { createRequire } from "module";
const require = createRequire(import.meta.url);
const { chromium } = require("C:/Users/LENOVO/AppData/Roaming/npm/node_modules/@playwright/mcp/node_modules/playwright");

async function probeContactTelemetry() {
  const browser = await chromium.launch({
    headless: true,
    executablePath: "C:/Users/LENOVO/AppData/Local/ms-playwright/chromium-1248/chrome-win64/chrome.exe"
  });

  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await page.goto("http://localhost:8080/", { waitUntil: "domcontentloaded", timeout: 15000 });
  await page.waitForTimeout(2000);

  // Scroll to Contact form
  await page.evaluate(() => {
    const el = document.querySelector('.framer-1crgpka') || document.querySelector('[data-name="Contact form"]');
    if (el) el.scrollIntoView({ behavior: 'instant', block: 'start' });
  });
  await page.waitForTimeout(1000);

  const telemetry = await page.evaluate(async () => {
    const section = document.querySelector('.framer-1crgpka') || document.querySelector('[data-name="Contact form"]');
    if (!section) return { error: "Section not found" };

    const inputs = Array.from(section.querySelectorAll('input, textarea, select')).map(inp => ({
      type: inp.type,
      name: inp.name,
      placeholder: inp.placeholder,
      className: inp.className,
      style: {
        border: window.getComputedStyle(inp).border,
        outline: window.getComputedStyle(inp).outline,
        color: window.getComputedStyle(inp).color,
        backgroundColor: window.getComputedStyle(inp).backgroundColor
      }
    }));

    const buttons = Array.from(section.querySelectorAll('button, [role="button"], input[type="submit"]')).map(btn => ({
      tagName: btn.tagName,
      text: btn.innerText.trim(),
      className: btn.className,
      style: {
        backgroundColor: window.getComputedStyle(btn).backgroundColor,
        color: window.getComputedStyle(btn).color,
        transform: window.getComputedStyle(btn).transform
      }
    }));

    // Find links and interactive pills
    const links = Array.from(section.querySelectorAll('a')).map(a => ({
      href: a.href,
      text: a.innerText.trim(),
      className: a.className
    }));

    // Find any clocks or dynamic times
    const allTextNodes = [];
    const walker = document.createTreeWalker(section, NodeFilter.SHOW_TEXT);
    let node;
    while (node = walker.nextNode()) {
      const text = node.textContent.trim();
      if (text.length > 0 && (text.includes(':') || text.includes('GMT') || text.includes('AM') || text.includes('PM') || text.includes('Oslo') || text.includes('Local'))) {
        allTextNodes.push(text);
      }
    }

    return { inputs, buttons, links, timeTexts: allTextNodes };
  });

  console.log("Contact Telemetry Initial:", JSON.stringify(telemetry, null, 2));

  // Test button hover
  const btnSelector = '.framer-1crgpka button, .framer-1crgpka [role="button"], .framer-1crgpka input[type="submit"], .framer-1crgpka .framer-SNLhH, .framer-1crgpka .framer-1h6d92w';
  const btnExists = await page.$(btnSelector);
  if (btnExists) {
    const beforeHover = await btnExists.evaluate(el => ({
      bg: window.getComputedStyle(el).backgroundColor,
      color: window.getComputedStyle(el).color,
      transform: window.getComputedStyle(el).transform
    }));
    await btnExists.hover();
    await page.waitForTimeout(500);
    const afterHover = await btnExists.evaluate(el => ({
      bg: window.getComputedStyle(el).backgroundColor,
      color: window.getComputedStyle(el).color,
      transform: window.getComputedStyle(el).transform
    }));
    console.log("Submit Button Hover Telemetry:", { beforeHover, afterHover });
  }

  // Test input focus
  const firstInput = await page.$('.framer-1crgpka input, .framer-1crgpka textarea');
  if (firstInput) {
    const beforeFocus = await firstInput.evaluate(el => ({
      border: window.getComputedStyle(el).border,
      outline: window.getComputedStyle(el).outline,
      boxShadow: window.getComputedStyle(el).boxShadow
    }));
    await firstInput.focus();
    await page.waitForTimeout(300);
    const afterFocus = await firstInput.evaluate(el => ({
      border: window.getComputedStyle(el).border,
      outline: window.getComputedStyle(el).outline,
      boxShadow: window.getComputedStyle(el).boxShadow
    }));
    console.log("Input Focus Telemetry:", { beforeFocus, afterFocus });
  }

  await browser.close();
}

probeContactTelemetry().catch(console.error);
