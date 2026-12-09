import fs from "fs";

const file = "mirrors/neiden_lossless/cdn/framerusercontent.com/sites/5jh5M3MGcAlQTTsDKESN29/2uQbRrDtoxfE3UZHZ-2wgMSI-vEbDwSP3FN7xx0FUAc.DVuEzT9_.mjs";
const content = fs.readFileSync(file, "utf8");

// Search for zp import or definition
const match = content.match(/import\s*\{[^}]*zp[^}]*\}\s*from\s*["'][^"']+["']/);
console.log("Import of zp:", match ? match[0] : "none");

if (!match) {
  let idx = content.indexOf('zp=');
  if (idx !== -1) {
    console.log("Definition of zp:", content.slice(idx - 100, idx + 300));
  } else {
    // search for var zp or const zp
    const m2 = content.match(/var\s+zp\s*=|const\s+zp\s*=/);
    console.log("var/const zp:", m2 ? m2[0] : "none");
  }
}
