import fs from 'fs';
const code = fs.readFileSync('mirrors/neiden_lossless/cdn/framerusercontent.com/sites/5jh5M3MGcAlQTTsDKESN29/UgROJz0ib.DK70P7C9.mjs', 'utf8');

const idx = code.indexOf('framer-ko2nte');
if (idx !== -1) {
  console.log(code.slice(idx, idx + 2500));
}
