// El rollo de papel: cada hoja es un proyecto.
// Los proyectos salen del HTML: un <dialog data-title data-tech> con su <img> por hoja, dentro de #rollo.
import * as THREE from 'three';
import { createFlush, playCut } from './sounds';

const WIDTH = 0.2; // metros
const SHEET = 0.26; // alto de una hoja
const RADIUS = 0.102;
const FLOOR = 0.012;
const OVER_ROLL = (RADIUS * Math.PI) / 2; // papel que se ve sobre el rollo antes de caer
const STEPS = 200;

// `turn` es el giro del rollo: con 0, el papel cae por el lado +x
export function createPaperRoll(
	scene: THREE.Scene,
	camera: THREE.Camera,
	roll: THREE.Object3D,
	turn = 0,
) {
	const section = document.querySelector<HTMLElement>('#rollo');
	const dialogs = [...document.querySelectorAll<HTMLDialogElement>('#rollo dialog')];
	const button = document.querySelector<HTMLButtonElement>('#rollo [data-cut]');
	const count = Math.max(dialogs.length, 1);
	const centre = roll.getWorldPosition(new THREE.Vector3());

	// Las tiras se dibujan como si el rollo estuviera en x = 0, z = 0 y sin girar;
	// este grupo las lleva a su sitio
	const holder = new THREE.Group();
	holder.position.set(centre.x, 0, centre.z);
	holder.rotation.y = turn;
	holder.updateMatrixWorld();
	scene.add(holder);

	const print = printPaper(dialogs);
	const material = new THREE.MeshStandardMaterial({
		map: print,
		emissive: '#ffffff', // un poco de luz propia: si no, a contraluz se ve marrón
		emissiveMap: print,
		emissiveIntensity: 0.5,
		roughness: 0.95,
		side: THREE.DoubleSide,
	});
	const upper = createStrip(material); // lo que sigue unido al rollo
	const lower = createStrip(material); // lo que cae al cortar una hoja
	const loose = new THREE.Mesh(new THREE.PlaneGeometry(WIDTH, SHEET), material); // la hoja cortada
	loose.visible = false;
	holder.add(upper, lower);
	scene.add(loose);

	let pulled = 1; // hojas que han salido del rollo
	let current = 0; // la hoja que cuelga justo debajo
	let cutSheet: number | null = null;
	let flight = 0; // 0 = la hoja en su sitio, 1 = delante de los ojos
	let closing = false;
	let drawn = '';
	let audio: AudioContext | undefined;
	const flush = createFlush();

	// EL RECORRIDO: a `distance` metros del rollo, dónde está el papel.
	// Pasa por encima del rollo, cae recto y se amontona en zigzag en el suelo.
	function pointAt(distance: number, drop = 0) {
		if (distance < 0) {
			const angle = -distance / RADIUS;
			return new THREE.Vector3(RADIUS * Math.cos(angle), centre.y + RADIUS * Math.sin(angle), 0);
		}
		const x = RADIUS;
		const height = centre.y - distance - drop;
		if (height > FLOOR) return new THREE.Vector3(x, height, 0);
		const folds = (FLOOR - height) / SHEET;
		const zigzag = 1 - Math.abs((folds % 2) - 1);
		return new THREE.Vector3(x + zigzag * SHEET, FLOOR + folds * 0.006, 0);
	}

	// Coloca una tira entre dos distancias. La `v` de cada punto dice qué trozo del
	// dibujo le toca: al tirar, el dibujo baja con el papel.
	function layStrip(strip: THREE.Mesh, from: number, to: number, drop = 0) {
		strip.visible = to > from;
		if (!strip.visible) return;
		const { position, uv } = strip.geometry.attributes;
		for (let i = 0; i <= STEPS; i++) {
			const distance = from + ((to - from) * i) / STEPS;
			const { x, y, z } = pointAt(distance, drop);
			const v = (pulled * SHEET - distance) / ((count + 1) * SHEET);
			position.setXYZ(i * 2, x, y, z + WIDTH / 2);
			position.setXYZ(i * 2 + 1, x, y, z - WIDTH / 2);
			uv.setXY(i * 2, 0, v);
			uv.setXY(i * 2 + 1, 1, v);
		}
		position.needsUpdate = uv.needsUpdate = true;
		strip.geometry.computeVertexNormals();
		strip.geometry.computeBoundingSphere();
	}

	// TIRAR: el scroll dentro de la sección #rollo decide cuánto papel ha salido
	function pullFromScroll() {
		if (!section) return 1;
		const { top, height } = section.getBoundingClientRect();
		const progress = THREE.MathUtils.clamp(-top / (height - window.innerHeight), 0, 1);
		return 1 + progress * (count - 1);
	}

	// CORTAR
	function cut(sheet: number) {
		if (cutSheet !== null || !dialogs[sheet]) return;
		cutSheet = sheet;
		closing = false;
		flight = 0;
		const uv = loose.geometry.attributes.uv;
		const bottom = sheet / (count + 1);
		const top = (sheet + 1) / (count + 1);
		[top, top, bottom, bottom].forEach((v, i) => uv.setY(i, v));
		uv.needsUpdate = true;

		audio ??= new AudioContext();
		void audio.resume();
		playCut(audio, audio.destination);
		flush.currentTime = 0;
		flush.play().catch(() => {}); // sin sonido, la hoja se corta igual
	}

	function close() {
		if (cutSheet === null) return;
		closing = true;
		if (dialogs[cutSheet].open) dialogs[cutSheet].close();
	}

	dialogs.forEach((dialog) => dialog.addEventListener('close', close)); // también con Escape
	button?.addEventListener('click', () => cut(current));

	const start = new THREE.Vector3();
	const end = new THREE.Vector3();
	const hanging = new THREE.Quaternion().setFromEuler(new THREE.Euler(0, Math.PI / 2 + turn, 0));

	function moveLooseSheet(sheet: number) {
		const eased = THREE.MathUtils.smootherstep(flight, 0, 1);
		start.copy(pointAt((pulled - sheet - 0.5) * SHEET));
		start.x += 0.002;
		holder.localToWorld(start);
		camera.getWorldDirection(end).multiplyScalar(0.27).add(camera.position);
		loose.position.lerpVectors(start, end, eased);
		loose.quaternion.slerpQuaternions(hanging, camera.quaternion, eased);
		loose.rotateZ(Math.sin(eased * Math.PI) * 0.25);
	}

	// Se llama en cada fotograma
	function update(dt: number, seated: boolean, instant: boolean) {
		if (seated && flush.preload === 'none') {
			flush.preload = 'auto';
			flush.load();
		}

		if (cutSheet === null) {
			const target = seated ? pullFromScroll() : 1;
			pulled = instant ? target : THREE.MathUtils.damp(pulled, target, 7, dt);
			current = THREE.MathUtils.clamp(Math.round(pulled) - 1, 0, count - 1);
			const title = dialogs[current]?.dataset.title;
			if (button && title && button.dataset.title !== title) {
				button.dataset.title = title;
				button.textContent = `${button.dataset.cut}: ${title}`;
			}
		} else {
			const speed = instant ? Infinity : closing ? 2.5 : 1.3;
			flight = THREE.MathUtils.clamp(flight + (closing ? -dt : dt) * speed, 0, 1);
			if (flight === 1 && !dialogs[cutSheet].open) dialogs[cutSheet].showModal();
			if (flight === 0 && closing) cutSheet = null;
		}

		const state = `${pulled.toFixed(4)} ${cutSheet} ${flight}`;
		if (state === drawn) return; // nada ha cambiado: no hay que recolocar el papel
		drawn = state;

		const length = pulled * SHEET;
		loose.visible = cutSheet !== null && flight < 1; // al final la releva el <dialog>
		if (cutSheet === null) {
			layStrip(upper, -OVER_ROLL, length);
			lower.visible = false;
		} else {
			moveLooseSheet(cutSheet);
			layStrip(upper, -OVER_ROLL, length - (cutSheet + 1) * SHEET);
			layStrip(lower, length - cutSheet * SHEET, length, flight ** 2 * 1.5);
		}
	}

	function sheetAt(raycaster: THREE.Raycaster) {
		if (cutSheet !== null) return;
		const hit = raycaster.intersectObject(upper)[0];
		if (!hit?.uv) return;
		return THREE.MathUtils.clamp(Math.floor(hit.uv.y * (count + 1)), 0, count - 1);
	}

	return { update, cut, close, sheetAt };
}

