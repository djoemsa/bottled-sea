import { createRequire } from "module";
const require = createRequire(import.meta.url);
const path = require("path");
const { chromium } = require("C:/Users/LENOVO/AppData/Roaming/npm/node_modules/@playwright/mcp/node_modules/playwright");

async function verifyNavbarPreview() {
  const browser = await chromium.launch({
    headless: true,
    executablePath: "C:/Users/LENOVO/AppData/Local/ms-playwright/chromium-1248/chrome-win64/chrome.exe"
  });

  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const previewPath = "file:///" + path.resolve("library/neiden/navbar/preview.html").replace(/\\/g, "/");

  console.log("Navigating to:", previewPath);
  await page.goto(previewPath, { waitUntil: "domcontentloaded", timeout: 15000 });
  await page.waitForTimeout(1000);

  // 1. Verify Nav Links & Counter Badge
  const navData = await page.evaluate(() => {
    const links = Array.from(document.querySelectorAll('.c-rk0fkn, a.c-rk0fkn')).map(l => l.innerText.trim());
    const counter = document.querySelector('.c-1dqw21x p, .c-1dqw21x');
    return {
      linkCount: links.length,
      sampleLinks: links.slice(0, 3),
      counterText: counter ? counter.innerText.trim() : null
    };
  });
  console.log("1. Nav Data Telemetry:", navData);
  if (navData.linkCount < 3 || navData.counterText !== '35') {
    throw new Error("Nav links or Projects counter badge missing");
  }

  // 2. Verify Nav Link Text Roller on Hover
  const projectsLink = await page.$('.c-a8nqai .c-OnR3W, .c-a8nqai a.c-rk0fkn');
  if (!projectsLink) throw new Error("Projects nav link not found");

  const beforeRoll = await projectsLink.evaluate(el => {
    const p = el.querySelector('.c-10wnf8t');
    const h = el.querySelector('.c-7sipoj');
    return {
      pTransform: p ? window.getComputedStyle(p).transform : null,
      pOpacity: p ? window.getComputedStyle(p).opacity : null,
      hTransform: h ? window.getComputedStyle(h).transform : null,
      hOpacity: h ? window.getComputedStyle(h).opacity : null
    };
  });

  await projectsLink.hover();
  await page.waitForTimeout(400);

  const afterRoll = await projectsLink.evaluate(el => {
    const p = el.querySelector('.c-10wnf8t');
    const h = el.querySelector('.c-7sipoj');
    return {
      pTransform: p ? window.getComputedStyle(p).transform : null,
      pOpacity: p ? window.getComputedStyle(p).opacity : null,
      hTransform: h ? window.getComputedStyle(h).transform : null,
      hOpacity: h ? window.getComputedStyle(h).opacity : null
    };
  });
  console.log("2. Nav Link Text Roll Telemetry:", { beforeRoll, afterRoll });

  if (afterRoll.hOpacity !== '1' || afterRoll.pOpacity !== '0') {
    throw new Error("Text roller failed to animate hover state: " + JSON.stringify(afterRoll));
  }

  // 3. Verify Logo Hover
  const logo = await page.$('.c-6z3xsa a.c-0xI4e');
  if (logo) {
    await logo.hover();
    await page.waitForTimeout(300);
    const logoTransform = await logo.evaluate(el => window.getComputedStyle(el).transform);
    console.log("3. Logo Hover Transform:", logoTransform);
    if (!logoTransform || logoTransform === 'none') {
      throw new Error("Logo scale failed on hover");
    }
  }

  // 4. Verify Hamburger Drawer Toggle
  const hamburgerBtn = await page.$('.c-7hgqpq .c-R5ksj');
  if (!hamburgerBtn) throw new Error("Hamburger button not found");

  await hamburgerBtn.click();
  await page.waitForTimeout(500);

  const drawerState = await page.evaluate(() => {
    const drawer = document.querySelector('.c-1ne0ogn .c-j2JSb');
    const inner = document.querySelector('.c-1ne0ogn .c-1ectawo');
    return {
      drawerName: drawer ? drawer.dataset.name : null,
      innerOpacity: inner ? window.getComputedStyle(inner).opacity : null
    };
  });
  console.log("4. Hamburger Drawer Open Telemetry:", drawerState);
  if (drawerState.drawerName !== 'Open' || drawerState.innerOpacity !== '1') {
    throw new Error("Drawer failed to open on hamburger click: " + JSON.stringify(drawerState));
  }

  // 5. Verify Drawer CTA Button Hover
  const drawerBtn = await page.$('.c-1yw9u56 .c-iUlh2');
  if (drawerBtn) {
    await drawerBtn.hover();
    await page.waitForTimeout(400);

    const drawerBtnHover = await drawerBtn.evaluate(btn => {
      const link = btn.querySelector('a.c-1g5vs1s') || btn;
      const arrow = btn.querySelector('.c-6idv9f');
      return {
        bg: window.getComputedStyle(link).backgroundColor,
        arrowTransform: arrow ? window.getComputedStyle(arrow).transform : null
      };
    });
    console.log("5. Drawer CTA Button Hover Telemetry:", drawerBtnHover);
    if (drawerBtnHover.bg !== 'rgb(240, 43, 66)') {
      throw new Error("Drawer CTA button failed to turn Brand Red on hover: " + drawerBtnHover.bg);
    }
  }

  console.log("All Navbar Verifications 100% PASSED!");
  await browser.close();
}

verifyNavbarPreview().catch(err => {
  console.error("Verification FAILED:", err);
  process.exit(1);
});
