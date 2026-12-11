export type Health = { model: string; state: 'ready' | 'missing' | 'offline'; models: string[]; voice: {input:boolean;output:boolean} };
export type Memory = { id: number; content: string; created_at: string; origin: string };
export type Event = { type:'delta'; text:string } | { type:'done' } | { type:'error'; message:string };
const base='/_sovereign';
const object=(v:unknown):v is Record<string,unknown>=>typeof v==='object'&&v!==null;
export function decodeEvent(v:unknown):Event {
  if(object(v)){
    if(v.type==='delta'&&typeof v.text==='string')return {type:'delta',text:v.text};
    if(v.type==='done')return {type:'done'};
    if(v.type==='error'&&typeof v.message==='string')return {type:'error',message:v.message};
  }
  throw new Error('Unexpected runtime event.');
}
export async function health(signal:AbortSignal):Promise<Health>{
  const res=await fetch(base+'/health',{signal});
  if(!res.ok||!res.headers.get('content-type')?.includes('application/json'))throw new Error('Local bridge unavailable.');
  const v:unknown=await res.json();
  if(!object(v)||typeof v.model!=='string'||!Array.isArray(v.models)||!v.models.every(x=>typeof x==='string')||(v.state!=='ready'&&v.state!=='missing'&&v.state!=='offline'))throw new Error('Unexpected runtime status.');
  const voice=object(v.voice)?v.voice:{};
  return {model:v.model,models:v.models,state:v.state,voice:{input:voice.input===true,output:voice.output===true}};
}
export async function memories(signal:AbortSignal):Promise<Memory[]>{
  const res=await fetch(base+'/memory',{signal});
  if(!res.ok)throw new Error('Memory could not be read.');
  const v:unknown=await res.json();
  if(!Array.isArray(v)||!v.every(x=>object(x)&&typeof x.id==='number'&&typeof x.content==='string'&&typeof x.created_at==='string'&&typeof x.origin==='string'))throw new Error('Unexpected memory response.');
  return v;
}
export async function streamTurn(prompt:string, signal:AbortSignal, onDelta:(text:string)=>void){
  const res=await fetch(base+'/chat',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({prompt}),signal});
  if(!res.ok||!res.body||!res.headers.get('content-type')?.includes('application/x-ndjson'))throw new Error(res.status===409?'A conversation is already running.':'Could not start local conversation.');
  const reader=res.body.pipeThrough(new TextDecoderStream()).getReader();
  let pending='';
  try {
    while(true){
      const chunk=await reader.read();
      if(chunk.done)break;
      pending+=chunk.value;
      let newline=pending.indexOf('\n');
      while(newline>=0){
        const event=decodeEvent(JSON.parse(pending.slice(0,newline)));pending=pending.slice(newline+1);
        if(event.type==='done')return;
        if(event.type==='error')throw new Error(event.message);
        onDelta(event.text);
        newline=pending.indexOf('\n');
      }
    }
    throw new Error('Local response ended before completion.');
  } finally {await reader.cancel().catch(()=>{});reader.releaseLock();}
}


async function voiceRequest(route:string,body:BodyInit,type:string,signal:AbortSignal){
  const response=await fetch(base+route,{method:'POST',body,headers:{'Content-Type':type},signal});
  if(!response.ok){
    const data:unknown=await response.json().catch(()=>null);
    throw new Error(object(data)&&typeof data.error==='string'?data.error:'Local speech is unavailable.');
  }
  return response;
}
export async function transcribe(pcm:ArrayBuffer,signal:AbortSignal){
  const response=await voiceRequest('/transcribe',pcm,'application/octet-stream',signal);
  const data:unknown=await response.json();
  if(!object(data)||typeof data.text!=='string')throw new Error('Invalid transcription response.');
  return data.text;
}
export async function speech(text:string,signal:AbortSignal){
  const response=await voiceRequest('/speak',JSON.stringify({text:text.slice(0,2000)}),'application/json',signal);
  if(!response.headers.get('content-type')?.startsWith('audio/wav'))throw new Error('Invalid speech response.');
  return response.arrayBuffer();
}
