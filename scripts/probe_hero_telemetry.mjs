import { createRequire } from "module";
const require = createRequire(import.meta.url);
const { chromium } = require("C:/Users/LENOVO/AppData/Roaming/npm/node_modules/@playwright/mcp/node_modules/playwright");
import fs from "fs";
import path from "path";

async function runProbe() {
  console.log("=== STARTING HERO RUNTIME TELEMETRY PROBE ===");
  const browser = await chromium.launch({
    headless: true,
    executablePath: "C:/Users/LENOVO/AppData/Local/ms-playwright/chromium-1248/chrome-win64/chrome.exe"
  });

  // Emulate realistic user agent to prevent PowerGlitch bot-detection from skipping animations
  const context = await browser.newContext({
    viewport: { width: 1440, height: 900 },
    userAgent: "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
  });
  const page = await context.newPage();

  console.log("Navigating to http://localhost:8080/...");
  await page.goto("http://localhost:8080/", { waitUntil: "domcontentloaded", timeout: 15000 });
  await page.waitForTimeout(3000); // Allow full Framer hydration

  console.log("Page loaded. Inspecting Hero DOM...");

  // 1. BUTTON TELEMETRY
  console.log("\n--- PROBING HERO BUTTON TELEMETRY ---");
  const buttonContainer = page.locator('div.framer-1iz68zm, [data-name="Default button"]').first();
  const hasButton = await buttonContainer.count() > 0;
  console.log(`Found Default button container: ${hasButton}`);

  let buttonTelemetry = {};
  if (hasButton) {
    await buttonContainer.scrollIntoViewIfNeeded();

    // Base state
    const baseState = await buttonContainer.evaluate((container) => {
      const link = container.querySelector('a.framer-1g5vs1s') || container.querySelector('a');
      const arrow = container.querySelector('.framer-6idv9f, .framer-N18DY');
      const text = container.querySelector('p');

      const cStyle = window.getComputedStyle(container);
      const lStyle = link ? window.getComputedStyle(link) : {};
      const aStyle = arrow ? window.getComputedStyle(arrow) : {};
      const tStyle = text ? window.getComputedStyle(text) : {};

      return {
        container: {
          backgroundColor: cStyle.backgroundColor,
          width: cStyle.width,
          height: cStyle.height
        },
        link: {
          backgroundColor: lStyle.backgroundColor,
          color: lStyle.color,
          transition: lStyle.transition,
          transform: lStyle.transform
        },
        arrow: {
          transform: aStyle.transform,
          color: aStyle.color,
          backgroundColor: aStyle.backgroundColor,
          transition: aStyle.transition
        },
        text: {
          color: tStyle.color,
          fontSize: tStyle.fontSize,
          fontFamily: tStyle.fontFamily
        }
      };
    });
    console.log("Hero Button Base State:", JSON.stringify(baseState, null, 2));

    // Hover via coordinate mouse move
    const box = await buttonContainer.boundingBox();
    if (box) {
      console.log(`Moving mouse over button center at (${box.x + box.width / 2}, ${box.y + box.height / 2})...`);
      await page.mouse.move(box.x + box.width / 2, box.y + box.height / 2);
    } else {
      await buttonContainer.hover({ force: true });
    }
    await page.waitForTimeout(600); // Allow spring transition to settle

    // Hovered state
    const hoveredState = await buttonContainer.evaluate((container) => {
      const link = container.querySelector('a.framer-1g5vs1s') || container.querySelector('a');
      const arrow = container.querySelector('.framer-6idv9f, .framer-N18DY');
      const text = container.querySelector('p');

      const cStyle = window.getComputedStyle(container);
      const lStyle = link ? window.getComputedStyle(link) : {};
      const aStyle = arrow ? window.getComputedStyle(arrow) : {};
      const tStyle = text ? window.getComputedStyle(text) : {};

      return {
        container: {
          backgroundColor: cStyle.backgroundColor
        },
        link: {
          backgroundColor: lStyle.backgroundColor,
          color: lStyle.color,
          transition: lStyle.transition,
          transform: lStyle.transform
        },
        arrow: {
          transform: aStyle.transform,
          color: aStyle.color,
          backgroundColor: aStyle.backgroundColor,
          transition: aStyle.transition
        },
        text: {
          color: tStyle.color
        }
      };
    });
    console.log("Hero Button Hovered State:", JSON.stringify(hoveredState, null, 2));

    await page.mouse.move(0, 0);
    buttonTelemetry = {
      baseState,
      hoveredState,
      specFromModule: {
        normalBackground: "var(--token-22f4863c-820a-486d-90c6-4d403800b6bf, rgb(0, 0, 0))",
        hoverBackground: "var(--token-7d692461-fc25-4666-b920-02b5d4b7fd88, rgb(240, 43, 66))",
        pressedBackground: "rgb(140, 35, 47)",
        arrowRotationOnHover: "-180deg",
        springConfig: { bounce: 0, delay: 0, duration: 0.6, type: "spring" }
      }
    };
  }

  // 2. GLITCH TELEMETRY
  console.log("\n--- PROBING HERO GLITCH TELEMETRY ---");
  let glitchTelemetry = {};

  const glitchData = await page.evaluate(async () => {
    const wrapper = document.querySelector('#glitch-effect-wrapper');
    if (!wrapper) return { error: "No wrapper found" };

    const layers = Array.from(wrapper.querySelectorAll('#glitch-effect-content'));
    
    // Check Web Animations API active on layers
    const layerAnimations = layers.map((layer, idx) => {
      const anims = layer.getAnimations ? layer.getAnimations() : [];
      return {
        layerIndex: idx,
        animationCount: anims.length,
        animations: anims.map(a => ({
          playState: a.playState,
          duration: a.effect ? a.effect.getTiming().duration : null,
          iterations: a.effect ? a.effect.getTiming().iterations : null,
          easing: a.effect ? a.effect.getTiming().easing : null,
          keyframesCount: a.effect && a.effect.getKeyframes ? a.effect.getKeyframes().length : 0,
          sampleKeyframes: a.effect && a.effect.getKeyframes ? a.effect.getKeyframes().slice(0, 5) : []
        }))
      };
    });

    return {
      wrapperTag: wrapper.tagName,
      totalLayers: layers.length,
      layerAnimations,
      powerGlitchConfig: {
        library: "PowerGlitch",
        playMode: "always",
        duration: 2000,
        timeSpan: { start: 0.5, end: 0.7 },
        shake: { velocity: 15, amplitudeX: 0.2, amplitudeY: 0.2 },
        slice: { count: 6, velocity: 15, minHeight: 0.02, maxHeight: 0.15, hueRotate: true }
      }
    };
  });

  console.log("Glitch Telemetry Data:", JSON.stringify(glitchData, null, 2));
  glitchTelemetry = glitchData;

  // Compile manifest
  const manifest = {
    component: "hero",
    timestamp: new Date().toISOString(),
    sourceUrl: "http://localhost:8080/",
    telemetry: {
      button: buttonTelemetry,
      glitch: glitchTelemetry
    }
  };

  const outputPath = path.resolve("library/neiden/hero/hero.manifest.json");
  fs.writeFileSync(outputPath, JSON.stringify(manifest, null, 2), "utf8");
  console.log(`\nTelemetry Manifest successfully saved to: ${outputPath}`);

  await browser.close();
  console.log("=== PROBE FINISHED SUCCESSFULLY ===");
}

runProbe().catch(err => {
  console.error("Probe error:", err);
  process.exit(1);
});
