import fs from 'fs';
const html = fs.readFileSync('library/neiden/contact-form/preview.html', 'utf8');
const bodyStart = html.indexOf('<body');
console.log('Body snippet:');
console.log(html.slice(bodyStart, bodyStart + 3000));
