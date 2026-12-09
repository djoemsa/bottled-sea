import fs from "fs";

const file = "mirrors/neiden_lossless/cdn/framerusercontent.com/sites/5jh5M3MGcAlQTTsDKESN29/2uQbRrDtoxfE3UZHZ-2wgMSI-vEbDwSP3FN7xx0FUAc.DVuEzT9_.mjs";
const content = fs.readFileSync(file, "utf8");

let idx = 0;
while ((idx = content.indexOf('framer-1ym7bkv', idx)) !== -1) {
  console.log(`\n=== Match at ${idx} ===`);
  console.log(content.slice(Math.max(0, idx - 300), Math.min(content.length, idx + 400)));
  idx += 'framer-1ym7bkv'.length;
}
