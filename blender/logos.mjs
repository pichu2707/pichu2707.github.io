// Turns blender/logos/*.svg into the PNGs painted on the kitchen jars, centred.
// Run from the project root: node blender/logos.mjs
import { readdirSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import sharp from 'sharp'; // comes with Astro

const dir = fileURLToPath(new URL('./logos/', import.meta.url));
const background = { r: 0, g: 0, b: 0, alpha: 0 };

for (const file of readdirSync(dir).filter((name) => name.endsWith('.svg'))) {
	const drawing = await sharp(dir + file, { density: 144 }).trim().toBuffer();
	await sharp(drawing)
		.resize(480, 480, { fit: 'contain', background })
		.extend({ top: 16, bottom: 16, left: 16, right: 16, background })
		.png()
		.toFile(dir + file.replace('.svg', '.png'));
}
