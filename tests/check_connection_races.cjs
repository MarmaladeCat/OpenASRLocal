/* Owned real HTTP split-body proxy and real login/logout, adapted from independent review probes.
 * Late-session responses and visibility/online events are explicitly controlled fixtures. */
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const http=require('node:http'),net=require('node:net'),{spawn}=require('node:child_process');
const root=path.resolve(__dirname,'..'),python=process.argv[2];
process.env.PLAYWRIGHT_BROWSERS_PATH=path.join(root,'.cache/test-lab/browsers');
const {chromium}=require(path.join(root,'.cache/test-lab/ui/node_modules/playwright'));
const delay=ms=>new Promise(resolve=>setTimeout(resolve,ms));
async function until(check,ms=15000) {
  const deadline=Date.now()+ms;
  while(!check()) { assert(Date.now()<deadline,'condition deadline');await delay(25); }
}
async function port() {
  const server=net.createServer();await new Promise(r=>server.listen(0,'127.0.0.1',r));
  const value=server.address().port;await new Promise(r=>server.close(r));return value;
}
async function proxyFor(upstream) {
  const held=[],journal=[];let hold=null,slow=false;
  const server=http.createServer((req,res)=>{
    journal.push({url:req.url,method:req.method});
    const headers={...req.headers,host:new URL(upstream).host};
    if(headers.origin)headers.origin=upstream;
    const request=http.request(upstream+req.url,{method:req.method,headers},response=>{
      if(req.url!==hold){res.writeHead(response.statusCode,response.headers);response.pipe(res);return;}
      const chunks=[];response.on('data',b=>chunks.push(b));response.on('end',()=>{
        const body=Buffer.concat(chunks),headers={...response.headers};
        for(const key of ['content-length','transfer-encoding','content-encoding'])delete headers[key];
        res.writeHead(response.statusCode,headers);res.write(body.subarray(0,1));
        const item={res,tail:body.subarray(1),closed:false};held.push(item);
        const timer=slow?setInterval(()=>{if(!res.destroyed)res.write(' ');},100):null;
        res.on('close',()=>{item.closed=true;clearInterval(timer);});
      });
    });request.on('error',()=>res.destroy());req.pipe(request);
  });
  await new Promise(r=>server.listen(0,'127.0.0.1',r));
  return {url:`http://127.0.0.1:${server.address().port}`,held,journal,
    hold(value,drip=false){hold=value;slow=drip;},
    release(){hold=null;for(const item of held)if(!item.res.destroyed)item.res.end(item.tail);},
    async close(){for(const item of held)item.res.destroy();server.closeAllConnections();await new Promise(r=>server.close(r));}};
}
async function main() {
  const out=fs.mkdtempSync(path.join(root,'test-results/connection-races-'));
  const children=[],proxies=[],checks=[],errors=[];let browser;
  function child(args,extra={}) {
    const process=spawn(python,args,{cwd:root,env:{...global.process.env,PYTHONPATH:path.join(root,'src'),
      OPENLOCALASR_MODEL:'',...extra},stdio:['ignore','pipe','pipe']});
    process.output='';process.stdout.on('data',b=>process.output+=b);process.stderr.on('data',()=>{});
    children.push(process);return process;
  }
  const ready=p=>p.waitForFunction(()=>pageConnection.ready);
  const offline=p=>p.waitForFunction(()=>!pageConnection.ready&&document.querySelector('[data-connection-root]').inert&&document.documentElement.dataset.connection==='offline',null,{timeout:18000});
  try {
    const download=child(['scripts/downloader.py','--port','0','--work-dir',path.join(out,'downloader')]);
    await until(()=>download.output.includes('?key='));
    const keyed=download.output.match(/http:\/\/\S+\/\?key=\S+/)[0],upstream=new URL(keyed).origin;
    const proxy=await proxyFor(upstream);proxies.push(proxy);proxy.hold('/api/catalog');
    browser=await chromium.launch({headless:true,channel:'chromium'});
    const page=await browser.newPage({viewport:{width:1280,height:900}});
    page.on('pageerror',e=>errors.push(e.message));
    await page.goto(keyed.replace(upstream,proxy.url));await until(()=>proxy.held.length===1);
    await page.locator('#connectionRetry').click();
    await until(()=>proxy.held.length===2&&proxy.held[0].closed);
    await offline(page);assert(proxy.held[1].closed);
    proxy.release();await page.locator('#connectionRetry').click();await ready(page);
    checks.push('real split-body bootstrap: busy manual Retry cancels old body and issues new read; 12s deadline includes body');
    await page.locator('#newTask').click();await page.locator('#targetPlatform').selectOption('linux-amd64');
    await page.locator('#targetDirectory').fill(path.join(out,'retained'));
    const before=proxy.held.length;proxy.hold('/api/jobs',true);
    await until(()=>proxy.held.length>before);await offline(page);
    assert(proxy.held.at(-1).closed);
    await page.screenshot({path:path.join(out,'slow-stream-offline.png')});
    proxy.release();await page.locator('#connectionRetry').click();await ready(page);
    assert.equal(await page.locator('#targetDirectory').inputValue(),path.join(out,'retained'));
    checks.push('ready poll: real slow streaming body still expires, locks stale workspace, recovers draft');
    // A write accepted by the real backend but with a stalled response must not be replayed.
    proxy.hold('/api/settings');
    const writes=proxy.journal.filter(x=>x.method==='POST').length;
    await page.evaluate(()=>{globalThis.writeOutcome=api('/api/settings','POST',draftSettings()).then(()=>null,e=>e.name);});
    await page.waitForFunction(()=>document.documentElement.dataset.connection==='offline',null,{timeout:34000});
    assert.equal(await page.evaluate(()=>writeOutcome),'TimeoutError');
    proxy.release();await page.locator('#connectionRetry').click();await ready(page);
    assert.equal(proxy.journal.filter(x=>x.method==='POST').length,writes+1);
    checks.push('real accepted settings write: full-body deadline, exact one POST across recovery');
    await page.route('**/api/settings',r=>r.request().method()==='POST'
      ?r.fulfill({status:403,json:{error:'controlled permission fixture'}}):r.continue());
    await page.evaluate(()=>api('/api/settings','POST',draftSettings()).catch(()=>{}));
    const reads=proxy.journal.length;
    await page.evaluate(()=>{
      Object.defineProperty(document,'hidden',{configurable:true,get:()=>true});
      document.dispatchEvent(new Event('visibilitychange'));
      Object.defineProperty(document,'hidden',{configurable:true,get:()=>false});
      document.dispatchEvent(new Event('visibilitychange'));window.dispatchEvent(new Event('online'));
      pageConnection.setVisible(false);pageConnection.setVisible(true);
    });
    // The deterministic gate check advances queued timers; renderer fixtures here
    // assert the immediate transition without a timing grace period.
    assert.equal(proxy.journal.length,reads);
    assert.equal(await page.evaluate(()=>pageConnection.ready),false);
    await page.unroute('**/api/settings');await page.locator('#connectionRetry').click();await ready(page);
    checks.push('explicit visibility/online/embedded event fixtures cannot lift a 403 barrier; manual Retry can');
    const servicePort=await port(),service=child(['-m','openlocalasr','--port',String(servicePort)],
      {OPENLOCALASR_DATA:path.join(out,'service')});
    const origin=`http://127.0.0.1:${servicePort}`;
    for(let i=0;;i++){
      try{if((await fetch(origin+'/health')).ok)break;}catch{}
      assert(i<150&&service.exitCode===null);await delay(50);
    }
    const management=await proxyFor(origin);proxies.push(management);management.hold('/v1/admin/auth/status');
    const admin=await browser.newPage();admin.on('pageerror',e=>errors.push(e.message));
    await admin.goto(management.url+'/admin');await until(()=>management.held.length>0);
    await offline(admin);management.release();await admin.locator('#connectionRetry').click();await ready(admin);
    const password='Isolated auth epoch fixture';
    async function login(setup=false) {
      await admin.locator('#key').fill(password);
      if(setup)await admin.locator('#confirmPassword').fill(password);
      await admin.locator('#loginButton').click();
      await admin.locator('#workspace').waitFor().catch(async error=>{
        error.message += '\n' + JSON.stringify(await admin.evaluate(()=>({
          generation,credential:!!key,authStatus,state:document.documentElement.dataset.connection,
          login:document.querySelector('#login').innerText,disabled:document.querySelector('#loginButton').disabled})));
        throw error;
      });await ready(admin);
    }
    await login(true);
    checks.push('management first-setup auth-status real split-body deadline and manual recovery');
    for(const code of [401,403,200,'invalid-json']) {
      await admin.locator('#tab-offline').click();await admin.locator('#backendPackage').fill('/fixture/retained.zip');
      let held;
      await admin.route('**/v1/devices',r=>{if(!held){held=r;return;}return r.continue();});
      await admin.evaluate(()=>{globalThis.oldRefresh=refresh().catch(e=>e.name);});
      await until(()=>!!held);
      await admin.locator('#logout').click();await admin.locator('#login').waitFor();await login();
      const current=await admin.evaluate(()=>generation);
      let replacement;
      await admin.route('**/v1/runtimes',r=>{replacement=r;});
      await admin.evaluate(()=>{globalThis.newRefresh=refresh().catch(e=>e.name);globalThis.newOwner=pendingRefresh;});
      await until(()=>!!replacement);
      assert(await admin.evaluate(async()=>{
        const obsolete=new AbortController();obsolete.abort();
        await refresh(obsolete.signal).catch(()=>{});
        return pendingRefresh===newOwner&&!newOwner.controller.signal.aborted;
      }));
      await held.fulfill(code==='invalid-json'?{status:200,body:'not json'}:{status:code,json:{message:'controlled old-session response',gpus:[]}});
      await admin.unroute('**/v1/devices');await admin.evaluate(()=>oldRefresh);
      assert(await admin.evaluate(()=>pendingRefresh===newOwner&&!newOwner.controller.signal.aborted));
      await replacement.continue();await admin.unroute('**/v1/runtimes');await admin.evaluate(()=>newRefresh);
      assert.deepEqual(await admin.evaluate(()=>({generation,credential:!!key,ready:pageConnection.ready,workspace:!document.querySelector('#workspace').hidden})),
        {generation:current,credential:true,ready:true,workspace:true});
      await admin.locator('#tab-offline').click();
      assert.equal(await admin.locator('#backendPackage').inputValue(),'/fixture/retained.zip');
    }
    let firstUpload,secondUpload;
    await admin.route('**/v1/offline/packages',r=>{
      if(r.request().method()!=='POST')return r.continue();
      if(!firstUpload)firstUpload=r;else secondUpload=r;
    });
    await admin.locator('#importFile').setInputFiles({name:'epoch-fixture.zip',mimeType:'application/zip',buffer:Buffer.from('controlled upload fixture')});
    await admin.locator('#importForm button').click();await until(()=>!!firstUpload);
    await admin.evaluate(()=>{globalThis.oldUpload=uploadRequest;});
    await admin.locator('#logout').click();await admin.locator('#login').waitFor();await login();
    await admin.locator('#tab-offline').click();
    await admin.locator('#importFile').setInputFiles({name:'new-epoch-fixture.zip',mimeType:'application/zip',buffer:Buffer.from('controlled new upload')});
    await admin.locator('#importForm button').click();await until(()=>!!secondUpload);
    assert(await admin.evaluate(()=>{
      const current=uploadRequest,epoch=generation;
      // Explicit late-XHR event fixtures after real logout/login and a new upload.
      oldUpload.onerror();oldUpload.onload();oldUpload.onloadend();
      return generation===epoch&&!!key&&pageConnection.ready&&uploadRequest===current;
    }));
    await secondUpload.abort();await admin.unroute('**/v1/offline/packages');
    await admin.waitForFunction(()=>!pageConnection.ready);
    await admin.locator('#connectionRetry').click();await ready(admin);
    checks.push('real logout/new login with uploads: explicitly late old-XHR error/load/finally events cannot change new epoch/controller');
    await admin.evaluate(()=>api('/v1/admin/auth/logout','POST',{}));
    await admin.evaluate(()=>refresh().catch(()=>{}));
    await admin.locator('#login').waitFor();
    assert.equal(await admin.evaluate(()=>!!key),false);
    checks.push('actual logout/new login: controlled old 401/403/success/JSON failure cannot clear new credentials or drafts; current real 401 still returns to login');
    assert.deepEqual(errors,[]);
    fs.writeFileSync(path.join(out,'report.json'),JSON.stringify({passed:true,checks,scope:'owned real HTTP proxy/services; explicitly labelled response/event fixtures; no inference'},null,2));
    console.log('PASS connection races:',out);
  } finally {
    if(browser)await browser.close();
    for(const proxy of proxies)await proxy.close();
    for(const process of children)if(process.exitCode===null)process.kill('SIGTERM');
  }
}
main().catch(e=>{console.error(e);process.exitCode=1;});
