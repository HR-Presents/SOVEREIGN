import {useEffect,useRef,useState} from 'react';
import {createRoot} from 'react-dom/client';
import {Core,type Phase} from './core';
import {health,streamTurn,speech,transcribe,type Health} from './runtime';
import {meter,pcm16} from './audio';
import './style.css';

type Recording={finish:()=>void;discard:()=>void};
type Operation={controller:AbortController;stop?:()=>void};
const local=location.hostname==='127.0.0.1';
const motionKey='sovereign-motion';
function savedMotion():boolean|null{
 try {
   const value=localStorage.getItem(motionKey);
   return value==='paused'?true:value==='playing'?false:null;
 }catch{return null;}
}
const labels:Record<Phase,string>={disconnected:'Standby',idle:'Standby',listening:'Microphone active',understanding:'Processing',receiving:'Receiving response',speaking:'Speaking',complete:'Response ready',error:'Attention required'};
const icons={
 mic:'M12 15a3 3 0 0 0 3-3V6a3 3 0 1 0-6 0v6a3 3 0 0 0 3 3ZM5 11v1a7 7 0 0 0 14 0v-1m-7 8v3m-3 0h6',
 pause:'M9 5v14m6-14v14', play:'m9 5 10 7-10 7z',
 stop:'M7 7h10v10H7z', send:'M12 19V5m-6 6 6-6 6 6', close:'m6 6 12 12M18 6 6 18'
};
function Icon({name}:{name:keyof typeof icons}){return <svg aria-hidden="true" viewBox="0 0 24 24" width="19" height="19"><path d={icons[name]} fill="none" stroke="currentColor" strokeWidth="1.55" strokeLinecap="round" strokeLinejoin="round"/></svg>;}
function App(){
 const [motionPreference,setMotionPreference]=useState(savedMotion);
 const [reduced,setReduced]=useState(()=>matchMedia('(prefers-reduced-motion: reduce)').matches);
 const paused=motionPreference??reduced;
 useEffect(()=>{
   const preference=matchMedia('(prefers-reduced-motion: reduce)');
   const update=()=>setReduced(preference.matches);
   preference.addEventListener('change',update);
   return()=>preference.removeEventListener('change',update);
 },[]);
 function toggleMotion(){
   setMotionPreference(!paused);
   try{localStorage.setItem(motionKey,paused?'playing':'paused');}catch{}
 }
 const [runtime,setRuntime]=useState<Health|null>(null);
 const [checking,setChecking]=useState(local);
 const [phase,setPhase]=useState<Phase>('disconnected');
 const [prompt,setPrompt]=useState('');
 const [answer,setAnswer]=useState('');
 const [error,setError]=useState('');
 const [cancelled,setCancelled]=useState(false);
 const [open,setOpen]=useState(false);
 const [requestingMic,setRequestingMic]=useState(false);
 const [approval,setApproval]=useState<string|null>(null);
 const operation=useRef<Operation|null>(null);
 const recording=useRef<Recording|null>(null);
 const micIntent=useRef(0);
 const micPending=useRef(false);
 const workletReady=useRef<Promise<void>|null>(null);
 const followResponse=useRef(true);
 const sound=useRef<AudioContext|null>(null);
 const input=useRef<HTMLTextAreaElement>(null);
 const result=useRef<HTMLDivElement>(null);
 const levels=useRef({amplitude:0,pitch:0});
 const ready=runtime?.state==='ready';
 const shownPhase=phase==='idle'||phase==='disconnected'?(ready?'idle':'disconnected'):phase;
 const busy=phase==='understanding'||phase==='receiving'||phase==='speaking';
 const status=checking?'Checking runtime':ready?'Local runtime online':runtime?.state==='missing'?'Local model missing':runtime?'Ollama offline':'Local runtime offline';
 const localHint=local?'Start Ollama and the local launcher to connect.':'Open the local launcher to use voice and commands.';

 useEffect(()=>{
   if(!local)return;
   let current:AbortController|null=null,mounted=true;
   const probe=async()=>{
     if(document.hidden||current)return;
     const c=new AbortController();current=c;
     try{const value=await health(AbortSignal.any([c.signal,AbortSignal.timeout(4000)]));if(mounted)setRuntime(value);}
     catch{if(mounted)setRuntime(null);}
     finally{current=null;if(mounted)setChecking(false);}
   };
   void probe();
   const timer=setInterval(probe,10000);
   document.addEventListener('visibilitychange',probe);
   return()=>{mounted=false;current?.abort();clearInterval(timer);document.removeEventListener('visibilitychange',probe);};
 },[]);
 useEffect(()=>()=>{
   micIntent.current++;
   operation.current?.controller.abort();operation.current?.stop?.();recording.current?.discard();
   void sound.current?.close().catch(()=>{});
 },[]);

 function fail(message:string){setError(message);setPhase('error');}
 function stop(){
   micIntent.current++;micPending.current=false;setRequestingMic(false);
   recording.current?.discard();recording.current=null;
   operation.current?.controller.abort();operation.current?.stop?.();operation.current=null;
   setCancelled(open);setPhase('idle');
 }
 function dismiss(){setApproval(null);setOpen(false);setAnswer('');setError('');setPhase('idle');input.current?.focus();}
 async function send(text:string,op?:Operation,voice=false,approved=false){
   const command=text.trim();if(!command)return;
   if(!ready){fail(localHint);return;}
   if(recording.current||micPending.current||(!op&&operation.current)||(approval&&!approved))return;
   const run=op??{controller:new AbortController()};
   operation.current=run;
   const signal=run.controller.signal;
   followResponse.current=true;
   if(!voice)setPrompt('');
   setAnswer('');setError('');setCancelled(false);setOpen(true);setPhase('understanding');
   let response='';
   try {
     await streamTurn(command,AbortSignal.any([signal,AbortSignal.timeout(180000)]),delta=>{
       if(signal.aborted)return;
       response+=delta;setPhase('receiving');setAnswer(response);
     });
     if(signal.aborted)return;
     if(!response.trim()){setAnswer('The local model returned no text.');setPhase('complete');return;}
     if(voice&&runtime?.voice.output&&sound.current){
       try {
         const ctx=sound.current;
         const wav=await speech(response,AbortSignal.any([signal,AbortSignal.timeout(90000)]));
         const buffer=await ctx.decodeAudioData(wav);
         if(signal.aborted)return;
         await ctx.resume();
         if(signal.aborted)return;
         const source=ctx.createBufferSource(),analyser=ctx.createAnalyser();
         source.buffer=buffer;analyser.fftSize=512;source.connect(analyser);analyser.connect(ctx.destination);
         await new Promise<void>((resolve,reject)=>{
           const halt=meter(analyser,levels);
           const cleanup=()=>{source.onended=null;halt();source.disconnect();analyser.disconnect();run.stop=undefined;};
           const end=()=>{cleanup();resolve();};
           source.onended=end;
           run.stop=()=>{source.stop();end();};
           try{source.start();setPhase('speaking');}
           catch(err){cleanup();reject(err);}
         });
       }catch{if(!signal.aborted)setError('The response is available in text. Local audio playback failed.');}
     }
     if(!signal.aborted)setPhase('complete');
   }catch(err){
     if(!signal.aborted){
       if(!response&&!voice)setPrompt(current=>current||text);
       fail(err instanceof Error?err.message:'The local request failed.');
     }
   }
   finally{if(operation.current===run)operation.current=null;}
 }
 async function microphone(){
   if(recording.current){recording.current.finish();return;}
   if(!ready||!runtime?.voice.input||micPending.current||approval||operation.current)return;
   if(!navigator.mediaDevices?.getUserMedia||!window.AudioWorkletNode){fail('This browser does not support local microphone capture.');return;}
   const intent=++micIntent.current;
   micPending.current=true;
   setError('');setRequestingMic(true);
   let stream:MediaStream|undefined;
   try {
     const ctx=sound.current??new AudioContext();
     sound.current=ctx;
     await ctx.resume();
     workletReady.current??=ctx.audioWorklet.addModule('/capture-worklet.js').catch(error=>{
       workletReady.current=null;throw error;
     });
     await workletReady.current;
     if(intent!==micIntent.current)return;
     stream=await navigator.mediaDevices.getUserMedia({audio:{channelCount:1,echoCancellation:true,noiseSuppression:true}});
     const media=stream;
     if(intent!==micIntent.current){media.getTracks().forEach(t=>t.stop());return;}
     const capture=new AudioWorkletNode(ctx,'sovereign-capture');
     const source=ctx.createMediaStreamSource(media),analyser=ctx.createAnalyser();
     analyser.fftSize=512;source.connect(analyser);source.connect(capture);capture.connect(ctx.destination);
     const halt=meter(analyser,levels);
     const parts:Float32Array[]=[];
     let finished=false,released=false,timer=0,flushTimer=0;
     const release=()=>{
       if(released)return;
       released=true;
       clearTimeout(timer);clearTimeout(flushTimer);halt();
       capture.port.onmessage=null;capture.port.close();capture.disconnect();
       source.disconnect();analyser.disconnect();
       media.getTracks().forEach(t=>t.stop());recording.current=null;
     };
     const finish=()=>{
       if(finished)return;
       finished=true;
       clearTimeout(timer);setPhase('understanding');
       capture.port.postMessage('finish');
       flushTimer=window.setTimeout(()=>{release();fail('Could not finish capturing audio. Try the microphone again.');},1500);
     };
     const interrupt=()=>{
       if(released)return;
       release();fail('The microphone was disconnected.');
     };
     capture.onprocessorerror=interrupt;
     for(const track of media.getTracks())track.addEventListener('ended',interrupt,{once:true});
     recording.current={finish,discard:release};
     capture.port.onmessage=async({data})=>{
       if(data instanceof Float32Array){parts.push(data);return;}
       if(data!==null||released)return;
       setPhase('understanding');
       release();
       if(intent!==micIntent.current)return;
       const run={controller:new AbortController()};
       operation.current=run;
       try {
         const pcm=await pcm16(parts,ctx.sampleRate);
         if(run.controller.signal.aborted)return;
         const text=pcm.byteLength>=1024?await transcribe(pcm,AbortSignal.any([run.controller.signal,AbortSignal.timeout(45000)])):'';
         if(run.controller.signal.aborted)return;
         if(!text.trim()){fail('No speech detected. Try the microphone again.');return;}
         if(/^\s*(?:please\s+)?remember that\s+/i.test(text)){
           setAnswer('');setCancelled(false);setApproval(text);setOpen(true);setPhase('idle');return;
         }
         await send(text,run,true);
       }catch(err){if(!run.controller.signal.aborted)fail(err instanceof Error?err.message:'Transcription failed.');}
       finally{if(operation.current===run)operation.current=null;}
     };
     timer=window.setTimeout(finish,29000);
     setPhase('listening');setOpen(false);setAnswer('');
   } catch(err) {
     stream?.getTracks().forEach(t=>t.stop());
     if(intent===micIntent.current)fail(err instanceof DOMException&&err.name==='NotAllowedError'?'Microphone permission was declined.':'Microphone could not be started.');
   } finally {if(intent===micIntent.current){micPending.current=false;setRequestingMic(false);}}
 }

 useEffect(()=>{
   const keys=(event:KeyboardEvent)=>{
     if(event.key==='Escape'){if(busy||phase==='listening'||requestingMic)stop();else if(open||error)dismiss();}
     if(event.altKey&&event.code==='KeyM'&&!event.repeat){event.preventDefault();void microphone();}
     if(event.altKey&&event.code==='KeyK'){event.preventDefault();input.current?.focus();}
   };
   const hide=()=>{
     if(document.hidden&&(micPending.current||recording.current)){
       stop();
     }
   };
   window.addEventListener('keydown',keys);
   document.addEventListener('visibilitychange',hide);
   return()=>{window.removeEventListener('keydown',keys);document.removeEventListener('visibilitychange',hide);};
 });
 useEffect(()=>{
   const el=result.current;
   if(el&&followResponse.current)el.scrollTop=el.scrollHeight;
 },[answer]);
 const micAvailable=!!runtime?.voice.input&&!!navigator.mediaDevices?.getUserMedia&&!!window.AudioWorkletNode;
 const micTitle=phase==='listening'?'Finish recording':micAvailable?'Start microphone (Alt+M)':'Microphone requires the local runtime and speech assets';

 return <main className={'interface'+(open?' responding':'')} data-phase={shownPhase}>
   <header className="mast">
     <div className="brand"><span className="sigil" aria-hidden="true"><i/><i/><i/></span><h1>SOVEREIGN</h1></div>
     <div className="mast-tools">
       <div className={'connection'+(ready?' online':'')} role="status"><i/>{status}</div>
       <button className="motion" type="button" onClick={toggleMotion}>
         <Icon name={paused?'play':'pause'}/>{paused?'Resume motion':'Pause motion'}
       </button>
     </div>
   </header>
   <div className="space">
     <div className="object">
       <div className="calibration" aria-hidden="true"><span/><span/><span/><span/></div>
       <Core phase={shownPhase} levels={levels} paused={paused}/>
     </div>
     <div className="phase" role="status"><span aria-hidden="true"/>{requestingMic?'Requesting microphone':approval?'Awaiting authorization':cancelled?'Response stopped':labels[shownPhase]}</div>
     {open&&<section className="response" aria-label="Current response">
       <header><span>SOVEREIGN</span><button type="button" disabled={busy} aria-label="Dismiss response" title="Dismiss response" onClick={dismiss}><Icon name="close"/></button></header>
       {approval?<div className="result"><p>Save this information to local memory?</p><p>{approval}</p><div className="approval">
         <button type="button" onClick={()=>{const text=approval;setApproval(null);void send(text,undefined,true,true);}}>Approve</button>
         <button type="button" onClick={dismiss}>Deny</button>
       </div></div>:<div ref={result} tabIndex={0} className="result" onScroll={e=>{const el=e.currentTarget;followResponse.current=el.scrollHeight-el.clientHeight-el.scrollTop<40;}}>{answer||(busy?'Waiting for the local model…':error||'')}{cancelled&&<p className="cancel-note">Response stopped.</p>}</div>}
     </section>}
   </div>
   <footer>
     <form className="composer" onSubmit={e=>{e.preventDefault();void send(prompt);}}>
       <label className="sr" htmlFor="command">Command SOVEREIGN</label>
       <textarea ref={input} id="command" placeholder="Command SOVEREIGN…" rows={1} maxLength={8000} value={prompt} onChange={e=>setPrompt(e.target.value)} onKeyDown={e=>{
         if(e.key==='Enter'&&!e.shiftKey&&!e.nativeEvent.isComposing){e.preventDefault();if(ready&&!busy&&!approval&&phase!=='listening'&&!requestingMic)void send(prompt);}
       }}/>
       <button type="button" className={'mic'+(phase==='listening'?' active':'')} disabled={!ready||!micAvailable||busy||requestingMic||!!approval} aria-label={micTitle} aria-pressed={phase==='listening'} title={micTitle} onClick={()=>void microphone()}><Icon name="mic"/></button>
       {busy||requestingMic||phase==='listening'?<button className="submit" type="button" aria-label="Stop current operation" title="Stop (Esc)" onClick={stop}><Icon name="stop"/></button>:
       <button type="submit" className="submit" disabled={!ready||!prompt.trim()||!!approval} aria-label="Send command" title="Send command (Enter)"><Icon name="send"/></button>}
     </form>
     <div className="footline"><span>HR–PRESENTS</span><span role="status" className={error?'error':''}>{error||(ready?(micAvailable?'Alt M · Microphone':'Voice assets unavailable'):localHint)}</span></div>
   </footer>
 </main>;
}
createRoot(document.getElementById('root')!).render(<App/>);
