import { execSync } from "child_process";
import fs from "fs";
import path from "path";

const components = [
  { name: "hero", script: "scripts/verify_hero_preview.mjs" },
  { name: "hello", script: "scripts/verify_hello_preview.mjs" },
  { name: "services", script: "scripts/verify_services_preview.mjs" },
  { name: "portfolio", script: "scripts/verify_portfolio_preview.mjs" },
  { name: "strategy", script: "scripts/verify_strategy_preview.mjs" },
  { name: "reviews", script: "scripts/verify_reviews_preview.mjs" },
  { name: "features", script: "scripts/verify_features_preview.mjs" },
  { name: "pricing", script: "scripts/verify_pricing_preview.mjs" },
  { name: "timeline", script: "scripts/verify_timeline_preview.mjs" },
  { name: "facts", script: "scripts/verify_facts_preview.mjs" },
  { name: "our-team", script: "scripts/verify_our_team_preview.mjs" },
  { name: "quote", script: "scripts/verify_quote_preview.mjs" },
  { name: "faq", script: "scripts/verify_faq_preview.mjs" },
  { name: "blog-posts", script: "scripts/verify_blog_posts_preview.mjs" },
  { name: "subscribe", script: "scripts/verify_subscribe_preview.mjs" },
  { name: "contact-form", script: "scripts/verify_contact_form_preview.mjs" },
  { name: "navbar", script: "scripts/verify_navbar_preview.mjs" },
  { name: "footer", script: "scripts/verify_footer_preview.mjs" }
];

console.log("==================================================");
console.log("NEIDEN FULL LIBRARY PARITY VERIFICATION SUITE");
console.log("==================================================");

let passedCount = 0;
const results = [];

for (const comp of components) {
  process.stdout.write(`Testing [${comp.name.padEnd(14)}] ... `);
  try {
    const out = execSync(`node "${comp.script}"`, { stdio: "pipe" }).toString();
    console.log("PASS ✓");
    passedCount++;
    results.push({ name: comp.name, status: "PASS" });
  } catch (err) {
    console.log("FAIL ✗");
    console.error(err.stderr ? err.stderr.toString() : err.message);
    results.push({ name: comp.name, status: "FAIL" });
  }
}

console.log("==================================================");
console.log(`Results: ${passedCount} / ${components.length} components 100% PASSED`);
console.log("==================================================");

if (passedCount !== components.length) {
  process.exit(1);
}
