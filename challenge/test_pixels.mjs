import {spawnSync} from 'node:child_process'
import assert from 'node:assert/strict'
import {createRequire} from 'node:module'
const {inspect}=createRequire(import.meta.url)('./inspect.js')
const script=`
import sys
from PIL import Image
from pathlib import Path
for i in range(1,7):
    for j in (2,3):
        im=Image.open(Path('hosted/evidence_v2')/f'run_{i}'/f'look_{j}_side.jpg')
        assert im.size == (640,426)
        sys.stdout.buffer.write(im.convert('RGBA').tobytes())
`
const result=spawnSync(process.env.PYTHON || '.venv/bin/python',['-c',script],
    {cwd:new URL('../',import.meta.url),maxBuffer:24*1024**2})
assert.equal(result.status,0,result.error?.message||result.stderr?.toString())
const n=640*426*4,raw=result.stdout
assert.equal(raw.length,n*12)
const frame=i=>raw.subarray(n*i,n*(i+1))
const conditions=['clean','noisy','frozen','frozen + noise','late','missing']
const accepted=conditions.map(()=>[])
for(let i=0;i<6;i++){
  const a=frame(i*2),b=frame(i*2+1)
  const reports=[inspect(a,b),inspect(a,b,0,12),inspect(a,a),inspect(a,a,0,12),inspect(a,b,6000),inspect(a,null)]
  reports.forEach((r,j)=>{if(r.ok)accepted[j].push(i+1)})
  console.log(i+1,reports[0].why,'gripper',reports[0].tip,'block',reports[0].rise)
}
conditions.forEach((c,j)=>console.log(c,JSON.stringify(accepted[j])))
assert.deepEqual(accepted,[[1,4,6],[1,4,6],[],[],[],[]])
console.log('36 pixel checks passed on six source pairs, including synthetic perturbations.')
