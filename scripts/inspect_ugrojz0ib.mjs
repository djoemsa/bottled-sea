import fs from 'fs';
const file = 'mirrors/neiden_lossless/cdn/framerusercontent.com/sites/5jh5M3MGcAlQTTsDKESN29/UgROJz0ib.DK70P7C9.mjs';
const code = fs.readFileSync(file, 'utf8');

console.log('Size:', code.length);

// Look for component names, animations, variants, hooks
const variants = code.match(/variants\s*=\s*\{[\s\S]*?\};/g) || [];
console.log('Variants count:', variants.length);
if (variants.length > 0) {
  console.log('First variant snippet:', variants[0].slice(0, 300));
}

// Look for transition definitions
const transitions = code.match(/transition\s*:\s*\{[\s\S]*?\}/g) || [];
console.log('Transitions found:', transitions.slice(0, 5));

// Look for buttons and inputs
const buttonMatches = code.match(/START CONVERSATION[\s\S]{0,500}/g) || [];
console.log('START CONVERSATION context:', buttonMatches);

// Look for clock / time
const timeMatches = code.match(/Local time[\s\S]{0,300}/g) || [];
console.log('Time matches:', timeMatches);
