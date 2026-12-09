import fs from "fs";

const file = "mirrors/neiden_lossless/cdn/framerusercontent.com/sites/5jh5M3MGcAlQTTsDKESN29/shared-lib.D4E_c5XX.mjs";
const content = fs.readFileSync(file, "utf8");

let idx = content.indexOf('framer-FH20t');
if (idx !== -1) {
  console.log(content.slice(Math.max(0, idx - 100), Math.min(content.length, idx + 500)));
}
