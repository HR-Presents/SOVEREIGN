import {AdditiveBlending,BufferAttribute,BufferGeometry,LineSegments,PerspectiveCamera,Points,Scene,ShaderMaterial,WebGLRenderer} from 'three';
import type {Filament} from './field';
import type {Frame} from './core';
const vertex=`
uniform float time,state,audio,pitch,pulse,ratio;
uniform vec2 pointer;
attribute float path,seed,layer;
varying float glow,depth,tier;
void main(){
 vec3 p=position;
 float speed=mix(.233,-.265,step(layer,.87));
 float angle=time*speed+pointer.x;
 mat2 turn=mat2(cos(angle),sin(angle),-sin(angle),cos(angle));
 p.xz=turn*p.xz;
 float tilt=.17+pointer.y+.06*sin(time*.21);
 p.yz=mat2(cos(tilt),sin(tilt),-sin(tilt),cos(tilt))*p.yz;
 float harmonic=sin(p.y*(9.+pitch*8.)+p.x*3.+time*(1.2+state*.24)+seed*6.28);
 float breath=.021+audio*.085;
 p*=1.+harmonic*breath+.018*pulse;
 if(state>6.7) p*=1.+.025*sin(p.z*19.)*step(.45,p.x);
 float progress=fract(path-time*(.075+.019*state)+seed);
 glow=exp(-40.*abs(progress-.16))+ .38*exp(-19.*abs(progress-.59));
 depth=clamp(.48+.5*p.z,0.,1.);
 tier=layer;
 gl_Position=projectionMatrix*modelViewMatrix*vec4(p,1.);
 gl_PointSize=ratio*(1.05+depth*1.5+glow*2.7);
}`;
const fragment=`
uniform float state,audio,pulse,points;
varying float glow,depth,tier;
void main(){
 float shape=1.;
 if(points>.5){shape=1.-smoothstep(.13,.5,length(gl_PointCoord-.5));}
 float intensity=(.68+.047*state+audio*.62+pulse*.42);
 float fade=.11+.89*pow(depth,1.65);
 vec3 blue=mix(vec3(.035,.28,.87),vec3(.23,.74,1.),depth);
 blue=mix(blue,vec3(.66,.91,1.),glow*.52);
 float alpha=shape*fade*intensity*(points>.5?(.055+glow*.63):(.105+glow*.31));
 gl_FragColor=vec4(blue,alpha);
}`;
export function gpu(canvas:HTMLCanvasElement,lines:Filament[],low:boolean){
 const renderer=new WebGLRenderer({canvas,alpha:true,antialias:!low,powerPreference:low?'low-power':'high-performance'});
 const scene=new Scene(),camera=new PerspectiveCamera(34,1,.1,20);
 camera.position.z=3.86;
 const make=(points:boolean)=>{
   const xyz:number[]=[],paths:number[]=[],seeds:number[]=[],layers:number[]=[];
   for(const line of lines){
     const n=line.points.length;
     const push=(i:number)=>{
       xyz.push(...line.points[i]);paths.push(i/(n-1));seeds.push(line.phase);layers.push(line.radius);
     };
     for(let i=0;i<n-1;i++){
       if(points){if(i%2===0)push(i);}
       else{push(i);push(i+1);}
     }
   }
   const geometry=new BufferGeometry();
   geometry.setAttribute('position',new BufferAttribute(new Float32Array(xyz),3));
   for(const [key,values] of [['path',paths],['seed',seeds],['layer',layers]] as const)
     geometry.setAttribute(key,new BufferAttribute(new Float32Array(values),1));
   const uniforms={time:{value:0},state:{value:0},audio:{value:0},pitch:{value:0},pulse:{value:0},ratio:{value:1},pointer:{value:[0,0]},points:{value:points?1:0}};
   const material=new ShaderMaterial({vertexShader:vertex,fragmentShader:fragment,uniforms,transparent:true,depthTest:false,depthWrite:false,blending:AdditiveBlending});
   scene.add(points?new Points(geometry,material):new LineSegments(geometry,material));
   return {uniforms,geometry,material};
 };
 const layers=[make(false),make(true)];
 return {
   size(size:number,ratio:number){renderer.setPixelRatio(ratio);renderer.setSize(size,size,false);for(const l of layers)l.uniforms.ratio.value=ratio;},
   draw(f:Frame){
     for(const {uniforms:u} of layers){
       u.time.value=f.time;u.state.value=f.state;u.audio.value=f.audio;u.pitch.value=f.pitch;u.pulse.value=f.pulse;
       u.pointer.value[0]=f.x;u.pointer.value[1]=f.y;
     }
     renderer.render(scene,camera);
   },
   dispose(){for(const l of layers){l.geometry.dispose();l.material.dispose();}renderer.dispose();}
 };
}
