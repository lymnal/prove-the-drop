const fs=require('fs'),sharp=require('sharp'),{spawn}=require('child_process'),{once}=require('events')
const W=1440,H=810,fps=24, ink='#091621', fg='#f5f7f5',muted='#aec3d2',mint='#6ce5c2',coral='#ff9d7d',gold='#ffd37e',ice='#a2ccff'
const out=process.argv[2]||'../../outputs/ProofOfDone_Lift.mp4'
const read=p=>JSON.parse(fs.readFileSync(p))
const primary=read('fresh/summary.json'), h=read('holdout/summary.json').all, a=read('additional.json').holdout
const label=(x,y,s,size,c=fg,weight=600,align='start')=>'<text text-anchor="'+align+'" x="'+x+'" y="'+y+'" font-family="Arial, sans-serif" font-size="'+size+'" font-weight="'+weight+'" fill="'+c+'">'+s+'</text>'
const box=(x,y,w,h,c,r=0)=>'<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" rx="'+r+'" fill="'+c+'"/>'
const svg=(s,w=W,h=H)=>Buffer.from('<svg xmlns="http://www.w3.org/2000/svg" width="'+w+'" height="'+h+'">'+s+'</svg>')
const section=(a,b)=>label(48,45,'PROOF OF DONE',20,mint,700)+label(262,45,a,19,muted)+label(1392,45,b,18,muted,600,'end')+box(48,67,1344,1,'#314657')
const title=s=>label(46,136,s,51)
const foot=(s,c=fg)=>label(48,705,s,30,c,500)+label(48,766,'ETHAN SAM     /     CYBERWAVE BUILDERS     /     SIMULATION TRACK',17,muted)+label(1392,766,'LOCAL MUJOCO    •    SO-101',17,muted,600,'end')
const crop=(x,k,y,t,c)=>box(x,162,664,55,'#182c3b',8)+label(x+20,198,k,22,muted)+label(x+643,198,t,22,c,700,'end')
const marker=(v,c,from)=>'<path d="M430 '+from+' h196" stroke="#fff" stroke-width="2" opacity=".85" stroke-dasharray="7 6"/><path d="M425 '+v+' h120" stroke="'+c+'" stroke-width="3"/><circle cx="425" cy="'+v+'" r="5" fill="'+c+'"/>'
const cache=new Map()
async function panel(id,num,marks){
 let key=[id,num,marks].join(':')
 if(cache.has(key))return cache.get(key)
 let p=sharp('../liftShots/'+id+'_'+num+'.png')
 if(marks)p=p.composite([{input:svg(marks,664,396)}])
 let b=await p.removeAlpha().png().toBuffer()
 if(cache.size>60)cache.clear()
 cache.set(key,b)
 return b
}
const pair=(head,sub,L,R,lcap,rcap,LC,RC,la,ra,mark1,mark2)=>({
 s:title(head)+crop(48,L,0,lcap,LC)+crop(728,R,0,rcap,RC)+foot(sub)+box(48,618,664,4,LC)+box(728,618,664,4,RC),
 left:[...la,mark1],right:[...ra,mark2]})
