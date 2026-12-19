const fs = require("fs");
const path = require("path");

const root = path.resolve(__dirname, "..");
const vendorDir = path.join(root, "renderer", "vendor");
fs.mkdirSync(vendorDir, { recursive: true });

const copies = [
  {
    src: path.join(root, "node_modules", "lucide", "dist", "umd", "lucide.min.js"),
    dst: path.join(vendorDir, "lucide.min.js"),
  },
  {
    src: path.join(root, "node_modules", "chart.js", "dist", "chart.umd.js"),
    dst: path.join(vendorDir, "chart.umd.min.js"),
  },
];

for (const { src, dst } of copies) {
  if (!fs.existsSync(src)) {
    throw new Error(`Missing vendor source: ${src}`);
  }
  fs.copyFileSync(src, dst);
  const kb = Math.round(fs.statSync(dst).size / 1024);
  console.log(`[vendor] copied ${path.basename(dst)} (${kb} KB)`);
}
