const fs=require('fs'),sharp=require('sharp'),{spawn}=require('node:child_process'),{once}=require('node:events')
const out=process.argv[2]||'ProofOfDone_Catalog.mp4'
const W=1440,H=810,rate=24,len=48,bg='#0a1924',fg='#f5fbff',muted='#aec9d8',mint='#79edc1',gold='#ffd177',red='#ff9586'
const box=(x,y,w,h,c)=>'<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" fill="'+c+'"/>'
const txt=(x,y,s,size,c=fg,w=600,end=false)=>'<text x="'+x+'" y="'+y+'" font-family="Arial,sans-serif" font-size="'+size+'" font-weight="'+w+'" text-anchor="'+(end?'end':'start')+'" fill="'+c+'">'+s+'</text>'
const svg=s=>Buffer.from('<svg xmlns="http://www.w3.org/2000/svg" width="1440" height="810">'+s+'</svg>')
const img=(name,view,index)=>'../catalog_shots/'+name+'_'+view+'_'+index+'.webp'
const summary=JSON.parse(fs.readFileSync('catalog_run/summary.json')).all
const canvas=(t,part,head,body)=>box(0,0,W,H,bg)+txt(48,45,'PROOF OF DONE    /    '+part,20,mint)+txt(1392,45,'CYBERWAVE SO-101    /    LOCAL MUJOCO',18,muted,600,true)+txt(46,119,head,50)+txt(48,704,body,28,fg,500)+txt(48,765,'ETHAN SAM    /    CYBERWAVE BUILDERS    /    SIMULATION TRACK',17,muted)+txt(1392,765,'SYNTHETIC FAULTS   •   SLOWED REPLAY',17,muted,600,true)
const panel=(left,name,c)=>box(left,152,659,52,'#183344')+txt(left+15,186,name,22,c)+box(left,643,659,4,c)
const mark=(left,y,c)=>'<path d="M'+(left+397)+' 512 h196" stroke="white" stroke-width="2" stroke-dasharray="6 6"/><path d="M'+(left+397)+' '+y+' h108" stroke="'+c+'" stroke-width="4"/><circle cx="'+(left+397)+'" cy="'+y+'" r="5" fill="'+c+'"/>'
const n=(t,a,b,x,y)=>Math.round(x+(y-x)*Math.min(1,Math.max(0,(t-a)/(b-a))))
function shot(t){
 let side=t<14
 if(t<34){
  let header,body,ll,rr,lc=mint,rc=mint,j,k,L,R,part,extra=''
  if(side){
   part='01    /    TEST THE RELEASE'
   header=t<4?'Which robot let go?':t<8?'Reopen once. Lift 30 mm.':'The right block followed the gripper.'
   body=t<4?'Both jaws read open. Both vision checks passed. Watch the blue blocks.':t<8?'The dashed lines mark the starting height of each block.':t<10?'The left block stayed in the tray. The right one rose 19 sensor pixels.':'Lower the right block for review. It is supported again, but still attached.'
   L='5_return';R='182_return'
   j=n(t,4,8,0,42);k=t<10?j:n(t,10,12.6,42,66)
   ll='A    /    TRIAL 005      '+(t<4?'APPROVED':t<8?'CHECKING':'RELEASED')
   rr='B    /    TRIAL 182      '+(t<4?'APPROVED':t<8?'CHECKING':'REVIEW')
   if(t>=8)rc=gold
   if(t>=3.4)extra=mark(48,512,mint)+mark(733,t>=8&&t<10?460:512,rc)
  }else{
   let alt=t>=24,base=alt?24:14,trial=alt?'222':'182'
   part=alt?'03    /    THE COUNTEREXAMPLE':'02    /    SAME STARTING STATE'
   header=alt?'Sometimes blind retreat wins.':'What if the robot simply retreats?'
   body=alt?(t<29?'A weaker attachment breaks during the longer retreat. Watch the left tray.':'Only the left block is free. The shorter check leaves this case for review.'):(t<19?'Trial 182 again. This time compare two actions from the same starting pose.':'Both blocks remain attached. Only the right block has tray support.')
   L=trial+'_blind';R=trial+'_return'
   j=n(t,base+.8,base+6.8,0,78);k=Math.min(66,j)
   lc=t>=base+6.8?(alt?mint:red):fg;rc=t>=base+5.9?gold:fg
   ll='TRIAL '+trial+'    /    BLIND RETREAT'+(t>=base+6.8?(alt?'    •    RELEASED':'    •    MISS'):'')
   rr='TRIAL '+trial+'    /    CHECK AND LOWER'+(t>=base+5.9?'    •    REVIEW':'')
  }
  return {s:canvas(t,part,header,body)+panel(48,ll,lc)+panel(733,rr,rc),extra,side,clips:[img(L,side?'side':'desk',j),img(R,side?'side':'desk',k)]}
 }
 if(t<43){
  let s=canvas(t,'04    /    THE TRADEOFF','240 paired trials on the adapted SO-101.',t<38.5?'Blind retreat confirmed eight more releases. Neither approach falsely approved one.':'Lowering left 32 more blocks supported than stopping high. All 32 were still attached.')
  const rows=[['Method','Verified releases','False approvals','Supported','Mean time']]
  for(let [k,title] of Object.entries({static:'Initial check',blind:'Blind retreat',stop_high:'Lift and stop high',return:'Lift and lower on doubt'})){
   let r=summary[k];rows.push([title,r.verified,r.wrong,r.supported,r.mean_s.toFixed(2)+' s'])
  }
  rows.forEach((row,i)=>{
   let y=204+i*92;if(i===4)s+=box(48,y-54,1344,83,'#103c3c')
   row.forEach((v,j)=>s+=txt([62,715,989,1195,1370][j],y,v,i?29:22,!i?muted:i===4?mint:fg,600,j>0))
   if(i<3)s+=box(48,y+34,1344,1,'#334b58')
  })
  return {s}
 }
 let s=canvas(t,'05    /    TRY IT','Would you approve the release?', 'Adapted Cyberwave catalog model. Local simulation with scripted faults.')
 s+=txt(766,285,'Open the interactive replay.',37,mint)+txt(766,365,'1    Test both lifts.',30)+txt(766,430,'2    Switch to the full arm.',30)+txt(766,495,'3    Find the case where retreat wins.',30)+txt(766,582,'No account or installation needed.',25,muted,400)
 return {s,clips:[img('182_return','desk',66)]}
}
async function main(){
 const proc=spawn('ffmpeg',['-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','1440x810','-r','24','-i','-','-i','../lift_sound.wav','-af','afade=t=out:st=45:d=3','-t','48','-c:v','libx264','-preset','veryfast','-crf','16','-pix_fmt','yuv420p','-c:a','aac','-movflags','+faststart',out],{stdio:['pipe','inherit','inherit']})
 let prior,frame
 for(let i=0;i<len*rate;i++){
  let a=shot(i/rate),key=JSON.stringify(a)
  if(key!==prior){
   let layers=[]
   for(let j=0;j<(a.clips||[]).length;j++)layers.push({left:j?733:48,top:a.side?226:204,input:await sharp(a.clips[j]).resize(659).png().toBuffer()})
   if(a.extra)layers.push({input:svg(a.extra),left:0,top:0})
   frame=await sharp(svg(a.s)).composite(layers).removeAlpha().raw().toBuffer()
   if(frame.length!==W*H*3)throw Error('Bad frame')
   prior=key
  }
  const b=Buffer.from(frame)
  b.fill(Buffer.from([121,237,193]),3*W*801,3*W*801+3*Math.floor(W*(i+1)/(len*rate)))
  if(!proc.stdin.write(b))await once(proc.stdin,'drain')
 }
 proc.stdin.end();if((await once(proc,'exit'))[0])throw Error('Encoding failed')
}
main().catch(err=>{console.error(err);process.exit(1)})
