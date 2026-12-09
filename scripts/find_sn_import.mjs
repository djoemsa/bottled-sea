import fs from 'fs';
const code = fs.readFileSync('mirrors/neiden_lossless/cdn/framerusercontent.com/sites/5jh5M3MGcAlQTTsDKESN29/2uQbRrDtoxfE3UZHZ-2wgMSI-vEbDwSP3FN7xx0FUAc.DVuEzT9_.mjs', 'utf8');

// find all occurrences of Sn = or as Sn or Sn(
const matches = code.match(/[^;,\n]{0,80}\bSn\b[^;,\n]{0,80}/g) || [];
console.log('Total matches of Sn:', matches.length);
console.log(matches.slice(0, 10));
