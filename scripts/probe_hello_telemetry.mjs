import { createRequire } from "module";
const require = createRequire(import.meta.url);
const { chromium } = require("C:/Users/LENOVO/AppData/Roaming/npm/node_modules/@playwright/mcp/node_modules/playwright");
import fs from "fs";

async function probeHello() {
  console.log("=== PROBING HELLO SECTION TELEMETRY ===");
  const browser = await chromium.launch({
    headless: true,
    executablePath: "C:/Users/LENOVO/AppData/Local/ms-playwright/chromium-1248/chrome-win64/chrome.exe"
  });

  const context = await browser.newContext({
    viewport: { width: 1440, height: 900 },
    userAgent: "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
  });
  const page = await context.newPage();

  await page.goto("http://localhost:8080/", { waitUntil: "domcontentloaded", timeout: 15000 });
  await page.waitForTimeout(3000);

  const sectionLocator = page.locator('section[data-name="Hello"], section.framer-e3sqjn').first();
  const exists = await sectionLocator.count() > 0;
  console.log("Found Hello section:", exists);

  if (!exists) {
    await browser.close();
    return;
  }

  // Scroll Hello into view to trigger whileInView / enter animations
  console.log("Scrolling Hello section into view...");
  await sectionLocator.scrollIntoViewIfNeeded();
  await page.waitForTimeout(1000);

  const data = await sectionLocator.evaluate(el => {
    // 1. Get outer HTML snippet
    const tag = el.tagName;
    const className = el.className;
    
    // 2. Discover all interactive/animated children
    const allDescendants = Array.from(el.querySelectorAll('*'));
    const animatedDescendants = allDescendants.filter(child => {
      const anims = child.getAnimations ? child.getAnimations() : [];
      return anims.length > 0;
    }).map(child => ({
      tag: child.tagName,
      className: child.className,
      name: child.getAttribute('data-name') || child.getAttribute('data-framer-name'),
      animations: child.getAnimations().map(a => ({
        playState: a.playState,
        currentTime: a.currentTime,
        effect: a.effect ? {
          duration: a.effect.getTiming ? a.effect.getTiming().duration : null,
          delay: a.effect.getTiming ? a.effect.getTiming().delay : null,
          iterations: a.effect.getTiming ? a.effect.getTiming().iterations : null,
          easing: a.effect.getTiming ? a.effect.getTiming().easing : null
        } : null
      }))
    }));

    // 3. Inspect text components, links, buttons, images
    const interactiveElements = Array.from(el.querySelectorAll('a, button, [tabindex], [data-framer-name]')).map(elem => {
      const computed = window.getComputedStyle(elem);
      return {
        tag: elem.tagName,
        name: elem.getAttribute('data-name') || elem.getAttribute('data-framer-name'),
        className: elem.className,
        cursor: computed.cursor,
        transition: computed.transition,
        transform: computed.transform,
        opacity: computed.opacity,
        color: computed.color,
        backgroundColor: computed.backgroundColor
      };
    });

    // 4. Look for video / canvas / SVG transforms / 3D elements
    const mediaElements = Array.from(el.querySelectorAll('video, canvas, svg, img')).map(m => ({
      tag: m.tagName,
      src: m.src || m.getAttribute('src'),
      style: m.getAttribute('style'),
      className: m.className
    }));

    return {
      className,
      animatedCount: animatedDescendants.length,
      animatedDescendants,
      interactiveElements,
      mediaElements
    };
  });

  console.log("Telemetry captured:", JSON.stringify(data, null, 2));
  fs.writeFileSync("library/neiden/hello/hello.telemetry.json", JSON.stringify(data, null, 2));

  await browser.close();
}

probeHello().catch(err => {
  console.error("Probe error:", err);
  process.exit(1);
});
