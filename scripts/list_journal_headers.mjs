import fs from 'fs';
const text = fs.readFileSync('extraction_trials/extraction_journal.md', 'utf8');
const headers = text.match(/^##\s+.+$/gm) || [];
headers.forEach(h => console.log(h));
