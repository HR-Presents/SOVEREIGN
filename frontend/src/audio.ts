export type Levels={amplitude:number;pitch:number};
export function meter(analyser:AnalyserNode,levels:{current:Levels}){
  const time=new Float32Array(analyser.fftSize),spectrum=new Uint8Array(analyser.frequencyBinCount);
  let frame=0;
  const tick=()=>{
    analyser.getFloatTimeDomainData(time);analyser.getByteFrequencyData(spectrum);
    let squares=0,total=0,weighted=0;
    for(const x of time)squares+=x*x;
    for(let i=0;i<Math.min(96,spectrum.length);i++){total+=spectrum[i];weighted+=spectrum[i]*i;}
    levels.current.amplitude=Math.min(1,Math.sqrt(squares/time.length)*5.8);
    levels.current.pitch=total?weighted/(96*total):0;
    frame=requestAnimationFrame(tick);
  };
  tick();
  return ()=>{cancelAnimationFrame(frame);levels.current={amplitude:0,pitch:0};};
}
export async function pcm16(chunks:Float32Array[],rate:number){
  let count=0;
  for(const chunk of chunks)count+=chunk.length;
  count=Math.min(count,Math.floor(rate*29.5));
  const frames=Math.min(480000,Math.ceil(count*16000/rate));
  if(!frames)return new ArrayBuffer(0);
  const offline=new OfflineAudioContext(1,frames,16000);
  const input=new AudioBuffer({numberOfChannels:1,length:count,sampleRate:rate});
  const channel=input.getChannelData(0);
  let offset=0;
  for(const chunk of chunks){
    if(offset>=count)break;
    const part=chunk.subarray(0,count-offset);channel.set(part,offset);offset+=part.length;
  }
  const source=offline.createBufferSource();source.buffer=input;source.connect(offline.destination);source.start();
  const waveform=(await offline.startRendering()).getChannelData(0);
  const buffer=new ArrayBuffer(waveform.length*2);
  const view=new DataView(buffer);
  for(let i=0;i<waveform.length;i++)view.setInt16(i*2,Math.round(Math.max(-1,Math.min(1,waveform[i]))*32767),true);
  return buffer;
}
