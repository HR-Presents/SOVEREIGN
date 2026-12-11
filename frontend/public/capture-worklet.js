class SovereignCapture extends AudioWorkletProcessor {
  constructor() {
    super();
    this.buffer = new Float32Array(2048);
    this.length = 0;
    this.finished = false;
    this.remaining = Math.floor(sampleRate * 29);
    this.port.onmessage = ({data}) => {
      if (data === 'finish') this.finish();
    };
  }
  finish() {
    if (this.finished) return;
    this.finished = true;
    this.flush();
    this.port.postMessage(null);
  }
  flush() {
    if (!this.length) return;
    const samples = this.buffer.slice(0, this.length);
    this.port.postMessage(samples, [samples.buffer]);
    this.length = 0;
  }
  process(inputs) {
    if (this.finished) return false;
    const channel = inputs[0]?.[0];
    if (channel) {
      for (const sample of channel) {
        this.buffer[this.length++] = sample;
        if (this.length === this.buffer.length) this.flush();
        if (--this.remaining === 0) {
          this.finish();
          return false;
        }
      }
    }
    return true;
  }
}
registerProcessor('sovereign-capture', SovereignCapture);
