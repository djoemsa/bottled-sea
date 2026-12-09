import fs from 'fs';
const html = fs.readFileSync('library/neiden/contact-form/preview.html', 'utf8');

const bodyIdx = html.indexOf('<body>');
const idx = html.indexOf('c-104x0p1', bodyIdx);
if (idx !== -1) {
  console.log(html.slice(idx - 100, idx + 2500));
}
