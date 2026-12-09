import fs from "fs";

const file = "mirrors/neiden_lossless/cdn/framerusercontent.com/sites/5jh5M3MGcAlQTTsDKESN29/2uQbRrDtoxfE3UZHZ-2wgMSI-vEbDwSP3FN7xx0FUAc.DVuEzT9_.mjs";
const content = fs.readFileSync(file, "utf8");

let idx = 0;
while ((idx = content.indexOf('Np', idx)) !== -1) {
  const snippet = content.slice(Math.max(0, idx - 40), Math.min(content.length, idx + 60));
  if (snippet.includes('var Np') || snippet.includes('let Np') || snippet.includes('function Np') || snippet.includes('Np=') || snippet.includes('as Np')) {
    console.log(`Found Np declaration at ${idx}:`);
    console.log(content.slice(Math.max(0, idx - 100), Math.min(content.length, idx + 300)));
  }
  idx += 2;
}
