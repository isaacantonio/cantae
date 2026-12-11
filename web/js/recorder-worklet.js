// AudioWorklet: envia blocos de áudio do microfone, marcados com o quadro do AudioContext.
const BLOCK = 2048;

class CantaeRecorder extends AudioWorkletProcessor {
  constructor() {
    super();
    this.buf = new Float32Array(BLOCK);
    this.len = 0;
    this.startFrame = 0;
  }

  process(inputs) {
    const ch = inputs[0] && inputs[0][0];
    if (ch) {
      if (this.len === 0) this.startFrame = currentFrame;
      let i = 0;
      while (i < ch.length) {
        const n = Math.min(ch.length - i, BLOCK - this.len);
        this.buf.set(ch.subarray(i, i + n), this.len);
        this.len += n;
        i += n;
        if (this.len === BLOCK) {
          this.port.postMessage({ frame: this.startFrame, data: this.buf.slice(0) });
          this.len = 0;
          this.startFrame = currentFrame + i;
        }
      }
    }
    return true;
  }
}

registerProcessor("cantae-recorder", CantaeRecorder);
