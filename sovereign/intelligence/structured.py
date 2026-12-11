"""Local structured reasoning, isolated in a cancellable subprocess."""
import json, subprocess, sys, urllib.request
from time import monotonic
from sovereign.agent.evidence import NoRedirect, unique_object

MODELS={'research':'qwen3.5:4b','planning':'qwen3.5:4b','routine':'qwen3.5:2b','research_fast':'qwen3.5:2b','browser_planning':'qwen3.5:2b'}

def ask(workload, system, data, schema, *, deadline, should_stop=None):
    payload={'model':MODELS[workload],'stream':False,'think':False,'format':schema,'keep_alive':'2m','options':{'temperature':0,'num_ctx':4096 if workload in ('research_fast','browser_planning') else 8192,'num_predict':384 if workload=='browser_planning' else 128,'num_thread':6,'num_gpu':0},'messages':[{'role':'system','content':system},{'role':'user','content':json.dumps(data,ensure_ascii=False)}]}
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
            result=json.loads(out,object_pairs_hook=unique_object)
            if not isinstance(result,dict): raise ValueError('Invalid model object')
            return result
        finally:
            if p.poll() is None: p.kill(); p.communicate()

def main():
    payload=json.loads(sys.stdin.buffer.read(100001))
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    req=urllib.request.Request('http://127.0.0.1:11434/api/chat',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json'})
    with opener.open(req,timeout=80) as response: raw=response.read(65537)
    if len(raw)>65536: raise ValueError('Response too large')
    result=json.loads(raw,object_pairs_hook=unique_object)
    if result.get('done') is not True or result.get('done_reason')!='stop': raise ValueError('Incomplete response')
    print(json.dumps(json.loads(result['message']['content'],object_pairs_hook=unique_object)))

if __name__=='__main__': main()
