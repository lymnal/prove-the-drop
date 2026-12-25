// Exercise the pure replay logic with in-memory controls, without a browser or network.
const fs=require('fs'),vm=require('vm'),assert=require('node:assert/strict')
const h=fs.readFileSync('index.html','utf8')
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
