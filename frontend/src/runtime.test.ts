import {afterEach,describe,expect,it,vi} from 'vitest';
import {decodeEvent,health,streamTurn} from './runtime';
afterEach(()=>vi.unstubAllGlobals());
describe('runtime contract',()=>{
 it('rejects invalid events',()=>expect(()=>decodeEvent({type:'delta',text:42})).toThrow());
 it('validates the health response',async()=>{
  vi.stubGlobal('fetch',vi.fn().mockResolvedValue(Response.json({model:'qwen3.5:2b',models:['qwen3.5:2b'],state:'ready'})));
  await expect(health(new AbortController().signal)).resolves.toMatchObject({state:'ready'});
 });
 it('rejects a static preview response as a runtime',async()=>{
  vi.stubGlobal('fetch',vi.fn().mockResolvedValue(new Response('<html>')));
  await expect(health(new AbortController().signal)).rejects.toThrow('Local bridge unavailable');
 });
 it('decodes streaming chunks across line boundaries',async()=>{
  const body=new ReadableStream({start(c){c.enqueue(new TextEncoder().encode('{"type":"delta","te'));c.enqueue(new TextEncoder().encode('xt":"Hello"}\n{"type":"done"}\n'));c.close();}});
  vi.stubGlobal('fetch',vi.fn().mockResolvedValue(new Response(body,{headers:{'Content-Type':'application/x-ndjson'}})));
  const delta=vi.fn();await streamTurn('Hi',new AbortController().signal,delta);expect(delta).toHaveBeenCalledWith('Hello');
 });
 it('distinguishes truncated streams from completion',async()=>{
  vi.stubGlobal('fetch',vi.fn().mockResolvedValue(new Response('{"type":"delta","text":"Partial"}\n',{headers:{'Content-Type':'application/x-ndjson'}})));
  await expect(streamTurn('Hi',new AbortController().signal,()=>{})).rejects.toThrow('ended before completion');
 });
});
