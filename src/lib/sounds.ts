// Los sonidos del baño, sin archivos: ruido blanco pasado por filtros.
// El navegador solo deja sonar algo después de un clic, así que se llaman desde uno.

export function playCut(context: BaseAudioContext, output: AudioNode, at = context.currentTime) {
	const noise = createNoise(context, 0.3);
	const filter = new BiquadFilterNode(context, { type: 'highpass', frequency: 2500 });
	const volume = new GainNode(context, { gain: 0 });
	volume.gain.setValueAtTime(0, at);
	volume.gain.linearRampToValueAtTime(0.35, at + 0.03);
	volume.gain.linearRampToValueAtTime(0.15, at + 0.12);
	volume.gain.linearRampToValueAtTime(0.3, at + 0.18);
	volume.gain.linearRampToValueAtTime(0, at + 0.28);
	noise.connect(filter).connect(volume).connect(output);
	noise.start(at);
}

export function playFlush(context: BaseAudioContext, output: AudioNode, at = context.currentTime) {
	const seconds = 4.5;
	const noise = createNoise(context, seconds);

	// El agua: empieza de golpe, ruge un par de segundos y se va apagando
	const water = new BiquadFilterNode(context, { type: 'lowpass', frequency: 500 });
	water.frequency.setValueAtTime(500, at);
	water.frequency.linearRampToValueAtTime(1800, at + 0.4);
	water.frequency.linearRampToValueAtTime(1100, at + 2);
	water.frequency.exponentialRampToValueAtTime(180, at + seconds);

	const volume = new GainNode(context, { gain: 0 });
	volume.gain.setValueAtTime(0, at);
	volume.gain.linearRampToValueAtTime(0.5, at + 0.25);
	volume.gain.linearRampToValueAtTime(0.4, at + 2);
	volume.gain.linearRampToValueAtTime(0, at + seconds);

	// El gorgoteo: el volumen sube y baja unas siete veces por segundo
	const gurgle = new OscillatorNode(context, { frequency: 7 });
	const depth = new GainNode(context, { gain: 0.08 });
	gurgle.connect(depth).connect(water.detune);
	depth.gain.setValueAtTime(100, at);
	depth.gain.linearRampToValueAtTime(900, at + seconds);

	noise.connect(water).connect(volume).connect(output);
	noise.start(at);
	gurgle.start(at);
	gurgle.stop(at + seconds);
}

function createNoise(context: BaseAudioContext, seconds: number) {
	const buffer = context.createBuffer(1, context.sampleRate * seconds, context.sampleRate);
	const samples = buffer.getChannelData(0);
	for (let i = 0; i < samples.length; i++) samples[i] = Math.random() * 2 - 1;
	return new AudioBufferSourceNode(context, { buffer });
}
