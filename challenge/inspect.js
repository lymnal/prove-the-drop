// Secondary audit for this fixed 640 x 426 camera only. No run identifier,
// saved verdict, simulator position or ground-truth label enters this function.
function measure(pixels,noise=0) {
  if (!pixels || pixels.length !== 640*426*4) return null;
  let tip=-1, edge=-1, seen=0, seed=553;
  function channel(v) {
    if (!noise) return v;
    seed=(Math.imul(seed,1664525)+1013904223)>>>0;
    return Math.min(255,Math.max(0,v+Math.round(noise*(seed/2147483648-1))));
  }
  for (let y=50;y<245;y++) {
    let white=0,blue=0;
    for(let x=149;x<246;x++) {
      const i=(y*640+x)*4;
      const r=channel(pixels[i]),g=channel(pixels[i+1]),b=channel(pixels[i+2]);
      if(Math.min(r,g,b)>150 && Math.max(r,g,b)-Math.min(r,g,b)<35) white++;
      if(b-r>50 && b-g>35 && b>90) blue++;
    }
    if(white>=5) tip=y;
    if(blue>=5){if(edge<0)edge=y;seen++}
  }
  return tip<0 || edge<0 || seen<5 ? null : {tip,edge};
}
function inspect(before, after, ageMs=0, noise=0) {
  const a=measure(before),b=measure(after,noise);
  if(!a||!b) return {ok:false,why:'Missing visual evidence',tip:null,rise:null};
  const tip=a.tip-b.tip, rise=a.edge-b.edge;
  const why=!Number.isFinite(ageMs)||ageMs<0||ageMs>5000 ? 'Late observation'
         : tip<35 || tip>65 ? 'Lift not visible'
         : Math.abs(rise)>4 ? 'Block moved'
         : Math.abs(a.edge-203)>4 ? 'Outside tray reference'
         : 'Block stayed down';
  return {ok:why==='Block stayed down',why,tip,rise};
}
if(typeof module!=='undefined')module.exports={measure,inspect};
