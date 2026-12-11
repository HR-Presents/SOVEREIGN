export type Point=[number,number,number];
export type Filament={points:Point[]; phase:number; radius:number};
const unit=([x,y,z]:Point):Point=>{const n=Math.hypot(x,y,z);return [x/n,y/n,z/n];};
const vortices:[Point,number][]=[
  [[-.46,.58,.67],1.25],[[.48,-.38,.78],-1.4],[[-.53,-.65,.55],.94],
  [[.61,.58,-.45],-.95],[[.11,-.92,-.49],1.1],[[-.77,.06,-.65],-.8]
].map(([axis,strength])=>[unit(axis as Point),strength as number]);
function advance(p:Point):Point {
  let x=0,y=0,z=0;
  for(const [[a,b,c],strength] of vortices){
    const intensity=strength*Math.exp(6.4*(a*p[0]+b*p[1]+c*p[2]-1));
    x+=intensity*a;y+=intensity*b;z+=intensity*c;
  }
  x+=.15*p[1];y+=.18*p[2]+.04;z+=.09*p[0];
  const u=y*p[2]-z*p[1],v=z*p[0]-x*p[2],w=x*p[1]-y*p[0];
  const dt=.061/Math.max(.27,Math.hypot(u,v,w));
  return unit([p[0]+dt*u,p[1]+dt*v,p[2]+dt*w]);
}
export function field(count:number,steps:number):Filament[]{
  return Array.from({length:count},(_,i)=>{
    const y=1-2*(i+.5)/count;
    const longitude=i*Math.PI*(3-Math.sqrt(5));
    const q=Math.sqrt(1-y*y);
    let p:Point=[q*Math.cos(longitude),y,q*Math.sin(longitude)];
    const radius=i%7===0?.67+i%5*.046:.92+i%11*.008;
    const points=Array.from({length:steps},(_,j)=>{
      const ripples=.014*Math.sin(j*.18+i*2.39)+.012*Math.sin(5*p[0]+7*p[1]-2*p[2]);
      const point=p.map(x=>x*(radius+ripples)) as Point;
      p=advance(p);return point;
    });
    return {points,phase:(i*.61803398875)%1,radius};
  });
}
