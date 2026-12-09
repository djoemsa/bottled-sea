import fs from 'fs';
const html = fs.readFileSync('library/neiden/contact-form/preview.html', 'utf8');

const idx = html.indexOf('c-104x0p1');
if (idx !== -1) {
  console.log(html.slice(idx, idx + 2000));
}
