// La cisterna es una grabación real; el corte del papel, ruido blanco filtrado.
// El navegador solo deja sonar algo después de un clic, así que se llaman desde uno.

// «Flushing the toilet», de gradha, dominio público:
// https://commons.wikimedia.org/wiki/File:Flushing_the_toilet.ogg
export function createFlush() {
	const flush = new Audio();
	flush.preload = 'none'; // no se descarga hasta que alguien se sienta
	flush.src = `${import.meta.env.BASE_URL}sounds/flush.mp3`;
	flush.volume = 0.7;
	return flush;
}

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

function createNoise(context: BaseAudioContext, seconds: number) {
	const buffer = context.createBuffer(1, context.sampleRate * seconds, context.sampleRate);
	const samples = buffer.getChannelData(0);
	for (let i = 0; i < samples.length; i++) samples[i] = Math.random() * 2 - 1;
	return new AudioBufferSourceNode(context, { buffer });
}