function createStrip(material: THREE.Material) {
	const geometry = new THREE.BufferGeometry();
	const points = (STEPS + 1) * 2;
	geometry.setAttribute('position', new THREE.BufferAttribute(new Float32Array(points * 3), 3));
	geometry.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(points * 2), 2));
	const index = [];
	for (let i = 0; i < STEPS; i++) {
		const a = i * 2;
		index.push(a, a + 2, a + 1, a + 1, a + 2, a + 3);
	}
	geometry.setIndex(index);
	return new THREE.Mesh(geometry, material);
}

// EL DIBUJO: una imagen alta con todas las hojas, la primera abajo del todo y una
// en blanco arriba, que es lo que queda en el rollo al llegar al final
function printPaper(dialogs: HTMLDialogElement[]) {
	const count = Math.max(dialogs.length, 1);
	const height = Math.min(640, Math.floor(8192 / (count + 1)));
	const width = Math.round((height * WIDTH) / SHEET);
	const canvas = document.createElement('canvas');
	canvas.width = width;
	canvas.height = height * (count + 1);
	const pen = canvas.getContext('2d')!;
	pen.fillStyle = '#fdfbf6';
	pen.fillRect(0, 0, canvas.width, canvas.height);

	// El relieve acolchado
	pen.strokeStyle = '#eee9de';
	pen.lineWidth = width / 160;
	const gap = width / 8;
	for (let x = -canvas.height; x < width; x += gap) {
		pen.beginPath();
		pen.moveTo(x, 0);
		pen.lineTo(x + canvas.height, canvas.height);
		pen.moveTo(x + canvas.height, 0);
		pen.lineTo(x, canvas.height);
		pen.stroke();
	}

	pen.textAlign = 'center';
	dialogs.forEach(({ dataset }, i) => {
		const top = (count - i) * height;
		const write = (text: string, y: number, size: number, color: string) => {
			pen.fillStyle = color;
			pen.font = `700 ${size}px system-ui, sans-serif`;
			const fit = Math.min(1, (width * 0.86) / pen.measureText(text).width);
			pen.font = `700 ${size * fit}px system-ui, sans-serif`;
			pen.fillText(text, width / 2, top + y * height);
		};
		write(`${i + 1} / ${count}`, 0.11, height * 0.05, '#6b7f92');
		write(dataset.title ?? '', 0.75, height * 0.13, '#1f4b77');
		write(dataset.tech ?? '', 0.86, height * 0.07, '#6b7f92');

		// La línea de puntos por donde se corta
		pen.strokeStyle = '#a9a294';
		pen.lineWidth = height / 160;
		pen.setLineDash([height / 40, height / 50]);
		pen.beginPath();
		pen.moveTo(0, top);
		pen.lineTo(width, top);
		pen.stroke();
		pen.setLineDash([]);
	});

	const texture = new THREE.CanvasTexture(canvas);
	texture.colorSpace = THREE.SRGBColorSpace;
	texture.anisotropy = 8;

	// Las imágenes tardan en llegar: cada una se estampa cuando está lista
	dialogs.forEach(async (dialog, i) => {
		const image = dialog.querySelector('img');
		if (!image) return;
		try {
			await image.decode();
		} catch {
			return; // sin imagen, la hoja se queda con el texto
		}
		const size = height * 0.42;
		const x = (width - size) / 2;
		const y = (count - i + 0.17) * height;
		pen.save();
		pen.beginPath();
		pen.roundRect(x, y, size, size, size * 0.12);
		pen.clip();
		pen.drawImage(image, x, y, size, size);
		pen.restore();
		texture.needsUpdate = true;
	});
	return texture;
}
