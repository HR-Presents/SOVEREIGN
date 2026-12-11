import {memo,useEffect,useRef,type RefObject} from 'react';
import {field,type Filament} from './field';
import {gpu} from './gpu';
export type Phase='disconnected'|'idle'|'listening'|'understanding'|'receiving'|'speaking'|'complete'|'error';
const phaseValue:Record<Phase,number>={disconnected:0,idle:1,listening:2,understanding:3,receiving:4,speaking:5,complete:6,error:7};
export type Frame={time:number;state:number;audio:number;pitch:number;x:number;y:number;pulse:number};
type Painter={size:(size:number,ratio:number)=>void;draw:(frame:Frame)=>void;dispose:()=>void};
function flat(canvas:HTMLCanvasElement,lines:Filament[]):Painter{
  const ctx=canvas.getContext('2d')!;
  let size=1;
  const xs=new Float32Array(100),ys=new Float32Array(100),zs=new Float32Array(100);
  return {
    size(side,ratio){size=Math.round(side*ratio);canvas.width=size;canvas.height=size;},
    draw(f){
      ctx.clearRect(0,0,size,size);
      const center=size/2,scale=size*.446;
      const angle=f.time*.195+f.x,tilt=.17+f.y;
      const c=Math.cos(angle),s=Math.sin(angle),a=Math.cos(tilt),b=Math.sin(tilt);
      const intensity=.85+Math.min(.37,f.state*.058)+f.audio*.7+f.pulse*.5;
      for(const {points,phase,radius} of lines){
        const n=points.length;
        const layer=f.time*(radius<.9?-.46:.038),lc=Math.cos(layer),ls=Math.sin(layer);
        for(let i=0;i<n;i++){
          const [px,y,pz]=points[i],x=px*lc+pz*ls,z=pz*lc-px*ls;
          const tx=x*c+z*s,tz=z*c-x*s;
          const depth=tz*a+y*b;
          const wave=1+(.017+f.audio*.063)*Math.sin(y*(7+f.pitch*9)+f.time*(1.06+f.state*.16)+phase*6);
          const perspective=3.6/(3.6-depth);
          xs[i]=center+tx*scale*perspective*wave*.92;
          ys[i]=center-(y*a-tz*b)*scale*perspective*wave*.92;
          zs[i]=depth;
        }
        const j0=Math.floor(((phase+f.time*(.044+f.state*.009))%1)*(n-5));
        for(let j=0;j<n-1;j+=4){
          const depth=Math.max(.02,(zs[j]+1)*.5);
          ctx.strokeStyle=radius<.9?'#187eff':'#43bdff';
          ctx.globalAlpha=Math.min(.84,(.035+depth**2*.49)*intensity*(.62+phase*.49));
          ctx.lineWidth=Math.max(.65,size/550)*(.58+depth*.53);
          ctx.beginPath();ctx.moveTo(xs[j],ys[j]);
          for(let k=j+1;k<=Math.min(j+4,n-1);k++)ctx.lineTo(xs[k],ys[k]);
          ctx.stroke();
        }
        const j=j0+2;
        if(zs[j]>-.3){
          ctx.globalAlpha=(.35+zs[j]*.43)*intensity;
          ctx.fillStyle=phase>.88?'#ccf3ff':'#54c7ff';
          ctx.beginPath();ctx.arc(xs[j],ys[j],Math.max(.8,size/510)*(phase>.88?1.6:1),0,Math.PI*2);ctx.fill();
        }
      }
      ctx.globalAlpha=1;
    },
    dispose(){}
  };
}
export const Core=memo(function Core({phase,levels,paused}:{phase:Phase;paused:boolean;levels:RefObject<{amplitude:number;pitch:number}>}){
  const host=useRef<HTMLDivElement>(null);
  const live=useRef(phase);live.current=phase;
  const frozen=useRef(paused);frozen.current=paused;
  const refresh=useRef(()=>{});
  useEffect(()=>refresh.current(),[paused]);
  useEffect(()=>{
    const el=host.current!;
    const low=(navigator.hardwareConcurrency||4)<=4;
    let canvas=document.createElement('canvas');
    const strands=field(low?144:205,90);
    let painter:Painter;
    let software=false;
    try {painter=gpu(canvas,strands,low);}
    catch {
      canvas=document.createElement('canvas');software=true;
      painter=flat(canvas,strands.filter((_,i)=>!low||i%4!==0));
    }
    el.append(canvas);
    let frame=0,visible=true,ratio=low?.85:software?1:Math.min(devicePixelRatio,1.55),last=0,slow=0;
    let targetX=0,targetY=0;
    const f:Frame={time:0,state:phaseValue[live.current],audio:0,pitch:0,x:0,y:0,pulse:0};
    let previous=live.current;
    const resize=()=>{
      painter.size(Math.max(1,el.clientWidth),ratio);
      if(frozen.current&&visible&&!document.hidden)painter.draw(f);
      else wake();
    };
    function wake(){if(!frame&&!frozen.current&&visible&&!document.hidden)frame=requestAnimationFrame(draw);}
    function draw(now:number){
      frame=0;
      if(frozen.current||!visible||document.hidden){last=0;return;}
      const dt=last?now-last:0;
      const interval=1000/(software?(low?24:30):low?30:58);
      if(!last||dt>=interval-2){
        last=now;
        f.time+=Math.min(dt,70)/1000;
        f.state+= (phaseValue[live.current]-f.state)*.17;
        f.audio+=(levels.current.amplitude-f.audio)*.22;
        f.pitch+=(levels.current.pitch-f.pitch)*.16;
        f.x+=(targetX-f.x)*.075;f.y+=(targetY-f.y)*.075;
        if(live.current!==previous){if(live.current==='complete')f.pulse=1;previous=live.current;}
        f.pulse*=.94;
        const start=performance.now();painter.draw(f);
        slow=performance.now()-start>13?slow+1:Math.max(0,slow-1);
        if(slow>20&&ratio>.73){ratio=Math.max(.72,ratio*.8);slow=0;resize();}
      }
      wake();
    }
    const ro=new ResizeObserver(resize);
    const io=new IntersectionObserver(([entry])=>{visible=entry.isIntersecting;visibility();});
    const pointer=(e:PointerEvent)=>{
      if(frozen.current)return;
      const rect=el.getBoundingClientRect();
      targetX=((e.clientX-rect.left)/rect.width-.5)*.37;
      targetY=((e.clientY-rect.top)/rect.height-.5)*.32;
    };
    const leave=()=>{targetX=targetY=0;};
    const lost=(event:Event)=>{
      event.preventDefault();painter.dispose();canvas.remove();
      canvas=document.createElement('canvas');el.append(canvas);
      software=true;painter=flat(canvas,strands);resize();
    };
    const visibility=()=>{
      last=0;
      if(frozen.current&&visible&&!document.hidden)painter.draw(f);
      else wake();
    };
    ro.observe(el);io.observe(el);resize();
    canvas.addEventListener('webglcontextlost',lost,{once:true});
    el.addEventListener('pointermove',pointer);el.addEventListener('pointerleave',leave);
    document.addEventListener('visibilitychange',visibility);
    refresh.current=()=>{
      cancelAnimationFrame(frame);frame=0;last=0;
      targetX=f.x;targetY=f.y;
      wake();
    };
    return ()=>{
      cancelAnimationFrame(frame);ro.disconnect();io.disconnect();painter.dispose();canvas.remove();
      document.removeEventListener('visibilitychange',visibility);
      el.removeEventListener('pointermove',pointer);el.removeEventListener('pointerleave',leave);
    };
  },[levels]);
  return <div className="core" ref={host} aria-hidden="true"/>;
});
