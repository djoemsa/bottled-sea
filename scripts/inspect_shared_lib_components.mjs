import fs from "fs";

const file = "mirrors/neiden_lossless/cdn/framerusercontent.com/sites/5jh5M3MGcAlQTTsDKESN29/shared-lib.D4E_c5XX.mjs";
const content = fs.readFileSync(file, "utf8");

['framer-dD0qv', 'framer-FH20t'].forEach(cls => {
  let idx = 0;
  while ((idx = content.indexOf(cls, idx)) !== -1) {
    console.log(`\n=== Occurrence of ${cls} at pos ${idx} ===`);
    console.log(content.slice(Math.max(0, idx - 200), Math.min(content.length, idx + 400)));
    idx += cls.length;
  }
});
