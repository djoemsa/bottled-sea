import fs from 'fs';
const html = fs.readFileSync('library/neiden/contact-form/preview.html', 'utf8');

const regex = /<([a-z0-9]+)[^>]*class="([^"]*)"[^>]*style="([^"]*opacity:\s*0[^"]*)"/gi;
let m;
while ((m = regex.exec(html)) !== null) {
  console.log('Tag:', m[1], 'Class:', m[2], 'Style:', m[3]);
}
