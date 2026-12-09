import fs from "fs";

const file = "mirrors/neiden_lossless/cdn/framerusercontent.com/sites/5jh5M3MGcAlQTTsDKESN29/2uQbRrDtoxfE3UZHZ-2wgMSI-vEbDwSP3FN7xx0FUAc.DVuEzT9_.mjs";
const content = fs.readFileSync(file, "utf8");

const regex = /\bzp\b/g;
let m;
let count = 0;
while ((m = regex.exec(content)) !== null && count < 10) {
  console.log(`Found zp at index ${m.index}:`);
  console.log(content.slice(Math.max(0, m.index - 80), Math.min(content.length, m.index + 120)));
  count++;
}
