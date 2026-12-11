import {describe,expect,it} from 'vitest';
import {field} from './field';
describe('procedural field',()=>{
 it('produces stable and finite coordinates across both spatial layers',()=>{
   const lines=field(24,90);
   expect(lines).toEqual(field(24,90));
   expect(lines.some(line=>line.radius<.9)).toBe(true);
   expect(lines.some(line=>line.radius>.95)).toBe(true);
   for(const line of lines){
     expect(line.points).toHaveLength(90);
     for(const point of line.points)expect(Math.abs(Math.hypot(...point)-line.radius)).toBeLessThan(.03);
   }
 });
});
