/* Owned real HTTP/browser processes; cached fixture packages, never real inference. */
const assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path');
const net = require('node:net'), {spawn, spawnSync} = require('node:child_process');
const root = path.resolve(__dirname,'..'), python = process.argv[2];
process.env.PLAYWRIGHT_BROWSERS_PATH = path.join(root,'.cache/test-lab/browsers');
const {chromium} = require(path.join(root,'.cache/test-lab/ui/node_modules/playwright'));
const delay = ms => new Promise(resolve=>setTimeout(resolve,ms));
async function port() {
  const socket=net.createServer(); await new Promise(r=>socket.listen(0,'127.0.0.1',r));
  const value=socket.address().port; await new Promise(r=>socket.close(r)); return value;
}
async function main() {
  const data=fs.mkdtempSync(path.join(root,'test-results/resilient-browser-'));
  const state=path.join(data,'downloader'), serviceState=path.join(data,'service');
  const release=path.join(data,'release-worker'), servicePort=await port();
  const env={...process.env,PYTHONPATH:[path.join(root,'src'),path.join(root,'tests')].join(path.delimiter),
    OPENLOCALASR_WHEELHOUSE:path.join(data,'no-wheels'),OPENLOCALASR_MODEL:''};
  const fixture=spawnSync(python,['-c',`from pathlib import Path
from test_offline_bundles import fixture_model
fixture_model(Path(${JSON.stringify(path.join(state,'models'))}))
`],{cwd:root,env,encoding:'utf8'});
  assert.equal(fixture.status,0,fixture.stderr);
  const children=[], errors=[], checks=[];
  let browser;
  function start(args,extra={}) {
    const child=spawn(python,args,{cwd:root,env:{...env,...extra},stdio:['ignore','pipe','pipe']});
    children.push(child);
    child.output=''; child.diagnostic=''; child.stdout.on('data',b=>child.output+=b); child.stderr.on('data',b=>child.diagnostic+=b);
    return child;
  }
  async function keyed(child) {
    for(let i=0;i<150;i++) {
      const url=child.output.match(/http:\/\/\S+\/\?key=\S+/)?.[0];
      if(url)return url;
      assert.equal(child.exitCode,null,child.diagnostic); await delay(100);
    }
    throw Error('downloader startup timed out');
  }
  const ready = page => page.waitForFunction(()=>pageConnection.ready);
  async function exited(child) {
    for(let i=0;i<150 && child.exitCode===null;i++)await delay(100);
    assert.equal(child.exitCode,0,child.diagnostic);
  }
  try {
    let downloader=start(['tests/functional/resilient_downloader.py',release,'--port','0','--work-dir',state]);
    const url=await keyed(downloader), origin=new URL(url).origin;
    const service=start(['-m','openlocalasr','--port',String(servicePort)],{OPENLOCALASR_DATA:serviceState});
    const address=`http://127.0.0.1:${servicePort}`;
    for(let i=0;;i++) {
      try { if((await fetch(address+'/health')).ok)break; }catch{}
      if(i>150||service.exitCode!==null)throw Error('service startup failed: '+service.diagnostic);
      await delay(100);
    }
    browser=await chromium.launch({headless:true,channel:'chromium'});
    const context=await browser.newContext({viewport:{width:1280,height:900}});
    let page=await context.newPage();
    page.on('pageerror',e=>errors.push(e.message));
    await page.goto(url); await ready(page);
    await page.locator('#locale').selectOption('en');
    assert.equal(await page.locator('#notice').count(),0);
    await page.locator('#newTask').click(); await page.locator('#nextModels').click();
    assert.equal(await page.locator('#targetPlatform').getAttribute('aria-invalid'),'true');
    assert.equal(await page.evaluate(()=>document.activeElement.id),'targetPlatform');
    assert.match(await page.locator('#targetError').innerText(),/Select/);
    await page.screenshot({path:path.join(data,'target-validation.png'),fullPage:true});
    await page.locator('#targetPlatform').selectOption('linux-amd64');
    await page.locator('#targetDirectory').fill(path.join(data,'draft-output'));
    // Only one required endpoint fails: a successful jobs endpoint is insufficient.
    await page.route('**/api/jobs',route=>route.abort('connectionfailed'));
    await page.waitForFunction(()=>document.documentElement.dataset.connection==='offline');
    assert.equal(await page.locator('.workspace').evaluate(el=>el.inert),true);
    await page.screenshot({path:path.join(data,'downloader-disconnected.png'),fullPage:true});
    await page.unroute('**/api/jobs'); await page.locator('#connectionRetry').click(); await ready(page);
    assert.equal(await page.locator('#targetDirectory').inputValue(),path.join(data,'draft-output'));
    await page.locator('#nextModels').click(); await page.locator('[data-model=whisper_small]').click();
    await page.locator('#includeEnvironments').uncheck(); await page.locator('#review').click();
    let submissions=0;
    page.on('request',r=>{if(r.method()==='POST'&&r.url()===origin+'/api/jobs')submissions++;});
    await page.locator('#confirmTask').click();
    await page.waitForFunction(()=>jobs.some(j=>j.item==='fixture-published'||j.status==='error'));
    const job=await page.evaluate(()=>jobs[0]);
    assert.equal(job.status,'running',fs.readFileSync(path.join(data,'fixture-worker.log'),'utf8')); assert.equal(submissions,1);
    await page.close();
    // Actual browser process closure cannot own the server or worker lifetime.
    await browser.close(); browser=await chromium.launch({headless:true,channel:'chromium'});
    page=await browser.newPage({viewport:{width:1280,height:900}});
    page.on('pageerror',e=>errors.push(e.message));
    await page.goto(url); await ready(page); await page.locator('#locale').selectOption('en');
    assert.equal(await page.evaluate(()=>jobs[0].id),job.id);
    assert.equal(await page.evaluate(()=>jobs[0].status),'running');
    assert.equal(downloader.exitCode,null);
    fs.writeFileSync(release,'continue fixture');
    await page.locator('.job[data-status=ready]').waitFor();
    const complete=await page.evaluate(()=>jobs[0]);
    const archive=path.join(complete.export_directory,complete.result.filename);
    assert(fs.existsSync(archive));
    checks.push('close tab and entire browser, reopen same live task, real worker completes');
    fs.unlinkSync(release);
    const second=await page.evaluate(()=>api('/api/jobs','POST',{
      selection:{models:['whisper_small'],include_environments:false,target:jobs[0].plan.target},
      network:{connection:'direct'}}));
    await page.waitForFunction(id=>jobs.some(j=>j.id===id&&j.item==='fixture-published'),second.id);
    page.on('dialog',d=>d.accept());
    await page.locator('#quit').click(); await exited(downloader);
    await assert.rejects(fetch(origin+'/api/jobs'));
    assert.match(await page.locator('#connectionMessage').innerText(),/closed/);
    downloader=start(['scripts/downloader.py','--port','0','--work-dir',state]);
    await page.goto(await keyed(downloader)); await ready(page);
    const recovered=await page.evaluate(id=>jobs.find(j=>j.id===id),second.id);
    assert.equal(recovered.status,'stopped');
    assert(fs.existsSync(archive));
    await page.evaluate(id=>api('/api/jobs/'+id+'/retry','POST',{}),second.id);
    await page.waitForFunction(id=>jobs.find(j=>j.id===id)?.status==='ready',second.id);
    assert.equal(await page.evaluate(()=>jobs.length),2);
    checks.push('explicit quit exits process and closes port; restart retains tasks/cache; same-ID retry completes');
    // HTML remains readable if the application script fails.
    const broken=await browser.newPage();
    await broken.route('**/app.js',route=>route.abort());
    await broken.goto(await keyed(downloader));
    assert(await broken.locator('#connection').isVisible());
    assert.equal(await broken.locator('.workspace').evaluate(el=>el.inert),true);
    await broken.unroute('**/app.js'); await broken.locator('#connectionRetry').click(); await ready(broken);
    await broken.close();
    const admin=await browser.newPage({viewport:{width:1280,height:900}});
    admin.on('pageerror',e=>errors.push(e.message));
    await admin.route('**/v1/admin/auth/status',route=>route.fulfill({status:503,json:{message:'fixture unavailable'}}));
    await admin.goto(address+'/admin');
    await admin.waitForFunction(()=>document.documentElement.dataset.connection==='offline');
    assert.equal(await admin.locator('#loginButton').isDisabled(),true);
    await admin.unroute('**/v1/admin/auth/status'); await admin.locator('#connectionRetry').click(); await ready(admin);
    let setupStatusRequests=0;
    admin.on('request',r=>{if(r.url().endsWith('/v1/admin/auth/status'))setupStatusRequests++;});
    await admin.waitForTimeout(5500); // One healthy polling period must not mint another setup challenge.
    assert.equal(setupStatusRequests,0);
    checks.push('healthy setup page reuses its challenge instead of consuming the multi-window quota');
    await admin.locator('#locale').selectOption('en');
    const password='resilient-fixture-password';
    await admin.locator('#key').fill(password); await admin.locator('#confirmPassword').fill(password);
    await admin.locator('#loginButton').click(); await admin.locator('#workspace').waitFor(); await ready(admin);
    await admin.locator('#tab-offline').click();
    await admin.locator('#backendPackage').fill(path.join(data,'missing.zip'));
    await admin.locator('#pathImportForm button').click();
    await admin.locator('#pathImportError').filter({hasText:'does not exist'}).waitFor();
    assert.equal(await admin.locator('#backendPackage').getAttribute('aria-invalid'),'true');
    await admin.locator('#backendPackage').fill(archive);
    let imports=0;
    admin.on('request',r=>{if(r.method()==='POST'&&r.url().endsWith('/v1/offline/packages/path'))imports++;});
    await admin.locator('#pathImportForm button').click();
    await admin.locator('#importJobs').filter({hasText:'whisper_small'}).waitFor();
    assert.equal(imports,1);
    await admin.locator('#backendPackage').fill(path.join(data,'retained-draft.zip'));
    await admin.route('**/v1/devices',route=>route.abort('connectionfailed'));
    await admin.waitForFunction(()=>document.documentElement.dataset.connection==='offline');
    await admin.screenshot({path:path.join(data,'admin-disconnected.png'),fullPage:true});
    await admin.unroute('**/v1/devices'); await admin.locator('#connectionRetry').click(); await ready(admin);
    assert.equal(imports,1);
    assert.equal(await admin.locator('#backendPackage').inputValue(),path.join(data,'retained-draft.zip'));
    await admin.locator('#tab-benchmarks').click();
    const sortResult=await admin.evaluate(()=>{
      const original=referenceCache.asr;
      referenceCache.asr=[
        ['two',2,2,2,2,2,2,10,2,2],['ten',10,10,10,10,10,10,10,10,10],
        ['zero',0,0,0,0,0,0,10,0,0],['missing',null,null,null,null,null,null,0,null,null],
        ['tie',2,2,2,2,2,2,10,2,2],['nan',NaN,NaN,NaN,NaN,NaN,NaN,10,NaN,NaN]];
      renderBenchmarks();
      const result=[];
      for(let c=1;c<=8;c++){
        document.querySelector(`[data-sort="${c}"]`).click();
        const ascending=[...document.querySelectorAll('#referenceTable tbody tr')].map(r=>r.cells[0].textContent);
        document.querySelector(`[data-sort="${c}"]`).click();
        const descending=[...document.querySelectorAll('#referenceTable tbody tr')].map(r=>r.cells[0].textContent);
        result.push({ascending,descending,aria:document.querySelectorAll('#referenceTable th')[c].getAttribute('aria-sort')});
      }
      referenceCache.asr=original;
      return result;
    });
    for(const result of sortResult) {
      assert.deepEqual(result.ascending,['zero','two','tie','ten','missing','nan']);
      assert.deepEqual(result.descending,['ten','two','tie','zero','missing','nan']);
      assert.equal(result.aria,'descending');
    }
    await admin.locator('[data-sort="1"]').focus(); await admin.keyboard.press('Enter');
    assert.equal(await admin.locator('#referenceTable th').nth(1).getAttribute('aria-sort'),'ascending');
    await admin.keyboard.press('Space');
    assert.equal(await admin.locator('#referenceTable th').nth(1).getAttribute('aria-sort'),'descending');
    await admin.screenshot({path:path.join(data,'numeric-sort.png'),fullPage:true});
    await admin.evaluate(()=>api('/v1/admin/auth/logout','POST',{}));
    await admin.evaluate(()=>refresh().catch(()=>{}));
    await admin.locator('#login').waitFor();
    await admin.waitForFunction(()=>!document.querySelector('#loginButton').disabled);
    await admin.locator('#key').fill(password); await admin.locator('#loginButton').click();
    await admin.locator('#workspace').waitFor(); await ready(admin);
    await admin.locator('#tab-offline').click();
    assert.equal(await admin.locator('#backendPackage').inputValue(),path.join(data,'retained-draft.zip'));
    assert.equal(imports,1);
    checks.push('required API/auth bootstrap gates; offline drafts and task snapshots; reconnection never repeats imports');
    checks.push('all eight numeric headers ascending/descending, zeros/ties/missing/NaN and keyboard aria-sort');
    checks.push('real expired-session 401 returns to login and preserves same-page drafts');
    assert.deepEqual(errors,[]);
    fs.writeFileSync(path.join(data,'report.json'),JSON.stringify({passed:true,checks,sortResult,scope:'fixture packages, real HTTP and browser/worker processes; no inference'},null,2));
    console.log('PASS resilient UI: '+data);
  } finally {
    if(browser)await browser.close();
    for(const child of children)if(child.exitCode===null)child.kill('SIGTERM');
  }
}
main().catch(error=>{console.error(error);process.exitCode=1;});
