import fs from 'fs';
const file = 'mirrors/neiden_lossless/cdn/framerusercontent.com/sites/5jh5M3MGcAlQTTsDKESN29/2uQbRrDtoxfE3UZHZ-2wgMSI-vEbDwSP3FN7xx0FUAc.DVuEzT9_.mjs';
const code = fs.readFileSync(file, 'utf8');

const idx = code.indexOf('1crgpka');
console.log('Index:', idx);
if (idx !== -1) {
  console.log('Snippet around 1crgpka:');
  console.log(code.slice(Math.max(0, idx - 400), idx + 800));
}