function table(heading,rows,cols,desc){
 let s=title(heading)+foot(desc)
 rows.forEach((row,i)=>{
  let y=205+i*78
  if(i===rows.length-1)s+=box(48,y-48,1344,70,'#113c3c',10)
  row.forEach((v,j)=>s+=label(cols[j],y,String(v),i?30:22,i===0?muted:i===rows.length-1?mint:fg,i?600:500,j?'end':'start'))
  if(i<rows.length-2)s+=box(48,y+24,1344,1,'#314657')
 })
 return {s}
}
const n=(t,a,b,x,y)=>Math.round(x+(y-x)*Math.min(1,Math.max(0,(t-a)/(b-a))))
function shot(t){
 let phase=t<10?'01    /    THE RELEASE':t<19?'02    /    ONE RETRY':t<28?'03    /    THE FIRST TEST':t<40?'04    /    A HARDER CASE':t<51?'05    /    THE HOLDOUT':'06    /    THE DECISION'
 let top=section(phase,t<28?'SIMULATION     /     INJECTED FAULTS':'SIMULATION     /     SYNTHETIC ATTACHMENTS')
 let v
 if(t<10){
  let f=n(t,5,7.9,0,30),reveal=t>=7.9
  v=pair(t<2?'Both robots report success.':t<5?'Which one let go?':reveal?'The block on the right rose 15 pixels.':'Lift both grippers 15 mm.',
  t<5?'Both vision checks pass. Both jaw sensors read open at 0.55 radians.':reveal?'The left block stayed in the tray. The right one is still attached.':'Watch the top edge of each block against the dashed line.',
  'A     /     TRIAL 201','B     /     TRIAL 101',reveal?'STAYED   •   0.2 px down':'APPROVED',reveal?'HELD   •   15 px up':'APPROVED',mint,reveal?coral:mint,[201,f],[101,f],
  t<5?'':marker(284,mint,284),t<5?'':reveal?marker(216,coral,276):marker(276,fg,276))
 }else if(t<19){
  let f=t<15?n(t,10,14,30,86):n(t,15,17.6,86,116),b=t>=17.6
  v=pair(t<14?'Lower the block and reopen once.':t<17.6?'Lift again to check the release.':'One clears. One stays attached.',
  t<14?'Both blocks followed the first lift. Only the left attachment clears on retry.':b?'The right trial stops here. The controller withholds approval.':'A second observation decides whether the robot can report success.',
  'TRIAL 101     /     TEMPORARY','TRIAL 102     /     PERSISTENT',b?'RELEASED':'CHECKING',b?'STOP':'CHECKING',b?mint:ice,b?coral:ice,[101,f],[102,f],b?marker(284,mint,284):'',b?marker(216,coral,276):'')
 }else if(t<28){
  let p=primary.initially_approved
  v=table('383 of 400 trials passed the first check.',[['Among those 383','False approvals','Placed','Reopens','Mean time'],
  ...[['Original','existing'],['Wait and recheck','wait'],['Blind retreat','blind'],['Reopen then lift*',null],['Lift then look','lift']].map(([name,k])=>{let r=k?p[k]:{false_approvals:0,final_placed:296,retries:383,mean_s:1.65};return [name,r.false_approvals,r.final_placed,r.retries,r.mean_s.toFixed(2)+' s']})],[64,669,890,1125,1369],
  t<23.5?'* Extra test in place. Lift-first saves 200 reopens but adds inspection moves.':'Across all 400 trials, blind retreat placed 300 blocks. Lift-first placed 296.')
 }else if(t<40){
  let f=n(t,30,33,0,30),g=t<36?n(t,31,35,36,84):n(t,36,39.4,84,132)
  v=pair(t<31?'A flexible attachment fooled the short lift.':t<36?'Same starting state. Two different checks.':'Lower it back and ask for review.',
  t<31?'The 15 mm check falsely approved 16 of 160 flexible attachment tests.':t<36?'The revised check reopens first, lifts 30 mm and waits longer.':'The block follows the gripper. Lower it gently and withhold approval.',
  '15 mm     /     LIFT FIRST','30 mm     /     REOPEN FIRST',t<33?'CHECKING':'FALSE APPROVAL',t<35?'CHECKING':'REVIEW',t<33?ice:coral,t<35?ice:gold,[1300,f],[1302,g],t>=33?marker(268,coral,284):'',t>=35&&t<36?marker(204,gold,284):'')
 }else if(t<51){
  v=table('256 new trials. Check support and attachment.',[['Method','Failed physics¹','Still attached¹','Approved','Mean time'],
  ...[['Original',a.existing],['Lift first, 15 mm',h.lift],['Reopen, 15 mm',h.local],['Blind retreat',a.blind],['Reopen, 30 mm',h.separate]].map(([s,r])=>[s,r.false_done,r.approved_attached,r.verified+r.false_done,(r.mean+1e-9).toFixed(2)+' s'])],[64,644,907,1144,1368],
  t<45.5?'¹ Among approvals. A block can pass the physics check while still attached.':'Both final methods approved 176. The revised check sent 80 to review.')
 }else{
  let last=t>=55.25
  v={s:title(last?'Would you let the robot call it done?':'What happened to the other 80 blocks?')+
  label(48,220,'TRIAL 130     /     AFTER THE LONGER CHECK',20,muted)+
  label(762,286,last?'176 approved':'48 left supported',49,mint)+
  label(762,338,last?'No approved block was still attached.':'All 48 were still attached.',27,fg,400)+
  label(762,443,last?'80 held for review':'32 still failed',48,gold)+
  label(762,496,last?'Blind retreat tied on approvals.':'They failed the final physics check.',27,fg,400)+
  label(762,570,last?'One simulated rig. No hardware tests.':'Blind retreat left all 80 failing that check.',26,muted,400)+
  foot(last?'Proof of Done     /     Check the outcome before reporting success.':'A supported block can still be attached to the gripper.'),left:[1302,132],end:true}
 }
 v.s=top+v.s
 return v
}
async function main(){
 const proc=spawn('ffmpeg',['-loglevel','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',W+'x'+H,'-r',String(fps),'-i','-','-i','../lift_sound.wav','-c:v','libx264','-preset','veryfast','-crf','16','-pix_fmt','yuv420p','-c:a','aac','-b:a','160k','-movflags','+faststart',out],{stdio:['pipe','inherit','inherit']})
 let last='',frame
 for(let i=0;i<60*fps;i++){
  const v=shot(i/fps),key=JSON.stringify(v)
  if(key!==last){
   let layers=[]
   if(v.left)layers.push({input:await panel(...v.left),left:48,top:v.end?241:218})
   if(v.right)layers.push({input:await panel(...v.right),left:728,top:218})
   frame=await sharp(svg(box(0,0,W,H,ink)+v.s)).composite(layers).removeAlpha().raw().toBuffer()
   if(frame.length!==W*H*3)throw Error('frame size')
   last=key
  }
  let b=Buffer.from(frame)
  b.fill(Buffer.from([108,229,194]),3*W*802,3*W*802+3*Math.floor(W*(i+1)/(60*fps)))
  if(!proc.stdin.write(b))await once(proc.stdin,'drain')
 }
 proc.stdin.end()
 if((await once(proc,'exit'))[0])throw Error('encode failed')
}
main().catch(e=>{console.error(e);process.exit(1)})
