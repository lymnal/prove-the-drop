"""Read-only MCP tools for the local evidence package. Standard input/output only."""
import json,sys
from pod import compare,trial,scene,GROUPS
TOOLS = {
    'pod_compare':('Summarize four methods on saved matched trials. Groups: park = ordinary releases, jaw = clamped with faulty telemetry, adhesion = scripted attachments.',
                   {'group':{'type':'string','enum':list(GROUPS)}},[],compare),
    'pod_trial':('Read one saved trial. Try 5 for a release, 182 for a retained object and 222 for a blind recovery win.',
                 {'case':{'type':'integer','minimum':1,'maximum':240}},['case'],trial),
    'pod_inspect_scene':('Check structural compatibility of the fixed local inbox/scene.zip. No extraction, simulation, or network access.',
                         {},[],scene)
}
VERSIONS=('2025-11-25','2025-06-18','2025-03-26','2024-11-05')
def describe():
    return [{'name':name,'description':desc,'inputSchema':dict(type='object',properties=props,required=req,additionalProperties=False),
        'annotations':dict(readOnlyHint=True,destructiveHint=False,idempotentHint=True,openWorldHint=False)}
        for name,(desc,props,req,fn) in TOOLS.items()]

def serve():
    state='start'
    def fail(code,msg):
        return {'error':{'code':code,'message':msg}}
    def handle(m):
        nonlocal state
        if not isinstance(m,dict) or m.get('jsonrpc')!='2.0' or not isinstance(m.get('method'),str):
            return fail(-32600,'Invalid request')
        op=m['method']
        if 'id' not in m:
            if op=='notifications/initialized' and state=='negotiated':state='ready'
            return None
        params=m.get('params',{})
        if not isinstance(params,dict):return fail(-32602,'Invalid params')
        if op=='ping':return {'result':{}}
        if op=='initialize' and state=='start':
            version=params.get('protocolVersion')
            state='negotiated'
            return {'result':dict(protocolVersion=version if version in VERSIONS else VERSIONS[0],
                capabilities={'tools':{'listChanged':False}},serverInfo=dict(name='proof-of-done',version='1.0.0'),
                instructions='Local data only. No tools control hardware or establish hosted execution.')}
        if state!='ready':return fail(-32002,'Complete initialization first')
        if op=='tools/list':return {'result':{'tools':describe()}}
        if op!='tools/call':return fail(-32601,'Unknown method')
        name=params.get('name')
        if not isinstance(name,str) or name not in TOOLS:return fail(-32602,'Unknown tool')
        _,props,required,fn=TOOLS[name]
        args=params.get('arguments',{})
        if not isinstance(args,dict) or set(args)-set(props) or set(required)-set(args):
            return fail(-32602,'Invalid arguments')
        try:
            value=json.dumps(fn(**args),allow_nan=False,separators=(',',':'))
            error=False
        except ValueError as e:
            value=(str(e) if fn!=scene else 'No valid local scene. Saved catalog results were not substituted. Run python3 pod.py inspect for diagnostics.')
            error=True
        except Exception:
            value='Local evidence unavailable. Check files with the local CLI.'
            error=True
        return {'result':dict(content=[dict(type='text',text=value)],isError=error)}
    for line in sys.stdin.buffer:
        ident=None
        try:
            req=json.loads(line)
            if isinstance(req,dict):ident=req.get('id')
            reply=handle(req)
        except (ValueError,RecursionError):reply=fail(-32700,'Invalid JSON')
        if reply is not None:print(json.dumps(dict(jsonrpc='2.0',id=ident,**reply)),flush=True)
if __name__=='__main__':serve()
