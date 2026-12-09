import fs from "fs";

const file = "mirrors/neiden_lossless/cdn/framerusercontent.com/sites/5jh5M3MGcAlQTTsDKESN29/2uQbRrDtoxfE3UZHZ-2wgMSI-vEbDwSP3FN7xx0FUAc.DVuEzT9_.mjs";
const content = fs.readFileSync(file, "utf8");

const match = content.match(/import\s*\{[^}]*Np[^}]*\}\s*from\s*["'][^"']+["']/);
console.log("Import of Np:", match ? match[0] : "none");

// Also search for qh=z(Np) or similar
const m2 = content.match(/qh=z\(([^)]+)\)/);
console.log("qh=z:", m2 ? m2[0] : "none");

// find Np in the imports
const allImports = content.slice(0, 5000);
console.log("First imports:", allImports);
