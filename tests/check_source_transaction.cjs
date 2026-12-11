/* Actual transaction functions with a deterministic monotonic clock and API fixture.
 * No wall-clock sleeps: prove both budgets, cancellation, stale callbacks and no polling. */
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),vm=require('node:vm');
const root=path.resolve(__dirname,'..');
const code=fs.readFileSync(path.join(root,'src/openlocalasr/api/downloader_web/app.js'),'utf8');
const functions=code.slice(code.indexOf('function stopProbe()'),code.indexOf('function renderSourceResults('))+
  code.slice(code.indexOf('function finishProbe('),code.indexOf("for (const group of ['pypi','hf']) $(group + 'Picker').addEventListener"));
const constants=code.match(/const probeBudgetMs = \d+, probeMaxAttempts = \d+;/)[0];
function fixture(replies) {
  let now=0,id=0;const timers=new Map(),calls=[],notices=[],renders=[];
  const nodes={hfPicker:{open:true},pypiPicker:{open:true},network:{hidden:false}};
  const context=vm.createContext({AbortController,Number,Math:{random:()=>.5},performance:{now:()=>now},
    document:{hidden:false},hostVisible:true,stopped:false,probeTimer:null,probeDeadlineTimer:null,
    probeEpoch:0,probeController:null,probeTransaction:null,$:key=>nodes[key],
    draftSettings:()=>({network:{connection:context.policy}}),policy:'direct',
    sources:{hf:[{id:'official'}]},sourceResults:{hf:new Map([['official',{rtt_ms:12}]])},
    renderSourceResults:()=>renders.push(now),notice:text=>notices.push({text,at:now}),t:x=>x,
    setTimeout:(fn,ms)=>{timers.set(++id,{fn,at:now+ms});return id;},clearTimeout:key=>timers.delete(key),
    api:async (url,method,body,signal)=>{
      calls.push({at:now,body,signal});const reply=replies[Math.min(calls.length-1,replies.length-1)];
      if(typeof reply==='function')return reply();
      if(reply.status)throw reply;return reply;
    }});
  vm.runInContext(constants+'\n'+functions,context);
  const flush=async()=>{for(let n=0;n<8;n++)await Promise.resolve();};
  async function advance(target) {
    for(;;) {
      const next=[...timers.entries()].sort((a,b)=>a[1].at-b[1].at)[0];
      if(!next||next[1].at>target)break;
      timers.delete(next[0]);now=next[1].at;next[1].fn();await flush();
    }
    now=target;await flush();
  }
  return {context,timers,calls,notices,renders,nodes,advance,flush};
}
const busy=retryAfter=>({status:429,retryAfter}),ok={sources:[{id:'official',rtt_ms:31}]};
async function main() {
  const report={scope:'actual JS functions; deterministic clock/API fixture',checks:[]};
  let f=fixture([busy(5),busy(5),busy(5),ok]);await f.context.measureSources('hf');
  assert.equal(f.context.sourceResults.hf.get('official').rtt_ms,12);
  await f.advance(16000);assert.equal(f.calls.length,4);assert.equal(f.renders.length,1);
  assert.equal(f.context.sourceResults.hf.get('official').rtt_ms,31);
  assert.equal(f.timers.size,0);assert.equal(f.context.probeTransaction,null);
  await f.advance(90000);assert.equal(f.calls.length,4);assert.equal(f.notices.length,0);
  report.checks.push({name:'three rejections then success; no polling',requests:f.calls.map(c=>c.at)});
  f=fixture([busy(1)]);await f.context.measureSources('hf');await f.advance(90000);
  assert.equal(f.calls.length,6);assert.equal(f.notices.length,1);assert.equal(f.timers.size,0);
  assert.equal(f.context.sourceResults.hf.get('official').rtt_ms,12);
  report.checks.push({name:'six-request cap',requests:f.calls.map(c=>c.at),notice:f.notices});
  f=fixture([busy(10)]);await f.context.measureSources('hf');await f.advance(29999);
  assert.equal(f.calls.length,3);assert.equal(f.notices.length,0);await f.advance(90000);
  assert.equal(f.calls.length,3);assert.equal(f.notices[0].at,30000);assert.equal(f.timers.size,0);
  report.checks.push({name:'30-second deadline',requests:f.calls.map(c=>c.at),notice:f.notices});
  for(const retryAfter of [NaN,Infinity,undefined,0,-1,.5,31,1e12]) {
    f=fixture([busy(retryAfter)]);await f.context.measureSources('hf');await f.advance(90000);
    assert.equal(f.calls.length,1);assert.equal(f.notices.length,1);assert.equal(f.timers.size,0);
  }
  // Valid header cannot fit the remaining budget: wait until deadline, never retry early.
  f=fixture([busy(30)]);await f.context.measureSources('hf');await f.advance(29999);
  assert.equal(f.notices.length,0);await f.advance(30000);assert.equal(f.calls.length,1);
  assert.equal(f.notices.length,1);report.checks.push({name:'header validation and remaining-budget bound'});
  let resolve;
  f=fixture([()=>new Promise(r=>{resolve=r;})]);const pending=f.context.measureSources('hf');
  await f.advance(30000);assert(f.calls[0].signal.aborted);assert.equal(f.notices.length,1);
  resolve(ok);await pending;assert.equal(f.renders.length,0);assert.equal(f.timers.size,0);
  report.checks.push({name:'deadline aborts hanging fetch and ignores late success'});
  f=fixture([busy(5),busy(5),ok]);await f.context.measureSources('hf');
  const obsolete=[...f.timers.values()].map(t=>t.fn);f.context.stopProbe();
  f.context.policy='proxy';await f.context.measureSources('hf');const timer=f.context.probeTimer;
  for(const callback of obsolete)callback();await f.flush();
  assert.equal(f.context.probeTimer,timer);assert.equal(f.notices.length,0);
  await f.advance(6000);assert.equal(f.calls.length,3);assert.equal(f.calls[2].body.network.connection,'proxy');
  report.checks.push({name:'cancelled timer/deadline callbacks cannot alter new policy transaction'});
  f=fixture([()=>new Promise(r=>{resolve=r;}),ok]);const stale=f.context.measureSources('hf');
  f.context.stopProbe();f.context.policy='proxy';await f.context.measureSources('hf');
  resolve({sources:[{id:'official',rtt_ms:999}]});await stale;
  assert.equal(f.context.sourceResults.hf.get('official').rtt_ms,31);assert.equal(f.renders.length,1);
  report.checks.push({name:'old fetch cannot overwrite new transaction'});
  for(const state of ['closed','documentHidden','hostHidden','navigation','stopped']) {
    f=fixture([busy(5)]);await f.context.measureSources('hf');
    if(state==='closed')f.nodes.hfPicker.open=false;
    if(state==='documentHidden')f.context.document.hidden=true;
    if(state==='hostHidden')f.context.hostVisible=false;
    if(state==='navigation')f.nodes.network.hidden=true;
    if(state==='stopped')f.context.stopped=true;
    // The real UI event handlers call stopProbe/closeSources immediately.
    f.context.stopProbe();await f.advance(90000);
    assert.equal(f.calls.length,1);assert.equal(f.timers.size,0);assert.equal(f.notices.length,0);
  }
  report.checks.push({name:'cancel clears all timers and fetch without a failure notice'});
  const out=fs.mkdtempSync(path.join(root,'test-results/source-transaction-'));
  report.status='passed';fs.writeFileSync(path.join(out,'report.json'),JSON.stringify(report,null,2));
  console.log('PASS bounded transaction: '+out);
}
main().catch(e=>{console.error(e);process.exitCode=1;});
