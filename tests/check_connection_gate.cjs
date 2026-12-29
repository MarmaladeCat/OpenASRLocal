/* Actual shared gate; deterministic clock, full-body and authentication races. */
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const root=path.resolve(__dirname,'..');
const code=fs.readFileSync(path.join(root,'src/openlocalasr/api/web/connection.js'),'utf8');
const response=(status=200,data={})=>({status,ok:status<400,headers:new Map(),json:async()=>data});
function harness() {
  let now=0,sequence=0;
  const timers=new Map(),events={},requests=[],content={inert:true};
  const elements={connection:{hidden:false},connectionMessage:{textContent:''},
    connectionRetry:{addEventListener:(name,fn)=>events['retry-'+name]=fn}};
  const document={hidden:false,documentElement:{lang:'en',dataset:{}},
    createElement:()=>({setAttribute(){},remove(){}}),
    getElementById:id=>elements[id],querySelectorAll:()=>[content],
    addEventListener:(name,fn)=>events[name]=fn};
  const context={document,AbortController,DOMException,console,
    setTimeout:(fn,ms)=>{timers.set(++sequence,{fn,time:now+ms});return sequence;},
    clearTimeout:id=>timers.delete(id),
    fetch:async(url,options)=>{requests.push({url,method:options.method||'GET',signal:options.signal,time:now});return response();},
    addEventListener:(name,fn)=>events[name]=fn};
  context.window=context;vm.runInNewContext(code,context);
  const flush=async()=>{for(let i=0;i<80;i++)await Promise.resolve();};
  async function advance(delta) {
    const target=now+delta;
    for(;;) {
      const next=[...timers.entries()].sort((a,b)=>a[1].time-b[1].time)[0];
      if(!next||next[1].time>target)break;
      timers.delete(next[0]);now=next[1].time;next[1].fn();await flush();
    }
    now=target;await flush();
  }
  return {context,gate:context.pageConnection,document,events,requests,content,elements,timers,flush,advance};
}
async function main() {
  const checks=[];
  {
    const h=harness(),g=h.gate;let count=0;
    h.context.fetch=async()=>{count++;return response(503);};
    g.start(async signal=>{if(!(await g.request('/required',{signal})).ok)throw Error('unavailable');});
    await h.flush();await h.advance(300000);
    assert.equal(count,6);assert.equal(h.timers.size,0);assert.equal(g.ready,false);
    await assert.rejects(g.request('/submit',{method:'POST'}),/Reconnect/);assert.equal(count,6);
    h.context.fetch=async()=>response();g.retry();await h.flush();assert(g.ready);
    checks.push('six-failure budget; writes blocked, never replayed; explicit recovery');
  }
  {
    const h=harness(),g=h.gate;let bodies=0,aborted=0,finish;
    h.context.fetch=async(_,options)=>{
      options.signal.addEventListener('abort',()=>aborted++);
      return {...response(),json:()=>{bodies++;return new Promise(resolve=>finish=resolve);}};
    };
    g.start(async signal=>{await g.request('/split-body',{signal});});
    await h.flush();assert.equal(bodies,1);
    g.retry();await h.flush();assert.equal(bodies,2);assert.equal(aborted,1);
    // A detached old promise/finally cannot clear the replacement transaction.
    await h.advance(11999);assert.equal(g.ready,false);
    await h.advance(1);assert.equal(h.document.documentElement.dataset.connection,'offline');
    assert(h.content.inert);assert.equal(aborted,2);
    finish({});await h.flush();assert.equal(g.ready,false);
    h.context.fetch=async()=>response();g.retry();await h.flush();assert(g.ready);
    checks.push('headers/body deadline; busy Retry aborts and replaces; late body cannot mark ready');
    g.start(async()=>{},null,60000);await h.flush();
    let writes=0;
    h.context.fetch=async()=>{writes++;return {...response(),json:()=>new Promise(()=>{})};};
    const result=g.request('/write',{method:'POST'}).catch(e=>e.name);
    await h.advance(30000);assert.equal(await result,'TimeoutError');assert.equal(writes,1);
    assert.equal(g.ready,false);
    g.close('closed');
    checks.push('write response body deadline; no automatic mutation replay');
  }
  {
    const h=harness(),g=h.gate;let reads=0,login=0;
    h.context.fetch=async()=>{reads++;return response();};
    g.start(async signal=>{await g.request('/poll',{signal});},()=>login++);
    await h.flush();assert(g.ready);
    h.context.fetch=async()=>response(403);
    await g.request('/forbidden',{method:'POST'});assert.equal(g.ready,false);
    h.context.fetch=async()=>{reads++;return response();};
    h.document.hidden=true;h.events.visibilitychange();
    h.document.hidden=false;h.events.visibilitychange();h.events.online();
    g.setVisible(false);g.setVisible(true);await h.flush();await h.advance(120000);
    assert.equal(reads,1);assert.equal(login,0);assert.equal(g.ready,false);assert.equal(h.timers.size,0);
    g.retry();await h.flush();assert(g.ready);assert.equal(reads,2);
    h.context.fetch=async()=>response(401);await g.request('/expired');assert.equal(login,1);
    checks.push('403 barrier survives renderer visibility/online/embedded wakeups and queued timer; only manual Retry clears; 401 signals login');
  }
  {
    for(const code of [200,401,403,503,'invalid-json']) {
      const h=harness(),g=h.gate;let old,login=0;
      g.start(async()=>{},()=>login++);await h.flush();
      h.context.fetch=()=>new Promise(resolve=>old=resolve);
      const pending=g.request('/old').catch(e=>e.name);
      await h.flush();g.changeSession();
      h.context.fetch=async()=>response();g.retry();await h.flush();assert(g.ready);
      old(code==='invalid-json'?{...response(),json:async()=>{throw Error('bad JSON');}}:response(code));
      await h.flush();assert.equal(await pending,'AbortError');assert(g.ready);assert.equal(login,0);
      g.close('closed');
    }
    checks.push('old 401/403/503/success/JSON failure cannot affect a new auth epoch');
  }
  {
    const h=harness(),g=h.gate;let finish;
    g.start(async()=>{});await h.flush();
    h.context.fetch=url=>url==='/old-poll'?new Promise(resolve=>finish=()=>resolve(response())):Promise.resolve(response(503));
    g.start(async signal=>{await g.request('/old-poll',{signal});});await h.flush();
    await g.request('/independent-failure',{method:'POST'});assert.equal(g.ready,false);
    finish();await h.flush();assert.equal(g.ready,false);assert(h.content.inert);
    g.close('closed');await h.advance(120000);assert.equal(h.timers.size,0);
    checks.push('independent 503 invalidates an older successful probe; close cancels work');
  }
  const out=fs.mkdtempSync(path.join(root,'test-results/connection-gate-'));
  fs.writeFileSync(path.join(out,'report.json'),JSON.stringify({passed:true,scope:'actual gate with deterministic timers/HTTP response fixtures',checks},null,2));
  console.log('PASS connection gate: '+out);
}
main().catch(error=>{console.error(error);process.exitCode=1;});
