import fs from "fs";

const file = "mirrors/neiden_lossless/cdn/framerusercontent.com/sites/5jh5M3MGcAlQTTsDKESN29/2uQbRrDtoxfE3UZHZ-2wgMSI-vEbDwSP3FN7xx0FUAc.DVuEzT9_.mjs";
const content = fs.readFileSync(file, "utf8");

let idx = content.indexOf('framer-kleuev');
console.log("Index of framer-kleuev:", idx);
if (idx !== -1) {
  console.log(content.slice(idx, idx + 4500));
}
