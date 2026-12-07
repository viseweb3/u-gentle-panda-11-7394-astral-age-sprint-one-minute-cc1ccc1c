import { copyFileSync, existsSync, mkdirSync, statSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

// Astral Age Sprint — main.ts (chunk 1/2)
// Copies the pre-rendered 8-still sheet (keyframes.jpg) to /output/entry.png.
const here = dirname(fileURLToPath(import.meta.url));
const outDir = process.env.MAKEFUN_OUTPUT_DIR ?? "/output";
const src = join(here, "keyframes.jpg");
if (!existsSync(src)) throw new Error(`missing sheet: ${src}`);
mkdirSync(outDir, { recursive: true });
const out = resolve(outDir, "entry.png");
copyFileSync(src, out);
console.log(out);
console.error(`sheet: ${statSync(out).size} bytes`);
