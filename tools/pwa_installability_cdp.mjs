// Trusted CDP pipe: Chrome's PWA methods require the privileged browser
// connection, not a remotely attached WebSocket. Only a disposable profile.
import {spawn} from "node:child_process";
import {setTimeout as sleep} from "node:timers/promises";
const [executable,profile,base] = process.argv.slice(2);
const chrome=spawn(executable,[
  "--user-data-dir="+profile,"--remote-debugging-pipe","--no-first-run",
  "--no-default-browser-check","--no-sandbox","--disable-dev-shm-usage",
  "--disable-background-networking","--disable-component-update","--disable-sync",
  "--no-proxy-server","--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE localhost, EXCLUDE 127.0.0.1",
  "about:blank"
],{stdio:["ignore","ignore","pipe","pipe","pipe"]});
let lastError="";
chrome.stderr.on("data",chunk=>{lastError=(lastError+chunk.toString()).slice(-5000);});
let buffer=Buffer.alloc(0), nextId=0;
const pending=new Map();
chrome.stdio[4].on("data",chunk=>{
  buffer=Buffer.concat([buffer,chunk]);
  let i;
  while((i=buffer.indexOf(0))>=0){
    const line=buffer.subarray(0,i);buffer=buffer.subarray(i+1);
    if(!line.length)continue;
    const message=JSON.parse(line.toString());
    const task=pending.get(message.id);
    if(!task)continue;
    pending.delete(message.id);clearTimeout(task.timer);
    if(message.error)task.reject(Error(task.method+": "+message.error.message));
    else task.resolve(message.result);
  }
});
chrome.on("exit",code=>{
  for(const task of pending.values()){
    clearTimeout(task.timer);task.reject(Error("Browser exited "+code+" "+lastError));
  }
  pending.clear();
});
function send(method,params={},sessionId){
  const id=++nextId;
  return new Promise((resolve,reject)=>{
    const timer=setTimeout(()=>{pending.delete(id);reject(Error("CDP timeout: "+method+" "+lastError));},45000);
    pending.set(id,{resolve,reject,timer,method});
    chrome.stdio[3].write(JSON.stringify({id,method,params,...(sessionId?{sessionId}:{})})+"\0");
  });
}
const assert=(condition,message)=>{if(!condition)throw Error(message)};
async function evaluate(sessionId,expression){
  const {result,exceptionDetails}=await send("Runtime.evaluate",{expression,awaitPromise:true,returnByValue:true},sessionId);
  if(exceptionDetails)throw Error(exceptionDetails.exception?.description||exceptionDetails.text);
  return result.value;
}
async function until(sessionId,expression,description){
  const deadline=Date.now()+45000;
  while(Date.now()<deadline){
    try{if(await evaluate(sessionId,expression))return;}catch(error){
      if(!/context|Execution|Cannot find/i.test(error.message))throw error;
    }
    await sleep(250);
  }
  throw Error("Timed out: "+description);
}
// PWA.launch returns a tab target in newer Chromium. Runtime and Page
// domains live on its page target. Discover the newly created page explicitly.
async function pageTarget(returned, known, url){
  const deadline=Date.now()+20000;
  while(Date.now()<deadline){
    const {targetInfos}=await send("Target.getTargets");
    const direct=targetInfos.find(t=>t.targetId===returned&&t.type==="page");
    if(direct)return direct.targetId;
    const child=targetInfos.find(t=>t.type==="page"&&!known.has(t.targetId)&&t.url===url);
    if(child)return child.targetId;
    await sleep(250);
  }
  throw Error("No page target for "+returned+" "+url);
}
const observations=[],installed=new Set();
try{
  const version=await send("Browser.getVersion");
  for(const suffix of ["","phone/"]){
    const url=base+suffix,identity=new URL(suffix?"/words-that-kind-of-sound-similar-test":"/",url).href;
    const initial=new Set((await send("Target.getTargets")).targetInfos.map(t=>t.targetId));
    const created=await send("Target.createTarget",{url});
    const targetId=await pageTarget(created.targetId,initial,url);
    const {sessionId}=await send("Target.attachToTarget",{targetId,flatten:true});
    console.log("Opened page target",targetId,url);
    await until(sessionId,"!!window.RHYME_READY && !!navigator.serviceWorker?.controller","service worker ready");
    await evaluate(sessionId,"window.RHYME_READY.then(()=>true)");
    const m=await send("Page.getAppManifest",{},sessionId),manifest=m.manifest;
    assert(m.errors.length===0,JSON.stringify(m.errors));
    assert(manifest.id===identity && manifest.scope===url && manifest.startUrl===url && manifest.display==="kStandalone",
      JSON.stringify(manifest));
    const errors=(await send("Page.getInstallabilityErrors",{},sessionId)).installabilityErrors;
    assert(!errors.length,JSON.stringify(errors));
    await send("PWA.install",{manifestId:identity,installUrlOrBundleUrl:url});installed.add(identity);
    console.log("Installed",identity);
    const state=await send("PWA.getOsAppState",{manifestId:identity});
    await send("PWA.changeAppUserSettings",{manifestId:identity,displayMode:"standalone"});
    const beforeLaunch=new Set((await send("Target.getTargets")).targetInfos.map(t=>t.targetId));
    const launched=await send("PWA.launch",{manifestId:identity});
    const appTarget=await pageTarget(launched.targetId,beforeLaunch,url);
    console.log("Launched app target",launched.targetId,"page",appTarget);
    const {sessionId:app}=await send("Target.attachToTarget",{targetId:appTarget,flatten:true});
    await until(app,"location.href==="+JSON.stringify(url)+" && !!window.RHYME_READY","standalone launch");
    await evaluate(app,"window.RHYME_READY.then(()=>true)");
    await until(app,"matchMedia('(display-mode: standalone)').matches","standalone display mode");
    await send("Network.enable",{},app);
    await send("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0},app);
    await until(app,"!navigator.onLine","offline network emulation");
    await evaluate(app,"(()=>{const q=document.querySelector('#q');q.value='forget';q.dispatchEvent(new Event('input',{bubbles:true}));document.querySelector('#f').requestSubmit();return true})()");
    await until(app,"document.querySelector('#status strong')?.textContent==='forget' && !!document.querySelector('#results [data-w=regret]')","offline search");
    await send("Network.emulateNetworkConditions",{offline:false,latency:0,downloadThroughput:-1,uploadThroughput:-1},app);
    observations.push({url,manifest,installability_errors:errors,os_state:state,launch_target:launched,standalone:true,offline_search:true});
    await send("PWA.uninstall",{manifestId:identity});installed.delete(identity);
    await send("Target.closeTarget",{targetId});
  }
  console.log(JSON.stringify({browser:version.product,observations},null,2));
} finally {
  for(const id of installed)try{await send("PWA.uninstall",{manifestId:id});}catch(error){console.error(error.message)}
  try{await send("Browser.close");}catch{}
  chrome.kill();
}
