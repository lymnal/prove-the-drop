// Exercise the pure replay logic with in-memory controls, without a browser or network.
const fs=require('fs'),vm=require('vm'),assert=require('node:assert/strict')
const h=fs.readFileSync(process.argv[2]||'ProofOfDone_Catalog.html','utf8')
const elements=Object.fromEntries([...h.matchAll(/ id="(\w+)"/g)].map(m=>[m[1],{style:{},setAttribute(k,v){this[k]=v},scrollIntoView(){}}]))
elements.payload.textContent=h.split('type="application/json">')[1].split('</script>')[0]
const data=JSON.parse(elements.payload.textContent)
const el=id=>elements[id]
let scheduled=null
const ctx={document:{getElementById:el},window:{scrollTo(){}},setTimeout:f=>{scheduled=f;return 1},clearTimeout(){scheduled=null}}
vm.runInNewContext(h.split('<script>')[1].split('</script>')[0],ctx)
let frames=0
for(let i=0;i<3;i++){
 el('s'+i).onclick()
 assert.match(el('status0').textContent,/Initially approved/)
 for(const v of ['side','desk']){
  el(v).onclick()
  for(let j=0;j<=el('bar').max;j++){
   el('bar').oninput({target:{value:j}})
   for(let k=0;k<2;k++){
    let p=el('img'+k).src
    assert.ok(p.startsWith('data:image/webp;base64,UklGR'))
    assert(!el('data'+k).textContent.includes('undefined'))
    frames++
   }
  }
 }
 assert.equal((el('readings').innerHTML.match(/<tr>/g)||[]).length,7)
 assert.ok(!el('readings').innerHTML.match(/undefined|NaN/))
 el('keyframe').onclick()
 assert.equal(el('bar').value,42)
 if(i===0)assert.match(el('note').innerHTML,/19 pixels/)
 el('reset').onclick()
 el('go').onclick()
 el('go').onclick()
 assert.equal(scheduled,null)
 el('go').onclick()
 for(let j=0;scheduled&&j<95;j++){let f=scheduled;scheduled=null;f()}
 assert.equal(el('status0').textContent,['Released','Missed tray','Released'][i])
 assert.equal(el('status1').textContent,'Review')
 assert.equal(el('bar').value,el('bar').max)
 assert.match(el('note').innerHTML,/attached|supported/)
 el('reset').onclick()
 assert.equal(el('bar').value,0)
 el('next').onclick()
}
assert.equal(data.csv.trim().split('\n').length,961)
assert.equal((el('rows').innerHTML.match(/<tr>/g)||[]).length,4)
console.log('Three comparisons, both angles, '+frames+' frame placements, playback, pause, reset, seek, final verdicts and 960 CSV rows passed.')

assert.deepEqual(data.table.return,[156,0,188,2.42])
assert.deepEqual(data.table.blind,[164,0,164,3.9])
const crypto=require('node:crypto')
for(let [hash,b64] of Object.entries(data.images))assert.equal(crypto.createHash('sha256').update(Buffer.from(b64,'base64')).digest('hex'),hash)
console.log('Verified all '+Object.keys(data.images).length+' unique image digests and the lift freeze-frame control.')

const downloads=[]
let content
ctx.Blob=class {constructor(parts){ content=parts[0] }}
ctx.URL={createObjectURL(){return 'offline'},revokeObjectURL(){}}
ctx.document.createElement=name=>({click(){downloads.push({name:this.download,content})}})
for(let i=0;i<3;i++){
 el('s'+i).onclick()
 el('evidence').onclick()
 const result=JSON.parse(downloads[i].content)
 assert.equal(result.hosted,false)
 assert.deepEqual(result.rows.map(x=>x.trial),[[5,182],[182,182],[222,222]][i])
}
el('csv').onclick()
assert.equal(downloads[3].content,data.csv)
console.log('Checked all three pair exports and the trial CSV against embedded records.')
