import fs from 'fs';

const file = 'mirrors/neiden_lossless/cdn/framerusercontent.com/sites/5jh5M3MGcAlQTTsDKESN29/J2n5L90bP.BFGNktP5.mjs';
const content = fs.readFileSync(file, 'utf8');

console.log(content.slice(3000, 7500));
