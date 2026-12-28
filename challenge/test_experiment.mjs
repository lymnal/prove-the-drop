// Exercise the controls using the shipped records without a browser or a network.
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
import assert from 'node:assert/strict';
const page=readFileSync('index.html','utf8');
const raw=page.split('id="externalCases">')[1].split('</script>')[0];
const data=JSON.parse(raw);
const els=Object.create(null);
function $(id){
 assert(page.includes('id="'+id+'"'));
 return els[id]??={};
}
$('externalCases').textContent=raw;
$('trial').value='main';$('cost').value='5';
const buttons=Array.from(page.matchAll(/data-example="(\d)"/g),m=>({dataset:{example:m[1]}}));
const ctx={$,all:sel=>buttons,press:(el,on)=>{el.pressed=on}};
const code=readFileSync('challenge/experiment.js','utf8');
assert(page.includes(code));
vm.runInNewContext(code,ctx,{timeout:2000});
assert.equal(buttons.length,3);
for(const [i,id] of [1,7,18].entries()){
 buttons[i].onclick();
 assert(buttons[i].pressed);
 for(const [view,el] of [['desk','exDesk'],['side','exSide']]){
  $(el).onclick();
  assert.equal($('imgLow').src,data.frames[id].low[view]);
  assert.equal($('imgHigh').src,data.frames[id].high[view]);
  assert($('exTitle').textContent.includes('0.551'));
  assert($('exVerdict').textContent.startsWith(['Approved','Review','False approval'][i]));
 }
}
for(const key of ['public_main','public_frozen','public_stretch','main','frozen','pilot_stretch','dwell_main','dwell_frozen','dwell_stretch']){
 $('trial').value=key;
 $('trial').onchange();
 assert(!/undefined|NaN/.test($('trialRows').innerHTML+$('trialText').textContent));
 assert.equal($('trialRows').innerHTML.split('<tr>').length-1,key.startsWith('dwell')||key.startsWith('public')?3:4);
}
console.log('3 examples × 2 views and 9 local result groups checked');

for(let i=0;i<=20;i++){
 $('cost').value=i;
 $('cost').oninput();
 assert.equal($('fastScore').textContent,String(707-i*5));
 assert.equal($('slowScore').textContent,'687');
 assert($('preference').textContent.startsWith(i===4?'A tie':i>4?'The longer':'The fast'));
}
console.log('All 21 cost settings checked');
