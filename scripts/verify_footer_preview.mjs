import { createRequire } from "module";
const require = createRequire(import.meta.url);
const path = require("path");
const { chromium } = require("C:/Users/LENOVO/AppData/Roaming/npm/node_modules/@playwright/mcp/node_modules/playwright");

async function verifyFooterPreview() {
  const browser = await chromium.launch({
    headless: true,
    executablePath: "C:/Users/LENOVO/AppData/Local/ms-playwright/chromium-1248/chrome-win64/chrome.exe"
  });

  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const previewPath = "file:///" + path.resolve("library/neiden/footer/preview.html").replace(/\\/g, "/");

  console.log("Navigating to:", previewPath);
  await page.goto(previewPath, { waitUntil: "domcontentloaded", timeout: 15000 });
  await page.waitForTimeout(1000);

  // 1. Verify Footer Nav Links & Projects Counter Badge
  const footerData = await page.evaluate(() => {
    const links = Array.from(document.querySelectorAll('a.c-KVoCx, .c-KVoCx')).map(l => l.innerText.trim());
    const counter = document.querySelector('.c-epefxb p, .c-epefxb');
    return {
      linkCount: links.length,
      sampleLinks: links.slice(0, 4),
      counterText: counter ? counter.innerText.trim() : null
    };
  });
  console.log("1. Footer Nav Telemetry:", footerData);
  if (footerData.linkCount < 4 || footerData.counterText !== '15') {
    throw new Error("Footer nav links or Projects counter badge missing");
  }

  // 2. Verify Footer Link Text Roller on Hover
  const aboutLink = await page.$('a.c-KVoCx');
  if (!aboutLink) throw new Error("About studio footer link not found");

  const beforeRoll = await aboutLink.evaluate(el => {
    const p = el.querySelector('.c-yqlcp8');
    const h = el.querySelector('.c-1eqdclh');
    return {
      pTransform: p ? window.getComputedStyle(p).transform : null,
      pOpacity: p ? window.getComputedStyle(p).opacity : null,
      hTransform: h ? window.getComputedStyle(h).transform : null,
      hOpacity: h ? window.getComputedStyle(h).opacity : null
    };
  });

  await aboutLink.hover();
  await page.waitForTimeout(400);

  const afterRoll = await aboutLink.evaluate(el => {
    const p = el.querySelector('.c-yqlcp8');
    const h = el.querySelector('.c-1eqdclh');
    return {
      pTransform: p ? window.getComputedStyle(p).transform : null,
      pOpacity: p ? window.getComputedStyle(p).opacity : null,
      hTransform: h ? window.getComputedStyle(h).transform : null,
      hOpacity: h ? window.getComputedStyle(h).opacity : null
    };
  });
  console.log("2. Footer Link Text Roll Telemetry:", { beforeRoll, afterRoll });

  if (afterRoll.hOpacity !== '1' || afterRoll.pOpacity !== '0') {
    throw new Error("Footer text roller failed on hover: " + JSON.stringify(afterRoll));
  }

  // 3. Verify "built around clarity" Staggered Unblur
  const clarityStatus = await page.evaluate(() => {
    const firstLetter = document.querySelector('.c-1fnwv2y span > span');
    return {
      filter: firstLetter ? window.getComputedStyle(firstLetter).filter : null,
      opacity: firstLetter ? window.getComputedStyle(firstLetter).opacity : null
    };
  });
  console.log("3. Clarity Unblur Telemetry:", clarityStatus);
  if (clarityStatus.opacity !== '1') {
    throw new Error("Clarity letters unblur failed");
  }

  // 4. Verify Avatar Hover Interaction
  const avatarCard = await page.$('.c-3OLPC');
  if (avatarCard) {
    await avatarCard.hover();
    await page.waitForTimeout(300);
    const imgTransform = await page.evaluate(() => {
      const img = document.querySelector('.c-3OLPC .c-1k9d84g img');
      return img ? window.getComputedStyle(img).transform : null;
    });
    console.log("4. Avatar Hover Transform:", imgTransform);
    if (!imgTransform || imgTransform === 'none') {
      throw new Error("Avatar scale failed on hover");
    }
  }

  // 5. Verify Legal Links Hover (Brand Red)
  const legalLink = await page.$('.c-i9q3ga a');
  if (legalLink) {
    await legalLink.hover();
    await page.waitForTimeout(300);
    const legalColor = await legalLink.evaluate(el => window.getComputedStyle(el).color);
    console.log("5. Legal Link Hover Color:", legalColor);
    if (legalColor !== 'rgb(240, 43, 66)') {
      throw new Error("Legal link failed to turn Brand Red on hover: " + legalColor);
    }
  }

  console.log("All Footer Verifications 100% PASSED!");
  await browser.close();
}

verifyFooterPreview().catch(err => {
  console.error("Verification FAILED:", err);
  process.exit(1);
});
