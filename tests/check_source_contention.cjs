/* Real authenticated HTTP, global admission, browser clocks and HEAD-only fixture.
 * --legacy demonstrates the previous single-retry candidate's two-window failure. */
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path'),net=require('node:net');
const {spawn}=require('node:child_process');
const root=path.resolve(__dirname,'..'),source=process.env.ADMISSION_SOURCE_ROOT||root;
const legacy=process.argv.includes('--legacy'),delay=ms=>new Promise(r=>setTimeout(r,ms));
process.env.PLAYWRIGHT_BROWSERS_PATH=path.join(root,'.cache/test-lab/browsers');
const {chromium}=require(path.join(root,'.cache/test-lab/ui/node_modules/playwright'));
async function port() {
  const s=net.createServer();await new Promise(r=>s.listen(0,'127.0.0.1',r));
  const p=s.address().port;await new Promise(r=>s.close(r));return p;
}
async function main() {
  const out=fs.mkdtempSync(path.join(root,'test-results/source-contention-'));
  const report={scope:'real authentication/global admission; only HEAD transport fixture',legacy,hosts:[]};
  let browser;const children=[];
  try {
    browser=await chromium.launch({headless:true,channel:'chromium'});
    for(const host of ['downloader','service']) {
      const state=path.join(out,host);fs.mkdirSync(state);
      const p=await port(),base=`http://127.0.0.1:${p}`,prefix=host==='service'?'/admin/downloads':'';
      let output='';
      const child=spawn(process.argv[2],[path.join(root,'tests/source_admission_server.py'),host,
        '--host','127.0.0.1','--port',String(p),...(host==='downloader'?['--work-dir',state]:[])],
        {cwd:source,env:{...process.env,PYTHONPATH:path.join(source,'src'),OPENLOCALASR_DATA:state,
          OPENLOCALASR_MODEL:'',BROWSER:'true'},stdio:['ignore','pipe','pipe']});
      children.push(child);child.stdout.on('data',b=>output+=b);
      child.stderr.on('data',b=>fs.appendFileSync(path.join(out,host+'.log'),b));
      for(let n=0;;n++) {
        try {if(host==='service'?(await fetch(base+'/health')).ok:/\?key=\S+/.test(output))break;}catch{}
        if(n>150||child.exitCode!==null)throw Error('owned listener failed');
        await delay(100);
      }
      const url=host==='service'?base+'/admin':output.match(/http:\/\/\S+\/\?key=\S+/)[0];output='';
      const entry={host,scenarios:[]};report.hosts.push(entry);
      const context=await browser.newContext();
      async function window(initial=false) {
        const page=await context.newPage();await page.goto(url);
        await page.locator('#locale').selectOption('en');
        if(host==='service') {
          await page.waitForFunction(()=>!document.querySelector('#loginButton').disabled);
          await page.locator('#key').fill('contention-fixture-password');
          if(initial)await page.locator('#confirmPassword').fill('contention-fixture-password');
          await page.locator('#loginButton').click();await page.locator('#workspace').waitFor();
          await page.locator('#tab-models').click();await page.locator('#downloadSettings').click();
        } else {await page.waitForFunction(()=>savedSettings!==null);await page.locator('#defaults').click();}
        const view=host==='service'?page.frameLocator('#downloadFrame'):page;
        await view.locator('#network').waitFor({state:'visible'});
        const frame=host==='service'?page.frames().find(f=>f.url().includes('/admin/downloads/')):page;
        assert(frame,'shared frame');
        const calls=[],requests=[];
        const match=r=>r.url().endsWith(prefix+'/api/source-latency')&&r.request().method()==='POST';
        page.on('request',r=>{if(r.url().endsWith(prefix+'/api/source-latency'))requests.push(Date.now());});
        page.on('response',r=>{if(match(r))calls.push({at:Date.now(),status:r.status(),
          group:r.request().postDataJSON().group,retryAfter:r.headers()['retry-after']||null});});
        return {page,view,frame,calls,requests,match};
      }
      const first=await window(true);
      for(const count of legacy?[2]:[2,3]) {
        const windows=[first];for(let n=1;n<count;n++)windows.push(await window());
        // Prime real admission with a successful PyPI batch. Later scenarios may first
        // encounter the previous cooldown; await success, never artificially advance time.
        const prime=first.page.waitForResponse(r=>first.match(r)&&r.status()===200,{timeout:31000});
        await first.view.locator('#pypiPicker summary').press('Enter');await prime;
        await first.view.locator('#pypiPicker summary').press('Enter');
        const start=Date.now(),starts=windows.map(w=>w.calls.length);
        const firstReplies=windows.map(w=>w.page.waitForResponse(w.match));
        const successes=legacy?[]:windows.map(w=>w.page.waitForResponse(r=>w.match(r)&&r.status()===200,{timeout:30500}));
        await Promise.all(windows.map(w=>w.view.locator('#hfPicker summary').press('Enter')));
        assert((await Promise.all(firstReplies)).every(r=>r.status()===429));
        if(legacy) {
          // Wait on terminal UI state, then the rejected request's next eligible time.
          await Promise.race(windows.map(w=>w.view.locator('.operation-message').filter({hasText:'Source measurement unavailable'}).waitFor({timeout:12000})));
          const loser=windows.find((w,i)=>w.calls.slice(starts[i]).filter(c=>c.status===429).length===2);
          assert(loser,'finite contention must reproduce a second rejection');
          const last=loser.calls.at(-1);await delay(Math.max(0,last.at+Number(last.retryAfter)*1000+250-Date.now()));
          const final=await loser.frame.evaluate(()=>({timer:probeTimer,open:document.querySelector('#hfPicker').open,
            rtt:document.querySelector('#hfSourceOptions input[value=official]').parentElement.querySelector('.source-rtt').textContent}));
          assert.equal(final.timer,null);assert.equal(final.open,true);assert.equal(final.rtt,'');
          assert.equal(loser.calls.filter(c=>c.group==='hf').length,2);
        } else {
          await Promise.all(successes);
          for(const w of windows) {
            await w.view.locator('#hfSourceOptions .source-option:has(input[value=official]) .source-rtt').filter({hasText:/\d+ ms/}).waitFor();
            const snapshot=await w.frame.evaluate(()=>({timer:probeTimer,deadlineTimer:probeDeadlineTimer,
              transaction:probeTransaction,hidden:document.hidden,hostVisible}));
            assert.deepEqual(snapshot,{timer:null,deadlineTimer:null,transaction:null,hidden:false,hostVisible:true});
          }
          const requests=windows.map(w=>w.requests.length);
          // A full admission period of negative observation, not a wait for success.
          await delay(5200);assert.deepEqual(windows.map(w=>w.requests.length),requests);
        }
        const series=windows.map((w,i)=>w.calls.slice(starts[i]));
        if(!legacy) {
          assert(series.every(c=>c.at(-1).status===200&&c.length<=6));
          assert(series.some(c=>c.filter(r=>r.status===429).length>=2),'must exercise repeated rejection');
          for(const calls of series)for(let n=1;n<calls.length;n++)
            assert(calls[n].at-calls[n-1].at>=Number(calls[n-1].retryAfter)*1000,
              'never retry before Retry-After');
        }
        entry.scenarios.push({windows:count,elapsedMs:Date.now()-start,calls:series,
          result:legacy?'reproduced finite two-window blank':'all measured without further interaction; no polling'});
        for(const w of windows)await w.view.locator('#hfPicker summary').press('Enter');
        for(const w of windows.slice(1))await w.page.close();
      }
      const heads=fs.readFileSync(path.join(state,'heads.jsonl'),'utf8').trim().split('\n').map(JSON.parse);
      assert(heads.every(h=>h.active<=3));assert.equal(heads.at(-1).active,0);
      const starts=heads.filter(h=>h.event==='start');
      assert(starts.every(h=>h.method==='HEAD'&&h.redirects===false));
      const batches=starts.filter((h,i)=>i===0||h.at-starts[i-1].at>1);
      for(let i=1;i<batches.length;i++)assert(batches[i].at-batches[i-1].at>=5,'global gate retained');
      entry.heads={count:starts.length,peak:Math.max(...heads.map(h=>h.active)),batches:batches.map(h=>h.at)};
      await context.close();
    }
    report.status=legacy?'reproduced-P2':'passed';
  } finally {
    if(browser)await browser.close();
    for(const c of children)if(c.exitCode===null){c.kill('SIGTERM');await new Promise(r=>c.once('exit',r));}
    fs.writeFileSync(path.join(out,'report.json'),JSON.stringify(report,null,2));
    console.log('Contention evidence: '+out);
  }
}
main().catch(e=>{console.error(e);process.exitCode=1;});
