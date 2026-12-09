import fs from 'fs';
const code = fs.readFileSync('mirrors/neiden_lossless/cdn/framerusercontent.com/sites/5jh5M3MGcAlQTTsDKESN29/script_main.CY4E0CFi.mjs', 'utf8');

const idx = code.indexOf('framer-KVoCx');
console.log('Index framer-KVoCx:', idx);
if (idx !== -1) {
  console.log('Snippet around framer-KVoCx:');
  console.log(code.slice(idx, idx + 2500));
}
