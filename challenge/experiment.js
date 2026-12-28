(function(){
 const review=JSON.parse($('externalCases').textContent), summary=review.result;
 const copy=[
  'The block stays on the green tray. The jaw reading and the two images support release. The independent scorer confirms it.',
  'Watch the orange part over the red tray. The fingers opened, but the part followed them. The first check approved it. After lifting, the desk view fails the footprint check and the arm lowers for review.',
  'The bond stretches far enough for the part to look settled. The checker approves it, yet the simulated attachment is still active. Both lift methods missed this one.'
 ];
 let index=1,camera='side';
 function renderExample(){
  const row=summary.examples[index], obs=row.arms.probe52, e=obs.evidence;
  const frames=review.frames[row.id];
  $('exTitle').textContent='Pilot '+row.id+'   /   Jaw '+row.jaw_rad.toFixed(3)+' rad';
  for(const [img,which] of [['imgLow','low'],['imgHigh','high']]){
   $(img).src=frames[which][camera];
   $(img).alt='Local case '+row.id+', '+camera+' camera, '+(which==='low'?'before lifting':'after lifting')+'. '+copy[index];
  }
  $('exVerdict').textContent=obs.wrong?'False approval · bond still active':obs.verified?'Approved · released':'Review · still attached';
  $('exVerdict').className=obs.verified?'good':'warn';
  $('exRise').textContent='Gripper ↑ '+e.lift_mm.toFixed(1)+' mm';
  $('exWhy').textContent=copy[index];
  $('exSensors').textContent='The jaw read '+row.jaw_rad.toFixed(3)+' rad. The initial camera check '+(row.arms.photo.verdict==='done'?'approved the part.':'did not approve the part.')+' After the lift, '+e.desk_delta+' desk pixels changed'+(e.side_delta===null?'. The footprint check stopped the decision before the side measurement.':' and '+e.side_delta+' side pixels changed.')+' The scorer found '+(obs.bond?'an active bond.':'no active bond.');
  press($('exSide'),camera==='side');press($('exDesk'),camera==='desk');
  all('[data-example]').forEach(b=>press(b,Number(b.dataset.example)===index))
 }
 all('[data-example]').forEach(b=>b.onclick=()=>{index=Number(b.dataset.example);renderExample()});
 $('exSide').onclick=()=>{camera='side';renderExample()};
 $('exDesk').onclick=()=>{camera='desk';renderExample()};
 renderExample();
 function costs(){
  const w=Number($('cost').value),r=summary.dwell_main;
  const score=x=>x.verified-w*x.wrong,a=score(r.probe52),b=score(r.settled);
  $('units').textContent=String(w);
  $('fastScore').textContent=String(a);
  $('slowScore').textContent=String(b);
  $('preference').textContent=(a===b?'A tie.':(a>b?'The fast check':'The longer wait')+' leads by '+Math.abs(a-b)+' points.')+' The two scores meet at a penalty of '+((r.probe52.verified-r.settled.verified)/(r.probe52.wrong-r.settled.wrong))+'.';
 }
 $('cost').oninput=costs;costs();
 const labels={jaw:'Jaw alone',photo:'First look',one:'Lift + one look',probe52:'Lift + motion',settled:'Longer wait'};
 function tableTrial(){
  const key=$('trial').value, r=summary[key], g=r.probe52, a=r.one, t=r.settled;
  $('trialRows').innerHTML=Object.keys(labels).filter(k=>r[k]).map(k=>{
   const x=r[k];
   return '<tr><td>'+labels[k]+'</td><td>'+x.verified+'</td><td class="'+(x.wrong?'falsePositive':'highlight')+'">'+x.wrong+'</td><td>'+x.review+'</td><td>'+x.miss+'</td><td>'+x.seconds.toFixed(2)+' s</td></tr>'
  }).join('');
  let note;
  if(key==='public_main'){
   const results=summary.public_targets, n=Object.values(results).filter(Boolean).length;
   note='The longer wait met '+n+' of 4 published targets. All three had zero false approvals here. Waiting longer verified '+(a.verified-t.verified)+' fewer releases than one look, missing the one-point limit. The faster motion check trailed by '+(a.verified-g.verified)+'. Try the frozen feed next.';
  }else if(key==='main')note='The first look falsely approved '+r.photo.wrong+' cases. Both lifts missed case 787. The motion check verified '+(a.verified-g.verified)+' fewer releases than one look.';
  else if(key.includes('frozen'))note='One look approved '+a.wrong+' failures and '+a.verified+' real releases. The '+(t?'longer wait':'motion check')+' sent '+(t||g).review+' cases to review, including '+(t||g).released+' that were physically released.';
  else if(key==='dwell_main')note='The extra wait changed false approvals from '+g.wrong+' to '+t.wrong+' and verified releases from '+g.verified+' to '+t.verified+'. It added '+(t.seconds-g.seconds).toFixed(2)+' simulated seconds per check.';
  else note='A bond can stretch beyond the probe. '+(t?'The longer wait falsely approved '+t.wrong:'The motion check falsely approved '+g.wrong)+' of '+r.n+' cases here.';
  $('trialText').textContent=note;
 }
 $('trial').onchange=tableTrial;tableTrial();
 $('saveTrial').onclick=()=>{
  const a=document.createElement('a'),k=$('trial').value;
  a.href=URL.createObjectURL(new Blob([JSON.stringify({scope:'Local MuJoCo',group:k,methods:labels,results:summary[k]},null,2)],{type:'application/json'}));
  a.download='local-'+k+'.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000);
 };
})();
