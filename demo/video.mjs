// The older benchmark cut, local simulation only. The entry video is built by hosted/make_video.py.
// Records a captioned, silent 1600x900 video from the built page. Needs Chrome and ffmpeg.
//   node video.mjs [out.mp4]
import {spawn,execFileSync} from 'node:child_process'
import {mkdtempSync,rmSync,writeFileSync,readFileSync,existsSync} from 'node:fs'
import {tmpdir} from 'node:os'
import path from 'node:path'
import {pathToFileURL} from 'node:url'
const here=import.meta.dirname,out=path.resolve(process.argv[2]??path.join(here,'Benchmark.mp4')),dir=mkdtempSync(path.join(tmpdir(),'ptdv-'))
const chrome=spawn(process.env.CHROME??'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',['--headless=new','--remote-debugging-port=0','--no-first-run','--hide-scrollbars','--disable-extensions','--user-data-dir='+dir+'/p','about:blank'],{stdio:'ignore'})
const sleep=ms=>new Promise(r=>setTimeout(r,ms)),port=dir+'/p/DevToolsActivePort'
for(let i=0;i<100&&!existsSync(port);i++)await sleep(100)
const t=(await(await fetch(`http://127.0.0.1:${readFileSync(port,'utf8').split('\n')[0]}/json`)).json()).find(t=>t.type==='page')
const ws=new WebSocket(t.webSocketDebuggerUrl);await new Promise(r=>ws.onopen=r)
let id=0;const wait=new Map();ws.onmessage=m=>{const d=JSON.parse(m.data);if(d.id){wait.get(d.id)(d);wait.delete(d.id)}}
const cmd=(method,params={})=>new Promise((ok,no)=>{wait.set(++id,d=>d.error?no(Error(d.error.message)):ok(d.result));ws.send(JSON.stringify({id,method,params}))})
const js=async e=>{const r=await cmd('Runtime.evaluate',{expression:e,awaitPromise:true,returnByValue:true});if(r.exceptionDetails)throw Error(r.exceptionDetails.exception?.description);return r.result.value}
const list=[],srt=[];let n=0,clock=0,cap='',from=0
const stamp=s=>new Date(Math.round(s*1000)).toISOString().slice(11,23).replace('.',',')
const flush=()=>{if(cap)srt.push(`${srt.length+1}\n${stamp(from)} --> ${stamp(clock)}\n${cap}\n`)}
const hold=async s=>{await js(`Promise.all([...document.images].map(i=>i.decode().catch(()=>0)))`);const f=path.join(dir,++n+'.jpg');writeFileSync(f,Buffer.from((await cmd('Page.captureScreenshot',{format:'jpeg',quality:94})).data,'base64'));list.push(`file '${f}'\nduration ${s}`);clock+=s}
const say=async c=>{flush();cap=c;from=clock;await js(`document.getElementById('cap').textContent=${JSON.stringify(c)}`)}
const play=async(a,b)=>{for(let f=a;f<=b;f++){await js(`go(${f})`);await hold(1/15)}}
try{
 await cmd('Page.enable');await cmd('Emulation.setDeviceMetricsOverride',{width:1600,height:900,deviceScaleFactor:1,mobile:false});await cmd('Page.navigate',{url:pathToFileURL(path.join(here,'ProveTheDrop.html')).href})
 for(let i=0;i<100&&!await js(`!!document.getElementById('go')?.textContent`);i++)await sleep(100)
 await js(`document.head.insertAdjacentHTML('beforeend','<style>figure{height:300px!important}.after{display:none!important}main{padding-bottom:140px}#cap{position:fixed;inset:auto 0 0 0;height:84px;background:#142635;color:#fff;font:650 27px/1.2 -apple-system,sans-serif;display:grid;place-items:center;text-align:center;padding:0 60px;z-index:9}</style>');document.body.insertAdjacentHTML('beforeend','<div id="cap"></div>')`)
 await say('Both grippers read open. Both camera checks approve. Which block is free?');await hold(7)
 await js('guess(0)');await say('Lift both hands 30 mm. Keep the camera still.');await hold(1);await play(1,42)
 await say('A stays at 231 px. B rises from 231 to 212. It followed the hand.');await hold(6)
 await say('The robot lowers B and asks for review. Resting on the tray is not the same as released.');await play(43,66);await hold(5)
 await js('choose(1)');await say('Same block, same start. What if the robot just backs away?');await hold(3.5);await play(1,78)
 await say('The blind retreat carries the block away.');await hold(5)
 await js('choose(2)');await say('Blind retreat is a strong rival. With a weaker bond, it wins.');await hold(3.5);await play(1,78)
 await say('Its longer pull breaks the bond. The 30 mm lift stops 0.2 mm short.');await hold(6)
 await js('choose(3)');await say('Then we broke our own test. A stretchy bond fools the 30 mm lift.');await hold(3.5);await play(1,42);await hold(5)
 await say('A 52 mm lift takes the same time and catches it.');await play(43,66);await hold(4)
 await js(`document.getElementById('results').scrollIntoView()`);await say('1,200 new states, rules frozen first: 819 releases verified, no false approval.');await hold(7)
 await say('Blind retreat with a repeat look verified 824, a tie. The lift left 103 more blocks supported and was 1.56 s faster.');await hold(7)
 await js(`document.getElementById('simpler').scrollIntoView()`);await say('Second frozen test, 1,080 states: a simpler one-look version beat ours, 751 to 731. Both lift over the tray.');await hold(8)
 await js(`document.getElementById('chart').scrollIntoView({block:'center'})`);await say('It still has a limit: bonds that stretch past about 50 mm fool it.');await hold(6)
 await say('Everything in this video is local MuJoCo simulation with scripted faults. No hardware.');await hold(4);flush()
 const last=list.at(-1).split('\n')[0];writeFileSync(dir+'/list',list.join('\n')+'\n'+last+'\n')
 execFileSync('ffmpeg',['-v','error','-y','-f','concat','-safe','0','-i',dir+'/list','-vf','fps=30,format=yuv420p','-c:v','libx264','-crf','20','-movflags','+faststart','-map_metadata','-1','-t',clock.toFixed(3),out],{stdio:'inherit'})
 writeFileSync(out.replace(/\.mp4$/,'.srt'),srt.join('\n'));console.log(out,clock.toFixed(1)+' s',n+' captures')
}finally{ws.close();chrome.kill();await new Promise(r=>chrome.once('exit',r));rmSync(dir,{recursive:true,force:true,maxRetries:5,retryDelay:200})}
