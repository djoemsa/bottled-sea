import fs from "fs";

const html = fs.readFileSync("library/neiden/portfolio/preview.html", "utf8");
console.log("HTML length:", html.length);

const dataNames = [...new Set(html.match(/data-name="[^"]+"/g) || [])];
console.log("Data names:", dataNames);

// Check buttons and links
const links = html.match(/<a[^>]+>[\s\S]*?<\/a>/g) || [];
console.log("Found links count:", links.length);
links.forEach((l, i) => {
  const text = l.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
  const cls = l.match(/class="([^"]+)"/)?.[1] || '';
  console.log(`Link ${i}: [${text}] cls=${cls.slice(0, 40)}`);
});

const idx = html.indexOf('data-name="Showreel"');
if (idx !== -1) {
  console.log("Showreel section snippet:\n", html.slice(idx, idx + 2000));
}

// Check if video element is present
const videos = html.match(/<video[^>]*>[\s\S]*?<\/video>/g) || [];
console.log("Videos count:", videos.length);
videos.forEach((v, i) => console.log(`Video ${i}:`, v.slice(0, 200)));

