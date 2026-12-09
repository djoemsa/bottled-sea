import { createRequire } from "module";
const require = createRequire(import.meta.url);
const { chromium } = require("C:/Users/LENOVO/AppData/Roaming/npm/node_modules/@playwright/mcp/node_modules/playwright");

async function probeFooterTelemetry() {
  const browser = await chromium.launch({
    headless: true,
    executablePath: "C:/Users/LENOVO/AppData/Local/ms-playwright/chromium-1248/chrome-win64/chrome.exe"
  });

  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await page.goto("http://localhost:8080/", { waitUntil: "domcontentloaded", timeout: 15000 });
  await page.waitForTimeout(2000);

  // Scroll to footer at 28130px
  await page.evaluate(() => {
    window.scrollTo(0, 28500);
  });
  await page.waitForTimeout(1000);

  const footerData = await page.evaluate(() => {
    const footer = document.querySelector('footer') || document.querySelector('.framer-anvll') || document.querySelector('.framer-1mpzqvy-container');
    if (!footer) return { error: "Footer not found" };

    const links = Array.from(footer.querySelectorAll('a')).map(a => ({
      href: a.href,
      text: a.innerText.trim(),
      className: a.className,
      style: {
        color: window.getComputedStyle(a).color,
        fontSize: window.getComputedStyle(a).fontSize
      }
    }));

    const buttons = Array.from(footer.querySelectorAll('button, [role="button"], .framer-iUlh2')).map(b => ({
      text: b.innerText.trim(),
      className: b.className,
      style: {
        backgroundColor: window.getComputedStyle(b).backgroundColor,
        color: window.getComputedStyle(b).color
      }
    }));

    return {
      className: footer.className,
      style: {
        backgroundColor: window.getComputedStyle(footer).backgroundColor,
        height: window.getComputedStyle(footer).height
      },
      links,
      buttons
    };
  });

  console.log("Footer Telemetry Initial:", JSON.stringify(footerData, null, 2));

  // Test footer link hover
  const firstLink = await page.$('footer a, .framer-anvll a');
  if (firstLink) {
    const beforeHover = await firstLink.evaluate(el => ({
      text: el.innerText.trim(),
      color: window.getComputedStyle(el).color
    }));
    await firstLink.hover();
    await page.waitForTimeout(400);
    const afterHover = await firstLink.evaluate(el => ({
      text: el.innerText.trim(),
      color: window.getComputedStyle(el).color
    }));
    console.log("Footer Link Hover Telemetry:", { beforeHover, afterHover });
  }

  // Test button hover in footer if exists
  const footerBtn = await page.$('footer .framer-iUlh2, footer button, .framer-anvll .framer-iUlh2');
  if (footerBtn) {
    const btnBefore = await footerBtn.evaluate(el => ({
      bg: window.getComputedStyle(el).backgroundColor
    }));
    await footerBtn.hover();
    await page.waitForTimeout(400);
    const btnAfter = await footerBtn.evaluate(el => ({
      bg: window.getComputedStyle(el).backgroundColor
    }));
    console.log("Footer Button Hover Telemetry:", { btnBefore, btnAfter });
  }

  await browser.close();
}

probeFooterTelemetry().catch(console.error);
