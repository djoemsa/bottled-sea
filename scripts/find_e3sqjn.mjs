import fs from "fs";

const file = "mirrors/neiden_lossless/cdn/framerusercontent.com/sites/5jh5M3MGcAlQTTsDKESN29/2uQbRrDtoxfE3UZHZ-2wgMSI-vEbDwSP3FN7xx0FUAc.DVuEzT9_.mjs";
const content = fs.readFileSync(file, "utf8");

let idx = 0;
while ((idx = content.indexOf('e3sqjn', idx)) !== -1) {
  console.log(`Found e3sqjn at ${idx}:`);
  console.log(content.slice(Math.max(0, idx - 100), Math.min(content.length, idx + 200)));
  idx += 'e3sqjn'.length;
}
