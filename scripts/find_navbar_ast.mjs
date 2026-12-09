import fs from 'fs';
import path from 'path';

const dir = 'mirrors/neiden_lossless/cdn/framerusercontent.com/sites/5jh5M3MGcAlQTTsDKESN29';
const files = fs.readdirSync(dir);

for (const file of files) {
  if (!file.endsWith('.mjs')) continue;
  const content = fs.readFileSync(path.join(dir, file), 'utf8');
  if (content.includes('v6idnl') || content.includes('framer-v6idnl') || content.includes('rk0fkn')) {
    console.log('Found Navbar class in:', file);
  }
  if (content.includes('Header menu') || content.includes('Navbar 1200')) {
    console.log('Found Header menu / Navbar 1200 in:', file);
  }
}
