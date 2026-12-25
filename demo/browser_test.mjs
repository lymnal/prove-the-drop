// Real-browser checks of the built page in headless Chrome with a throwaway profile. No packages needed.
//   node browser_test.mjs [page.html] [screenshot_dir]
import {spawn} from 'node:child_process'
import {mkdtempSync,mkdirSync,rmSync,writeFileSync,readFileSync,existsSync,readdirSync} from 'node:fs'
import {tmpdir} from 'node:os'
import path from 'node:path'
import {pathToFileURL} from 'node:url'
import assert from 'node:assert/strict'
const here=import.meta.dirname,page=path.resolve(process.argv[2]??path.join(here,'ProveTheDrop.html')),shots=path.resolve(process.argv[3]??path.join(here,'screenshots'))
mkdirSync(shots,{recursive:true})
const CHROME=process.env.CHROME??'/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
const profile=mkdtempSync(path.join(tmpdir(),'ptd-')),down=path.join(profile,'downloads');mkdirSync(down)
const chrome=spawn(CHROME,['--headless=new','--remote-debugging-port=0','--no-first-run','--no-default-browser-check','--disable-extensions','--user-data-dir='+profile,'about:blank'],{stdio:'ignore'})
const sleep=ms=>new Promise(r=>setTimeout(r,ms))
const file=path.join(profile,'DevToolsActivePort')
for(let i=0;i<300&&!existsSync(file);i++)await sleep(100)
const port=readFileSync(file,'utf8').split('\n')[0]
const target=(await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find(t=>t.type==='page')
const ws=new WebSocket(target.webSocketDebuggerUrl);await new Promise(r=>ws.onopen=r)
let id=0;const wait=new Map(),errors=[],requests=[]
ws.onmessage=m=>{const d=JSON.parse(m.data);if(d.id){wait.get(d.id)(d);wait.delete(d.id)}else if(d.method==='Runtime.exceptionThrown')errors.push(d.params.exceptionDetails.text);else if(d.method==='Network.requestWillBeSent'&&!/^(file|data|blob):/.test(d.params.request.url))requests.push(d.params.request.url)}
const cmd=(method,params={})=>new Promise((ok,no)=>{wait.set(++id,d=>d.error?no(Error(method+': '+d.error.message)):ok(d.result));ws.send(JSON.stringify({id,method,params}))})
const js=async e=>{const r=await cmd('Runtime.evaluate',{expression:e,awaitPromise:true,returnByValue:true});if(r.exceptionDetails)throw Error(r.exceptionDetails.exception?.description??r.exceptionDetails.text);return r.result.value}
const text=i=>js(`document.getElementById('${i}').innerText`)
const key=async(k,code=k)=>{const vk={' ':32,ArrowRight:39,ArrowLeft:37,Tab:9,Enter:13}[k]??k.charCodeAt(0),t=k===' '?' ':k==='Enter'?'\r':k.length===1?k:undefined;await cmd('Input.dispatchKeyEvent',{type:'keyDown',key:k,code,windowsVirtualKeyCode:vk,text:t});await cmd('Input.dispatchKeyEvent',{type:'keyUp',key:k,code,windowsVirtualKeyCode:vk})}
const tap=async i=>{const [x,y]=await js(`(()=>{const e=document.getElementById('${i}');e.scrollIntoView({block:'nearest'});const r=e.getBoundingClientRect();return[r.x+r.width/2,r.y+r.height/2]})()`);for(const type of['mousePressed','mouseReleased'])await cmd('Input.dispatchMouseEvent',{type,x,y,button:'left',clickCount:1})}
const until=async(f,label,ms=20000)=>{for(const t=Date.now();Date.now()-t<ms;await sleep(80))if(await f())return;throw Error('Timed out: '+label)}
const open=async(w,h,reduced=false)=>{await cmd('Emulation.setDeviceMetricsOverride',{width:w,height:h,deviceScaleFactor:w<700?2:1,mobile:w<700});await cmd('Emulation.setEmulatedMedia',{features:[{name:'prefers-reduced-motion',value:reduced?'reduce':'no-preference'}]});await cmd('Page.navigate',{url:pathToFileURL(page).href});await until(()=>js(`document.readyState==='complete'&&!!document.getElementById('go')?.textContent`),'load')}
const shot=async n=>{await js(`Promise.all([...document.images].map(i=>i.decode().catch(()=>0)))`);const r=await cmd('Page.captureScreenshot',{format:'png'});writeFileSync(path.join(shots,n+'.png'),Buffer.from(r.data,'base64'))}
let n=0;const check=async(name,f)=>{await f();n++;console.log('ok',name)}
let failed=null
try{
 for(const d of['Page','Runtime','Network'])await cmd(d+'.enable')
 await cmd('Browser.setDownloadBehavior',{behavior:'allow',downloadPath:down})
 for(const[name,w,h]of[['desktop',1280,800],['laptop',1366,700],['phone',390,844],['small phone',375,667]])await check(name+': controls above the fold, no sideways scroll, nothing over the buttons',async()=>{
  await open(w,h);await shot(name.replace(' ','_')+'_start')
  const r=await js(`(()=>{const f=id=>{const r=document.getElementById(id).getBoundingClientRect();return{b:r.bottom,h:r.height,top:document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)?.id===id}};return{go:f('go'),g0:f('g0'),reset:f('reset'),wide:document.documentElement.scrollWidth-innerWidth}})()`)
  assert.ok(r.wide<=0,'sideways scroll '+r.wide);for(const k of['go','g0','reset']){assert.ok(r[k].b<=h,k+' ends at '+Math.round(r[k].b)+' of '+h);assert.ok(r[k].top,k+' is covered')}})
 await check('desktop: predict, play, pause at the lift, finish with distinct labels',async()=>{
  await open(1280,800);await tap('g0');assert.equal(await js(`document.getElementById('g0').getAttribute('aria-pressed')`),'true')
  await tap('go');await until(()=>js('frame===42'),'lift pause');assert.match(await text('note'),/231 to 212/);assert.match(await text('e1'),/231 → 212 px/);assert.match(await text('e0'),/231 → 231 px/);assert.match(await text('w1'),/\+30 mm/);await shot('desktop_lift')
  await until(()=>js('frame===end'),'end');assert.match(await text('c0'),/Released/);assert.match(await text('c1'),/Supported, still attached/);assert.match(await text('note'),/You called it/)
  const [a,b]=await js(`[0,1].map(i=>getComputedStyle(document.getElementById('c'+i)).backgroundImage+getComputedStyle(document.getElementById('c'+i)).backgroundColor)`);assert.notEqual(a,b);await shot('desktop_end')})
 await check('replay and reset',async()=>{await tap('go');await until(()=>js('frame>2&&frame<20'),'replay');await tap('reset');assert.equal(await js('frame'),0);assert.equal(await js('pick'),null)})
 await check('all four comparisons end as recorded',async()=>{for(const[i,l,r]of[[0,/Released/,/Supported, still/],[1,/Carried away/,/Supported, still/],[2,/Released/,/Supported, still/],[3,/Approved, but still attached/,/Supported, still/]]){await tap('s'+i);await js('stop();go(end)');assert.match(await text('c0'),l);assert.match(await text('c1'),r);await shot('scene'+(i+1)+'_end')}})
 await check('every frame and view renders',async()=>{assert.equal(await js(`(async()=>{let bad=0;for(const h in D.images){const i=new Image();i.src='data:image/webp;base64,'+D.images[h];try{await i.decode()}catch{bad++}}for(let s=0;s<4;s++){choose(s);for(const v of['side','desk']){setView(v);for(let f=0;f<=end;f++){go(f);if(/undefined|NaN/.test(document.getElementById('panes').innerHTML.replace(/base64,[^"]+/g,'')))bad++}}}return bad})()`),0)})
 await check('header link jumps to the Cyberwave runs',async()=>{await open(1280,800);await js(`document.querySelector('header a').click();0`);await until(()=>js(`Math.abs(document.getElementById('hosted').getBoundingClientRect().top)<60`),'jump')})
await check('keyboard only',async()=>{await open(1280,800);await key('3','Digit3');assert.equal(await js('scene'),2);await key('ArrowRight');await key('ArrowRight');await key('ArrowLeft');assert.equal(await js('frame'),1);await key(' ','Space');assert.equal(await js('playing'),true);await key(' ','Space');assert.equal(await js('playing'),false)
  await open(1280,800);for(let i=0;i<20&&await js(`document.activeElement.id`)!=='go';i++)await key('Tab');assert.equal(await js(`document.activeElement.id`),'go');assert.match(await js(`getComputedStyle(document.activeElement).outlineStyle`),/solid/);await key('Enter','Enter');assert.equal(await js('playing'),true)})
 await check('reduced motion jumps between key frames',async()=>{await open(1280,800,true);await js(`window.seen=[];const d0=draw;draw=()=>{seen.push(frame);d0()};0`);await tap('go');await until(()=>js('frame===end'),'end',9000);assert.deepEqual(await js('[...new Set(seen)]'),[18,42,66])})
 await check('phone: lift and end states',async()=>{await open(390,844);await tap('freeze');await shot('phone_lift');await js('go(end)');await shot('phone_end');assert.ok(await js('document.documentElement.scrollWidth<=innerWidth'))})
 await check('downloads match the embedded records and the raw ledgers',async()=>{await open(1280,800);for(const b of['evidence','csvOld','csvNew'])await tap(b);await until(()=>readdirSync(down).filter(f=>!f.endsWith('crdownload')).length===3,'downloads')
  const e=JSON.parse(readFileSync(path.join(down,'prove-the-drop-evidence.json'),'utf8')),root=path.resolve(here,'..'),rows=readFileSync(path.join(root,'catalog/source/catalog_run/ledger.jsonl'),'utf8').trim().split('\n').map(JSON.parse)
  for(const[k,t,p]of[['5_return',5,'return'],['182_return',182,'return'],['182_blind',182,'blind'],['222_return',222,'return'],['222_blind',222,'blind']]){assert.deepEqual(e.clips[k].outcome,rows[t-1].arms[p]);assert.deepEqual(e.clips[k].first,rows[t-1].first)}
  const csv=readFileSync(path.join(down,'original-240-trials.csv'),'utf8').trim().split(/\r?\n/).slice(1).map(l=>l.split(','));assert.equal(csv.length,960)
  for(const c of csv){const a=rows[c[0]-1].arms[c[2]];assert.deepEqual([c[3],+c[4],+c[5],+c[7],+c[8],+c[9]],[a.verdict,+a.supported,+a.bond,+a.verified,+a.wrong,a.seconds])}
  const hold=new Map(readFileSync(path.join(here,'../holdout/ledger.jsonl'),'utf8').trim().split('\n').map(JSON.parse).map(r=>[r.case.id,r])),neu=readFileSync(path.join(down,'new-test-trials.csv'),'utf8').trim().split(/\r?\n/).slice(1).map(l=>l.split(','))
  assert.ok(neu.length>=8000,'rows '+neu.length);for(const c of neu){const a=hold.get(+c[0]).arms[c[7]];assert.deepEqual([c[8],+c[9],+c[10],+c[11],+c[12],+c[13]],[a.verdict,+a.verified,+a.wrong,+a.supported,+a.bond,a.seconds])}})
 await check('whole page screenshot, no script errors, no network requests',async()=>{await js(`document.getElementById('results').scrollIntoView()`);await shot('desktop_results');await js(`document.getElementById('chart').scrollIntoView({block:'center'})`);await shot('desktop_chart');await open(390,844);await js(`document.getElementById('results').scrollIntoView()`);await shot('phone_results');assert.deepEqual(errors,[]);assert.deepEqual(requests,[])})
 console.log(n+' browser checks passed')
}catch(e){failed=e;console.error('FAILED after',n,'checks:',e.message)}
ws.close();chrome.kill();await new Promise(r=>chrome.once('exit',r));rmSync(profile,{recursive:true,force:true,maxRetries:5,retryDelay:200});process.exit(failed?1:0)
