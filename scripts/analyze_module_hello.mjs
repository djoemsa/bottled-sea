import fs from "fs";

const file = "mirrors/neiden_lossless/cdn/framerusercontent.com/sites/5jh5M3MGcAlQTTsDKESN29/2uQbRrDtoxfE3UZHZ-2wgMSI-vEbDwSP3FN7xx0FUAc.DVuEzT9_.mjs";
const content = fs.readFileSync(file, "utf8");

console.log("File size:", content.length);

// Check for Framer effects and animation objects
const patterns = [
  /whileHover/g,
  /whileTap/g,
  /whileInView/g,
  /useScroll/g,
  /useTransform/g,
  /variants\s*:\s*\{[^}]+\}/g,
  /transition\s*:\s*\{[^}]+\}/g,
  /tokenization\s*:\s*["'][^"']+["']/g,
  /framer-1cua54h/g,
  /framer-1ym7bkv/g,
  /framer-dD0qv/g,
  /framer-FH20t/g
];

patterns.forEach(p => {
  const matches = content.match(p);
  console.log(`${p}: ${matches ? matches.length : 0} occurrences`);
});

// Find occurrences of framer-dD0qv and framer-FH20t
['framer-dD0qv', 'framer-FH20t', 'framer-1cua54h', 'framer-1ym7bkv'].forEach(cls => {
  const idx = content.indexOf(cls);
  if (idx !== -1) {
    console.log(`\n--- Snippet around ${cls} ---`);
    console.log(content.slice(Math.max(0, idx - 150), Math.min(content.length, idx + 350)));
  }
});
