import {readFileSync} from 'node:fs';
import {runInNewContext} from 'node:vm';
import test from 'node:test';
import assert from 'node:assert/strict';

function fixture(sampleRate=16000){
  const messages=[];
  let Processor;
  runInNewContext(readFileSync(new URL('../public/capture-worklet.js',import.meta.url),'utf8'),{
    sampleRate,Float32Array,
    AudioWorkletProcessor:class {port={postMessage:value=>messages.push(value)};},
    registerProcessor:(name,processor)=>{assert.equal(name,'sovereign-capture');Processor=processor;},
  });
  return {processor:new Processor(),messages};
}
test('explicit finish flushes remaining samples once and stops the worklet',()=>{
  const {processor,messages}=fixture();
  const input=Float32Array.from({length:2200},(_,i)=>i/2200);
  assert.equal(processor.process([[input]]),true);
  processor.port.onmessage({data:'finish'});
  processor.port.onmessage({data:'finish'});
  assert.equal(processor.process([[input]]),false);
  assert.deepEqual(messages.map(x=>x?.length),[2048,152,undefined]);
  assert.deepEqual([...messages[0],...messages[1]],[...input]);
});
test('capture stops at the audio-thread limit without waiting for the UI',()=>{
  const {processor,messages}=fixture(1000);
  assert.equal(processor.process([[new Float32Array(30000)]]),false);
  assert.equal(messages.at(-1),null);
  assert.equal(messages.slice(0,-1).reduce((n,chunk)=>n+chunk.length,0),29000);
});
