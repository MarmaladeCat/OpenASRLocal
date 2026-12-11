/* Real authentication/admission/timers; only outbound HEAD transport is a fixture.
 * --legacy calibrates the U1 counterexample against ADMISSION_SOURCE_ROOT. */
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const net=require('node:net');
const {spawn}=require('node:child_process');
const root=path.resolve(__dirname,'..'), source=process.env.ADMISSION_SOURCE_ROOT||root;
const legacy=process.argv.includes('--legacy');
process.env.PLAYWRIGHT_BROWSERS_PATH=path.join(root,'.cache/test-lab/browsers');
const {chromium}=require(path.join(root,'.cache/test-lab/ui/node_modules/playwright'));
const delay=ms=>new Promise(resolve=>setTimeout(resolve,ms));
async function port() {
  const server=net.createServer();await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
  const p=server.address().port;await new Promise(resolve=>server.close(resolve));return p;
}
async function main() {
  const data=fs.mkdtempSync(path.join(root,'test-results/source-admission-'));
  const processes=[], report={scope:'real HTTP/auth/admission; HEAD transport fixture only',legacy,hosts:[]};
  let browser;
  try {
    const ports={service:await port(),downloader:await port()}, output={service:'',downloader:''};
    for(const kind of ['service','downloader']) {
      const state=path.join(data,kind);fs.mkdirSync(state);
      const child=spawn(process.argv[2],[path.join(root,'tests/source_admission_server.py'),kind,
        '--host','127.0.0.1','--port',String(ports[kind]),
        ...(kind==='downloader'?['--work-dir',state]:[])],
        {cwd:source,env:{...process.env,PYTHONPATH:path.join(source,'src'),OPENLOCALASR_DATA:state,
          OPENLOCALASR_MODEL:'',BROWSER:'true'},stdio:['ignore','pipe','pipe']});
      processes.push(child);child.stdout.on('data',chunk=>output[kind]+=chunk);
      child.stderr.on('data',chunk=>fs.appendFileSync(path.join(data,kind+'.log'),chunk));
    }
    const base=`http://127.0.0.1:${ports.service}`;
    for(let n=0;;n++) {
      try {if((await fetch(base+'/health')).ok && /\?key=\S+/.test(output.downloader))break;}catch{}
      if(n>150||processes.some(p=>p.exitCode!==null))throw Error('owned fixture listener failed');
      await delay(100);
    }
    browser=await chromium.launch({headless:true,channel:'chromium'});
    const context=await browser.newContext();
    const admin=await context.newPage(),download=await context.newPage();
    await admin.goto(base+'/admin');await admin.locator('#locale').selectOption('en');
    await admin.waitForFunction(()=>!document.querySelector('#loginButton').disabled);
    await admin.locator('#key').fill('admission-fixture-password');
    await admin.locator('#confirmPassword').fill('admission-fixture-password');
    await admin.locator('#loginButton').click();await admin.locator('#workspace').waitFor();
    await download.goto(output.downloader.match(/http:\/\/\S+\/\?key=\S+/)[0]);output.downloader='';
    await download.locator('#locale').selectOption('en');
    await download.waitForFunction(()=>savedSettings!==null);
    for(const [host,page,view,prefix] of [
      ['downloader',download,download,''],['service',admin,admin.frameLocator('#downloadFrame'),'/admin/downloads']
    ]) {
      const calls=[], entry={host,calls};
      report.hosts.push(entry);
      const matches=r=>r.url().endsWith(prefix+'/api/source-latency') && r.request().method()==='POST';
      page.on('response',r=>{
        if(matches(r))calls.push({status:r.status(),at:Date.now(),retryAfter:r.headers()['retry-after']||null,
          group:r.request().postDataJSON().group,connection:r.request().postDataJSON().network.connection});
      });
      const settings=async()=>{
        if(host==='service'){await page.locator('#tab-models').click();await page.locator('#downloadSettings').click();}
        else await view.locator('#defaults').click();
        await view.locator('#network').waitFor({state:'visible'});
      };
      await settings();
      const open=async group=>{
        const response=page.waitForResponse(r=>matches(r)&&r.request().postDataJSON().group===group);
        // Native summary keyboard activation makes the rapid transition
        // independent of an embedded frame's scrolling/resize stabilization.
        await view.locator(`#${group}Picker summary`).press('Enter');
        return response;
      };
      const close=async group=>{
        if(await view.locator(`#${group}Picker`).getAttribute('open')!==null)
          await view.locator(`#${group}Picker summary`).press('Enter');
      };
      const value=group=>view.locator(`#${group==='hf'?'hfSource':'mirror'}Options .source-option:has(input[value=official]) .source-rtt`);
      const finish=async response=>{
        if(response.status()===429) {
          const wait=Number(response.headers()['retry-after']);
          assert(wait>=1 && wait<=10);
          response=await page.waitForResponse(r=>matches(r)&&r.status()===200,{timeout:(wait+3)*1000});
        }
        assert.equal(response.status(),200);const body=await response.json();
        assert(body.sources.every(item=>Number.isFinite(item.rtt_ms)));
        return body;
      };
      const measure=async group=>{await finish(await open(group));await value(group).filter({hasText:/\d+ ms/}).waitFor();};
      if(legacy) {
        assert.equal((await open('pypi')).status(),200);await close('pypi');
        assert.equal((await open('hf')).status(),429);
        await delay(5300);assert.equal(calls.length,2);assert.equal(await value('hf').textContent(),'');
        entry.result='U1 reproduced: first HF remains blank after 5.3s';await close('hf');
      } else {
        // Initial HF, then both cross-group directions without a five-second sleep.
        await measure('hf');assert.equal(calls[0].status,200);await close('hf');
        let response=await open('pypi');assert.equal(response.status(),429);
        assert.equal(await value('pypi').textContent(),'');await finish(response);await close('pypi');
        response=await open('hf');assert.equal(response.status(),429);
        assert.match(await value('hf').textContent(),/\d+ ms/);await finish(response);
        assert.deepEqual(calls.map(c=>c.status),[200,429,200,429,200]);
        const stable=calls.length;await delay(5300);assert.equal(calls.length,stable,'no periodic refresh');
        await close('hf');await measure('hf');await close('hf');
        // Rapid same-group reopen coalesces to the newest opening, including keyboard selection.
        response=await open('hf');assert.equal(response.status(),429);await close('hf');
        response=await open('hf');assert.equal(response.status(),429);
        await view.locator('#hfSourceOptions input[value=official]').focus();await page.keyboard.press('ArrowDown');
        const selected=await view.locator('#hfSource').inputValue();await finish(response);
        assert.equal(await view.locator('#hfSource').inputValue(),selected);
        assert(await view.locator(`#hfSourceOptions input[value="${selected}"]`).evaluate(el=>el===el.ownerDocument.activeElement));
        await close('hf');
        // Close cancels the deferred request entirely.
        response=await open('hf');assert.equal(response.status(),429);await close('hf');
        const closed=calls.length;await delay((Number(response.headers()['retry-after'])+.3)*1000);
        assert.equal(calls.length,closed);
        await measure('hf');await close('hf');
        // Replace the policy while a retry is pending; only the new policy can retry.
        response=await open('hf');assert.equal(response.status(),429);
        await view.locator('#connectionMode').selectOption('proxy');await view.locator('#proxy').fill('http://127.0.0.1:9');
        assert.equal(await value('hf').textContent(),'');
        response=await open('hf');assert.equal(response.status(),429);const changed=calls.length;
        await finish(response);assert.equal(calls.length,changed+1);
        assert.equal(calls.at(-1).connection,'proxy');await close('hf');
        // Hidden parent/view also cancels the one deferred attempt.
        response=await open('hf');assert.equal(response.status(),429);
        if(host==='service')await page.locator('#home').click();else await view.locator('#home').click();
        const hidden=calls.length;await delay((Number(response.headers()['retry-after'])+.3)*1000);
        assert.equal(calls.length,hidden);await settings();
        // Cancel an actual in-flight HEAD batch, then recover with a new opening.
        fs.writeFileSync(path.join(data,host,'fixture.json'),JSON.stringify({delay:.7}));
        const sent=page.waitForRequest(r=>r.url().endsWith(prefix+'/api/source-latency'));
        await view.locator('#pypiPicker summary').click();await sent;await delay(100);
        await view.locator('#connectionMode').selectOption('direct');await delay(850);
        assert.equal(await value('pypi').textContent(),'');
        fs.writeFileSync(path.join(data,host,'fixture.json'),JSON.stringify({delay:.03}));
        await measure('pypi');await close('pypi');
        const beforeInvalid=fs.readFileSync(path.join(data,host,'heads.jsonl'),'utf8');
        for(const body of [{group:'custom',network:{}},{group:'pypi-other',network:{}},
          {group:{pypi:true},network:{}},{group:'hf',network:{},url:'http://127.0.0.1/private'}]) {
          const status=await page.evaluate(async ({prefix,body})=>{
            try {await api(prefix+'/api/source-latency','POST',body);return 200;}catch(error){return error.status;}
          },{prefix,body});assert.equal(status,400);
        }
        assert.equal(fs.readFileSync(path.join(data,host,'heads.jsonl'),'utf8'),beforeInvalid);
        assert.equal((await fetch(`http://127.0.0.1:${ports[host]}`+prefix+'/api/source-latency',
          {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({group:'hf',network:{}})})).status,401);
        const heads=beforeInvalid.trim().split('\n').map(line=>JSON.parse(line));
        assert(heads.some(row=>row.active===3));assert(heads.every(row=>row.active<=3));
        assert(heads.filter(row=>row.event==='start').every(row=>row.method==='HEAD'&&row.redirects===false));
        entry.checks={firstHF:true,crossGroupAutomatic:true,sameGroupReopen:true,oneRetryOnly:true,
          noPolling:true,retainedRtt:true,focusPreserved:true,closeCancel:true,hiddenCancel:true,
          policyReplacement:true,lateHeadDiscarded:true,invalidGroupsRejected:true,authRequired:true,peakHeads:3};
      }
    }
    report.status=legacy?'reproduced-U1':'passed';
  } finally {
    if(browser)await browser.close();
    for(const child of processes)if(child.exitCode===null){child.kill('SIGTERM');await new Promise(resolve=>child.once('exit',resolve));}
    fs.writeFileSync(path.join(data,'report.json'),JSON.stringify(report,null,2));
    console.log('Admission evidence: '+data);
  }
}
main().catch(error=>{console.error(error);process.exitCode=1;});
