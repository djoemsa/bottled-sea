import fs from 'fs';
const code = fs.readFileSync('mirrors/neiden_lossless/cdn/framerusercontent.com/sites/5jh5M3MGcAlQTTsDKESN29/script_main.CY4E0CFi.mjs', 'utf8');

const idx = code.indexOf('framer-OnR3W');
console.log('Index framer-OnR3W:', idx);
if (idx !== -1) {
  console.log('Snippet around framer-OnR3W:');
  console.log(code.slice(idx, idx + 3000));
}

// Also check variant or hover rules for OnR3W
const idxHover = code.indexOf('framer-rk0fkn:hover');
console.log('idxHover:', idxHover);
if (idxHover !== -1) {
  console.log(code.slice(idxHover, idxHover + 500));
}
