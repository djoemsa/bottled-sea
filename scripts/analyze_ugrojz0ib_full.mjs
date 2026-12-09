import fs from 'fs';
const code = fs.readFileSync('mirrors/neiden_lossless/cdn/framerusercontent.com/sites/5jh5M3MGcAlQTTsDKESN29/UgROJz0ib.DK70P7C9.mjs', 'utf8');

// Find all imports in UgROJz0ib
const imports = code.match(/import\s+[^;]+from\s*["'][^"']+["']/g) || [];
console.log('Imports in UgROJz0ib:');
imports.forEach(i => console.log(' -', i));

// Find exports
const exports = code.match(/export\s+[^;]+;/g) || [];
console.log('Exports in UgROJz0ib:');
exports.forEach(e => console.log(' -', e));

// Look for motion or variants or whileHover
const motionProps = code.match(/whileHover|whileTap|animate|initial|variants|transition/g) || [];
console.log('Motion props count:', motionProps.length, new Set(motionProps));
