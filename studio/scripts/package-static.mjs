import { cp, mkdir, rm, access } from "node:fs/promises";
import { fileURLToPath } from "node:url";

const source = fileURLToPath(new URL("../out/", import.meta.url));
const destination = fileURLToPath(new URL("../../raugen_audio_editing/web/", import.meta.url));
await access(`${source}/index.html`);
await rm(destination, { recursive: true, force: true });
await mkdir(destination, { recursive: true });
await cp(source, destination, { recursive: true });
console.log(`Packed the studio UI into ${destination}`);
