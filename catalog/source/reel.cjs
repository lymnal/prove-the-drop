// Run from repository root after motion.py and score_audio.py. Requires sharp and ffmpeg.
const fs=require('fs'), sharp=require('sharp'),{spawn}=require('child_process'),{once}=require('events');
const W=1440,H=900,fps=20, ink='#091824', mint='#64efd2',white='#f4f8fa',gray='#b3cad5',red='#ff957a',gold='#ffdc76';
const data=JSON.parse(fs.readFileSync('evidence/metrics.json')).all;
const verified=['pickup','open','other_tray'].reduce((n,k)=>n+data[k].verified,0)
const trials=fs.readFileSync('evidence/trials.jsonl','utf8').trim().split('\n').map(JSON.parse);
const cards=[
[5,'01    /    THE TEST','Did the robot let go?','Both cameras say yes. Look at the orange block in the red tray.','height_1_1','DESK CAMERA','SIDE CAMERA','Choose now     /     Released or still held?',gold],
[7,'01    /    THE REVEAL','The gripper is still closed.','The block looks low enough. The jaw angle contradicts the image.','height_1_1','CAMERAS    /    DONE','JAW    /    0.151 rad','The tray carries zero load. The fingers still press on the block.',red],
[6,'02    /    THE ATTEMPT','Five commands returned OK.','Watch the robot pick up the block and lower it into the tray.','height1','DESK CAMERA','SIDE CAMERA','The controller checks the result before it accepts completion.',gold,0,143],
[6,'02    /    ONE RETRY','Open. Retreat. Check again.','One recovery motion. A fresh pair of frames and a new jaw reading.','height1','DESK CAMERA','SIDE CAMERA','The gripper opens to 0.550 rad. The tray now supports 0.226 N.',mint,144,221],
[9,'03    /    THE OTHER FAILURE','An open jaw can be wrong, too.','The goal is the red tray. Follow the blue block.','original1','DESK CAMERA','SIDE CAMERA','The arm releases in the green tray. The encoder alone approves.',red,0,178],
[9,'03    /    RECOVERY','Both views locate the misplaced block.','The robot picks it up again and moves it to the requested tray.','original1','DESK CAMERA','SIDE CAMERA','The simulation confirms support in the red tray after one retry.',mint,179,372],
[9,'04    /    A MISSED PICKUP','The jaw closed too loosely.','All commands returned OK, but the blue block stayed on the desk.','original8','DESK CAMERA','SIDE CAMERA','The cameras locate it at the pickup mark.',red,0,178],
[9,'04    /    RECOVERY','Try the grasp again.','The desk image gives a new pickup point. The side view confirms it.','original8','DESK CAMERA','SIDE CAMERA','The arm makes one more attempt, then checks the placement.',mint,179,371],
[8,'05    /    THE COMPARISON','Same scene. Three decisions.','First verdicts across 472 local trials with 247 failed placements.',null,'','','A review withholds approval. Only the combined policy controls recovery.',gold],
[8,'06    /    THE INDEPENDENT CHECK','What counts as success?','A separate physics check runs for 100 ms on a copy of the scene.','height_1_2','DESK CAMERA','SIDE CAMERA','Centered, stationary, supported by the tray and free of finger pressure.',mint],
[7,'07    /    LIMITS','Some failures need a person.','The policy only retries inside three recognized recovery regions.',null,'','','The study uses one calibrated SO-101 rig and simulated sensor readings.',gold],
[7,'08    /    PROOF OF DONE','What did the robot actually do?','A command receipt says the software ran. The next observation checks the result.','original_1_2','RED TRAY    /    VERIFIED','SIDE CAMERA    /    VERIFIED','Ethan Sam      /      Proof of Done      /      Local MuJoCo experiment',mint]
];
function text(x,y,s,z,c=white,b=600){return '<text x="'+x+'" y="'+y+'" font-family="Arial,sans-serif" font-weight="'+b+'" font-size="'+z+'" fill="'+c+'">'+s+'</text>'}
function svg(h,s){return Buffer.from('<svg xmlns="http://www.w3.org/2000/svg" width="1440" height="'+h+'"><rect width="1440" height="'+h+'" fill="'+ink+'"/>'+s+'</svg>')}
async function raw(h,s){return sharp(svg(h,s)).removeAlpha().raw().toBuffer()}
async function main(){
 const proc=spawn('ffmpeg',['-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s','1440x900','-r','20','-i','-','-i','../theme.wav','-c:v','libx264','-preset','veryfast','-crf','16','-pix_fmt','yuv420p','-c:a','aac','-b:a','128k','-movflags','+faststart','../../outputs/ProofOfDone_Demo.mp4'],{stdio:['pipe','inherit','inherit']})
 let total=0;
 for(const [sec,tag,title,sub,caseId,l,r,desc,color,start,end] of cards){
 let top=await raw(240,text(56,48,'PROOF OF DONE      /      '+tag,21,mint)+text(1115,48,'LOCAL MUJOCO   •   SO-101',18,gray)+text(54,121,title,54)+text(56,171,sub,28,gray,400)+text(56,218,l,18,color)+text(752,218,r,18,color));
 let bottom=await raw(180,text(56,62,desc,28,white)+text(56,120,'ETHAN SAM     /     CYBERWAVE BUILDERS     /     SIMULATION TRACK',17,gray)+text(1195,120,'DEC 2026',18,gray));
 let still
 if(!caseId){
 let content=''
 let rows=sec===8?[['Method','False approvals','Reviews','Valid approvals'],...['camera','encoder','combined'].map((k,i)=>{let s=data[k];return [['Two cameras','Jaw angle','Combined'][i],s.false_done+' / 247',s.failed_review+s.placed_review,s.accepted+' / 225']})]:
 [['Trial outcome','Count'],['Valid placements sent to review',data.combined.placed_review+' / 225'],['Failures with a verified recovery',verified+' / 247'],['Failures left without a verified recovery',247-verified+' / 247']]
 rows.forEach((row,i)=>{row.forEach((s,j)=>content+=text((sec===8?[58,536,870,1100]:[58,1090])[j],59+i*115,s,i?35:24,i===0?gray:i===3?color:white));content+='<path d="M56 '+(90+i*115)+'h1328" stroke="#344958"/>'})
 still=await raw(480,content)
 }
 for(let k=0;k<fps*sec;k++){
 if(caseId&&(!still||start!=null)){
 let file=v=>start==null?'evidence/'+caseId+'_'+v+'.png':'../frames/'+caseId+'/'+v+String(Math.round(start+(end-start)*k/(fps*sec-1))).padStart(3,'0')+'.png'
 still=await sharp({create:{width:W,height:480,channels:3,background:ink}}).composite([{input:file('desk'),left:0,top:0},{input:file('side'),left:720,top:0}]).removeAlpha().raw().toBuffer()
 }
 total++
 const tick=Buffer.from(bottom);tick.fill(Buffer.from([100,239,210]),3*W*171,3*W*171+3*Math.floor(W*total/1800))
 const frame=Buffer.concat([top,still,tick])
 if(frame.length!==W*H*3)throw Error(frame.length)
 if(k===fps*sec-1)await sharp(frame,{raw:{width:W,height:H,channels:3}}).resize(600).png().toFile('../card'+total+'.png')
 if(!proc.stdin.write(frame))await once(proc.stdin,'drain')
 }
 }
 proc.stdin.end();const [code]=await once(proc,'exit');if(code||total!==1800)throw Error('Encoding failed')
}
main().catch(e=>{console.error(e);process.exit(1)})
