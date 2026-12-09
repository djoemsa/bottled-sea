import fs from "fs";

const file = "mirrors/neiden_lossless/cdn/framerusercontent.com/sites/5jh5M3MGcAlQTTsDKESN29/2uQbRrDtoxfE3UZHZ-2wgMSI-vEbDwSP3FN7xx0FUAc.DVuEzT9_.mjs";
const content = fs.readFileSync(file, "utf8");

// Search for scroll transforms near the Hello section
const helloIdx = content.indexOf('"framer-e3sqjn"');
console.log("Index of framer-e3sqjn:", helloIdx);

if (helloIdx !== -1) {
  // Let's print 1500 chars before and after
  console.log(content.slice(Math.max(0, helloIdx - 500), Math.min(content.length, helloIdx + 1500)));
}
