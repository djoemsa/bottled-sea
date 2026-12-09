import fs from 'fs';
const code = fs.readFileSync('mirrors/neiden_lossless/cdn/framerusercontent.com/sites/5jh5M3MGcAlQTTsDKESN29/script_main.CY4E0CFi.mjs', 'utf8');

const idx = code.indexOf('v6idnl');
console.log('Index v6idnl:', idx);
if (idx !== -1) {
  console.log('Snippet around v6idnl:');
  console.log(code.slice(Math.max(0, idx - 200), idx + 2000));
}

const idxRk = code.indexOf('rk0fkn');
console.log('Index rk0fkn:', idxRk);
if (idxRk !== -1) {
  console.log('Snippet around rk0fkn:');
  console.log(code.slice(Math.max(0, idxRk - 200), idxRk + 2000));
}
