"""Local structured reasoning, isolated in a cancellable subprocess."""
import json, subprocess, sys, urllib.request
from time import monotonic
from sovereign.intelligence.client_policy import apply_specialized_policy
from sovereign.intelligence.response import (
    decode_object, completed_content,
)
from sovereign.intelligence.transport import build_local_opener

MODELS={'research':'qwen3.5:2b','planning':'qwen3.5:2b','routine':'qwen3.5:2b','research_fast':'qwen3.5:2b','browser_planning':'qwen3.5:2b'}

def ask(workload, system, data, schema, *, deadline, should_stop=None):
    payload={'model':MODELS[workload],'stream':False,'think':False,'format':schema,'keep_alive':'2m','options':{'temperature':0,'num_ctx':4096 if workload in ('research_fast','browser_planning') else 8192,'num_predict':384 if workload=='browser_planning' else 128,'num_thread':6,'num_gpu':0},'messages':[{'role':'system','content':system},{'role':'user','content':json.dumps(data,ensure_ascii=False)}]}
    payload = apply_specialized_policy(payload)
    raw=json.dumps(payload).encode()
    if len(raw)>100000: raise ValueError('Input too large')
    if should_stop and should_stop(): raise InterruptedError()
    if monotonic()>=deadline: raise TimeoutError()
    with subprocess.Popen([sys.executable,'-m','sovereign.intelligence.structured'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL) as p:
        try:
            first=True
            while True:
                if should_stop and should_stop(): raise InterruptedError()
                remaining=deadline-monotonic()
                if remaining<=0: raise TimeoutError()
                try:
                    out,_=p.communicate(input=raw if first else None,timeout=min(.2,remaining)); break
                except subprocess.TimeoutExpired: first=False
            if p.returncode or len(out)>65536: raise RuntimeError('Model worker failed')
            result=decode_object(out,limit=65536)
            if not isinstance(result,dict): raise ValueError('Invalid model object')
            return result
        finally:
            if p.poll() is None: p.kill(); p.communicate()

def main():
    payload=json.loads(sys.stdin.buffer.read(100001))
    opener=build_local_opener()
    req=urllib.request.Request('http://127.0.0.1:11434/api/chat',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json'})
    with opener.open(req,timeout=80) as response: raw=response.read(65537)
    if len(raw)>65536: raise ValueError('Response too large')
    result=decode_object(raw,limit=65536)
    if result.get('done') is not True or result.get('done_reason')!='stop': raise ValueError('Incomplete response')
    selection=decode_object(completed_content(result).encode('utf-8'),limit=65536)
    print(json.dumps(selection,allow_nan=False))

if __name__=='__main__': main()
