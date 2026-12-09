import fs from 'fs';
import path from 'path';

const dir = 'mirrors/neiden_lossless/cdn/framerusercontent.com/sites/5jh5M3MGcAlQTTsDKESN29';
const files = fs.readdirSync(dir);

for (const file of files) {
  if (!file.endsWith('.mjs')) continue;
  const content = fs.readFileSync(path.join(dir, file), 'utf8');
  if (content.includes('1crgpka') || content.includes('framer-1crgpka')) {
    console.log('Found 1crgpka in:', file);
  }
  if (content.includes('START CONVERSATION') || content.includes('Dronningens Gate 15')) {
    console.log('Found text in:', file);
  }
}
