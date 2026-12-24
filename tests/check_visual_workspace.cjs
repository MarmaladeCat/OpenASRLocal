/* Real Chromium page zoom via chrome.tabs.setZoom, plus a separately labelled
 * 360px emulated viewport. Real isolated services; fixture-only model/metadata.
 * No real upstream download, inference, user data, or user browser profile. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const net = require('node:net');
const {spawn, spawnSync} = require('node:child_process');
const root = path.resolve(__dirname,'..');
process.env.PLAYWRIGHT_BROWSERS_PATH = path.join(root,'.cache/test-lab/browsers');
const {chromium} = require(path.join(root,'.cache/test-lab/ui/node_modules/playwright'));
const delay = ms => new Promise(resolve=>setTimeout(resolve,ms));
async function port() {
  const server=net.createServer(); await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
  const value=server.address().port; await new Promise(resolve=>server.close(resolve)); return value;
}
async function main() {
  const data=fs.mkdtempSync(path.join(root,'test-results/visual-workspace-'));
  const tools=fs.mkdtempSync(path.join(root,'.cache/visual-workspace-'));
  const extension=path.join(tools,'zoom-extension');fs.mkdirSync(extension);
  fs.writeFileSync(path.join(extension,'manifest.json'),JSON.stringify({manifest_version:3,name:'Owned test zoom driver',version:'1.0',permissions:['tabs'],background:{service_worker:'background.js'}}));
  fs.writeFileSync(path.join(extension,'background.js'),'chrome.runtime.onInstalled.addListener(()=>{});');
  const python=process.argv[2], servicePort=await port(), downloadPort=await port();
  const serviceState=path.join(data,'service'), downloadState=path.join(data,'downloader');
  const fixture=spawnSync(python,['-c',`from pathlib import Path
from test_offline_bundles import fixture_model
fixture_model(Path(${JSON.stringify(path.join(serviceState,'downloads/models'))}))
fixture_model(Path(${JSON.stringify(path.join(downloadState,'models'))}))
`],{cwd:root,env:{...process.env,PYTHONPATH:[path.join(root,'src'),path.join(root,'tests')].join(path.delimiter)},encoding:'utf8'});
  assert.equal(fixture.status,0,fixture.stderr);
  const processes=[], errors=[], report={scope:'real source UI; cached fixture model; labelled simulated task metadata; no inference',captures:[],layoutChecks:[]};
  let context;
  try {
    const env={...process.env,PYTHONPATH:path.join(root,'src'),OPENLOCALASR_MODEL:'',OPENLOCALASR_DATA:serviceState};
    const log=fs.openSync(path.join(data,'service.log'),'w');
    const service=spawn(python,['-B','-m','openlocalasr','--host','127.0.0.1','--port',String(servicePort)],{cwd:root,env,stdio:['ignore',log,log]});processes.push(service);
    const downloader=spawn(python,['scripts/downloader.py','--port',String(downloadPort),'--work-dir',downloadState],{cwd:root,env:{...env,BROWSER:'true'},stdio:['ignore','pipe','pipe']});processes.push(downloader);
    let output='';downloader.stdout.on('data',chunk=>output+=chunk);
    downloader.stderr.on('data',()=>{});
    const address=`http://127.0.0.1:${servicePort}`;
    for(let n=0;;n++) {
      try {if((await fetch(address+'/health')).ok && /http:\/\/127\.0\.0\.1:\d+\/\?key=\S+/.test(output))break;}catch{}
      if(n>150||processes.some(p=>p.exitCode!==null))throw Error('isolated UI services failed to start');
      await delay(100);
    }
    context=await chromium.launchPersistentContext(path.join(tools,'browser-profile'),{
      headless:false,channel:'chromium',viewport:null,args:['--window-size=1440,1000',
        `--disable-extensions-except=${extension}`,`--load-extension=${extension}`]});
    const worker=context.serviceWorkers()[0]||await context.waitForEvent('serviceworker');
    const admin=await context.newPage(), download=await context.newPage();
    for(const p of [admin,download])p.on('pageerror',error=>errors.push(error.message));
    await admin.goto(address+'/admin');await admin.locator('#locale').selectOption('en');
    await admin.waitForFunction(()=>!document.querySelector('#loginButton').disabled);
    await admin.locator('#key').fill('visual-fixture-password');
    await admin.locator('#confirmPassword').fill('visual-fixture-password');await admin.locator('#loginButton').click();
    await admin.locator('#workspace').waitFor({state:'visible'});
    await download.goto(output.match(/http:\/\/127\.0\.0\.1:\d+\/\?key=\S+/)[0]);output='';
    await download.locator('#locale').selectOption('en');
    await download.waitForFunction(()=>savedSettings!==null);
    // Exercise the visible service settings entry, not a separate mocked form.
    await admin.locator('#tab-models').click();await admin.locator('#downloadSettings').click();
    const embedded=admin.frameLocator('#downloadFrame');
    await embedded.locator('#network').waitFor({state:'visible'});
    assert.equal(await embedded.locator('#targetPlatform').isDisabled(),true);
    const original=await admin.evaluate(()=>api('/admin/downloads/api/settings'));
    assert.equal(original.network.hf_endpoint,'https://huggingface.co');
    await embedded.locator('#hfPicker summary').click();await embedded.locator('#hfSourceOptions input[value=custom]').check();await embedded.locator('#hfEndpoint').fill('https://models.example');
    await embedded.locator('#pypiPicker summary').click();await embedded.locator('#mirrorOptions input[value=custom]').check();await embedded.locator('#indexUrl').fill('https://packages.example/simple');
    await embedded.locator('#connectionMode').selectOption('proxy');
    await embedded.locator('#proxy').fill('http://fixture:visual-secret@127.0.0.1:9');
    await embedded.locator('#saveSettings').click();
    await embedded.locator('#settingsState').filter({hasText:'Saved'}).waitFor();
    const configured=await admin.evaluate(()=>api('/admin/downloads/api/settings'));
    assert.equal(configured.network.hf_endpoint,'https://models.example');
    assert.equal(configured.network.connection,'proxy');
    assert(!fs.readFileSync(path.join(serviceState,'downloads/settings.json'),'utf8').includes('visual-secret'));
    const job=await admin.evaluate(()=>api('/admin/downloads/api/jobs','POST',{
      selection:{models:['whisper_small'],include_environments:false},auto_import:true}));
    await embedded.locator('#connectionMode').selectOption('direct');
    await embedded.locator('#hfEndpoint').fill('https://new-models.example');
    await embedded.locator('#saveSettings').click();
    await embedded.locator('#settingsState').filter({hasText:'Saved'}).waitFor();
    let completed;
    for(let n=0;n<150;n++) {
      completed=await admin.evaluate(id=>api('/admin/downloads/api/jobs').then(d=>d.jobs.find(j=>j.id===id)),job.id);
      if(['ready','error'].includes(completed.status))break;await delay(100);
    }
    assert.equal(completed.status,'ready',JSON.stringify(completed));
    assert(completed.import_result);
    assert.equal(completed.network.hf_endpoint,'https://models.example');
    assert.equal(completed.network.proxy,'');
    await admin.locator('#tab-models').click();await admin.locator('#refresh').click();
    await admin.locator(`[data-job="${job.id}"] [data-action="details"]`).click();
    await embedded.locator('#jobBody').filter({hasText:job.id}).waitFor();
    assert.equal(await embedded.locator('#jobBody .stage-track li').count(),5);
    assert.equal(await embedded.locator('#jobBody a[download]').count(),0);
    assert.equal(await embedded.locator('#jobBody button').filter({hasText:'Import into this service'}).count(),0);
    assert.match(await embedded.locator('#jobBody').innerText(),/Imported into this service/);
    report.network={saved:true,proxy_not_persisted:true,host_target_locked:true,
      real_cached_job_auto_imported:true,source_snapshot_unchanged:true};
    report.navigation=await require('./check_navigation_network.cjs')({admin,download,context,data,embedded});
    await download.bringToFront();await download.locator('#newTask').click();
    await download.locator('#targetPlatform').selectOption('linux-amd64');
    await download.locator('#targetDirectory').fill(path.join(data,'draft-export'));
    await download.locator('#nextModels').click();
    await download.locator('[data-model=whisper_small]').click();
    await download.locator('#review').click();
    await download.locator('[data-tab=orders]').click();await download.locator('#newTask').click();
    assert(await download.locator('#confirmation').isVisible());
    assert.match(await download.locator('#confirmationBody').innerText(),/draft-export/);
    await download.locator('#defaults').click();
    await download.locator('#targetDirectory').fill(path.join(data,'defaults-only'));
    await download.locator('#newTask').click();
    assert(await download.locator('#confirmation').isVisible());
    assert.match(await download.locator('#confirmationBody').innerText(),/draft-export/);
    assert.equal(await download.locator('#cartCount').textContent(),'1');
    report.draftNavigation={stepPreserved:true,selectionPreserved:true,defaultsDoNotResetDraft:true};
    // Labelled RTT fixtures make the four latency colors reproducible in captures.
    for(const page of [admin,download])await page.route('**/api/source-latency',route=>route.fulfill({json:{sources:[
      {id:'official',rtt_ms:37},{id:'tsinghua',rtt_ms:200},{id:'sjtu',rtt_ms:500},
      {id:'sdu',rtt_ms:null},{id:'ustc',rtt_ms:900},{id:'bfsu',rtt_ms:80},{id:'aliyun',rtt_ms:300}
    ]}}));
    // State fixtures make intermediate and failed views reproducible for screenshots.
    const taskFixtures=[
      {...completed,id:'b'.repeat(32),status:'running',stage:'import',phase:'import',state:'importing',import_result:undefined,
        plan:{...completed.plan,models:completed.plan.models.map(m=>({...m,title:'UI fixture · local import'}))}},
      {...completed,id:'c'.repeat(32),status:'error',stage:'download',phase:'models',state:'error',import_result:undefined,
        error:'UI fixture · Source connection failed; check network settings.',
        plan:{...completed.plan,models:completed.plan.models.map(m=>({...m,title:'UI fixture · interrupted download'}))}}
    ];
    await admin.route('**/admin/downloads/api/jobs',async route=>{
      if(route.request().method()!=='GET')return route.continue();
      const real=await (await route.fetch()).json();await route.fulfill({json:{jobs:[...real.jobs,...taskFixtures]}});
    });
    const standaloneTask={...completed,auto_import:false,import_result:undefined};
    await download.route('**/api/jobs',async route=>{
      if(route.request().method()!=='GET')return route.continue();
      await route.fulfill({json:{jobs:[standaloneTask,...taskFixtures.map(j=>({...j,auto_import:false,stage:'download',phase:'models'}))]}});
    });
    await admin.evaluate(()=>refresh());await download.evaluate(()=>refresh());
    await admin.locator('#tab-models').click();
    await admin.locator('#modelSearch').fill('');
    await admin.locator(`[data-job="${'b'.repeat(32)}"] [data-action="stage-4"]`).click();
    await embedded.locator('#jobBody').filter({hasText:'b'.repeat(32)}).waitFor();
    assert.equal(await embedded.locator('#jobBody .job-progress progress').getAttribute('value'),null);
    assert.match(await embedded.locator('#jobBody').innerText(),/Local import has not completed/);
    assert.equal(await embedded.locator('#jobBody .export-location').count(),0);
    assert.equal(await download.locator('#jobs [data-status=error] .export-location').count(),0);
    await admin.locator('#tab-models').click();
    const tabZoom=(page,factor)=>worker.evaluate(async ({url,factor})=>{
      const tabs=await chrome.tabs.query({});const tab=tabs.find(t=>t.url===url);
      if(!tab)throw Error('owned tab missing');
      if(factor!==undefined)await chrome.tabs.setZoom(tab.id,factor);
      return chrome.tabs.getZoom(tab.id);
    },{url:page.url(),factor});
    // Chromium includes both display scaling and page zoom in devicePixelRatio.
    // Measure both tabs before changing zoom, which can be shared across a host.
    report.initialScale={};
    for(const [name,page] of [['admin',admin],['downloader',download]]) {
      const zoom=await tabZoom(page), dpr=await page.evaluate(()=>devicePixelRatio);
      assert(zoom>0 && dpr>0);
      report.initialScale[name]={zoom,dpr,displayDpr:dpr/zoom};
    }
    const zoom=async (page,factor)=>{
      await page.bringToFront();
      const actual=await tabZoom(page,factor);
      assert(Math.abs(actual-factor)<.001);
      const scale=report.initialScale[page===admin?'admin':'downloader'];
      await page.waitForFunction(expected=>Math.abs(devicePixelRatio-expected)<.01,scale.displayDpr*actual);
    };
    const check=async(page,label,mode,factor,width)=>{
      await page.evaluate(()=>scrollTo(0,0));await delay(120);
      const bounds=await page.evaluate(()=>({innerWidth,outerWidth,dpr:devicePixelRatio,
        scrollWidth:document.documentElement.scrollWidth,viewport:visualViewport.width}));
      if(width===360)assert.equal(bounds.innerWidth,360,`${label}: narrow viewport`);
      assert(bounds.scrollWidth<=bounds.innerWidth+1,`${label}: horizontal overflow ${JSON.stringify(bounds)}`);
      if(page===download) {
        const flow=await page.locator('.wizard-steps').evaluate(el=>{
          const boxes=[...el.children].map(c=>{const r=c.getBoundingClientRect();return {x:r.x,y:r.y,right:r.right,bottom:r.bottom};});
          return {boxes,arrows:el.querySelectorAll('.step-arrow').length};
        });
        assert.equal(flow.arrows,2);
        assert.equal(await page.locator('#wizardNav h2').count(),0);
        for(let i=1;i<flow.boxes.length;i++)assert(flow.boxes[i].x>=flow.boxes[i-1].right,`${label}: step overlap`);
        assert.equal(await page.locator('nav #version').count(),1);
        assert.equal(await page.locator('footer #version').count(),0);
        report.layoutChecks.push({label:`wizard-${label}`,...flow});
      }
      const footer=await page.evaluate(()=>{
        const bottom=document.querySelector('.nav-note,.nav-bottom');
        const box=bottom.getBoundingClientRect();
        const latency=bottom.querySelector('#backendLatency,#latency').getBoundingClientRect();
        return {top:box.top,bottom:box.bottom,left:box.left,right:box.right,height:innerHeight,
          latencyTop:latency.top,latencyBottom:latency.bottom};
      });
      assert(footer.top>=0 && footer.bottom<=footer.height+1,`${label}: bottom controls outside viewport ${JSON.stringify(footer)}`);
      assert(footer.latencyBottom<footer.bottom,`${label}: RTT must be above bottom information`);
      report.layoutChecks.push({label:`footer-${label}`,...footer});
      const file=label+'.png';
      // Playwright's CSS-sized clip can crop actual page-zoom screenshots.
      // Capture the compositor surface without a clip to retain the full viewport.
      const cdp=await context.newCDPSession(page);
      const capture=await cdp.send('Page.captureScreenshot',{format:'png',fromSurface:true,captureBeyondViewport:false});
      const image=Buffer.from(capture.data,'base64');fs.writeFileSync(path.join(data,file),image);await cdp.detach();
      bounds.imageWidth=image.readUInt32BE(16);bounds.imageHeight=image.readUInt32BE(20);
      assert(bounds.imageWidth>=bounds.innerWidth*bounds.dpr-2,`${label}: screenshot cropped`);
      report.captures.push({file,method:mode,zoom:factor,requestedWidth:width,...bounds});
    };
    const layout=async(page,label,controls)=>{
      for(const control of controls) {
        await control.scrollIntoViewIfNeeded();await control.click({trial:true});
      }
      for(const frame of page.frames()) {
        if(frame!==page.mainFrame() && !(await page.locator('#downloadFrame').isVisible()))continue;
        const bounds=await frame.evaluate(()=>({width:innerWidth,scrollWidth:document.documentElement.scrollWidth}));
        assert(bounds.scrollWidth<=bounds.width+1,`${label}: frame horizontal overflow ${JSON.stringify(bounds)}`);
      }
      report.layoutChecks.push({label,controlsReachable:controls.length,noDocumentOverflow:true});
    };
    // A long, labelled catalog-selection fixture exercises the actual cart and
    // confirmation DOM without submitting extra downloads.
    for (const factor of [.8,1,1.25,1.5,2]) {
      await zoom(download,factor);
      await download.evaluate(async()=>{
        await openView('new');
        document.querySelector('#targetPlatform').value='linux-amd64';
        selected=new Set(catalog.map(item=>item.id)); settingsState(); renderCatalog();
      });
      for (const step of ['network','catalog','confirmation']) {
        await download.evaluate(step=>{tab(step);document.querySelector('main').scrollTop=0;scrollTo(0,0);},step);
        const measurement=await download.evaluate(step=>{
          const el=document.querySelector(step==='confirmation'?'#confirmationBody':innerWidth>900?'#draftCart':'#cart');
          const main=document.querySelector('main'), before=main.scrollTop;
          const bounds=el.getBoundingClientRect();el.scrollTop=el.scrollHeight;
          return {step,width:innerWidth,height:innerHeight,top:bounds.top,bottom:bounds.bottom,
            client:el.clientHeight,total:el.scrollHeight,scrolled:el.scrollTop,mainBefore:before,mainAfter:main.scrollTop};
        },step);
        assert(measurement.total>measurement.client,JSON.stringify(measurement));
        assert(measurement.scrolled>0,JSON.stringify(measurement));
        assert.equal(measurement.mainBefore,measurement.mainAfter);
        if(measurement.width>900)assert(measurement.bottom<=measurement.height+1,JSON.stringify(measurement));
        if(step!=='confirmation') {
          await download.locator('#cart button').last().focus();
          assert(await download.locator('#cart button').last().evaluate(el=>{
            const r=el.getBoundingClientRect(), region=el.closest(innerWidth>900?'aside':'#cart').getBoundingClientRect();
            return r.top>=region.top && r.bottom<=region.bottom;
          }));
        }
        report.layoutChecks.push({label:'independent-cart-scroll',zoom:factor,...measurement});
        await download.screenshot({path:path.join(data,`cart-${step}-zoom-${factor*100}.png`)});
      }
    }
    for(const language of ['en','zh'])for(const mode of ['light','dark']) {
      await admin.locator('#locale').selectOption(language);
      await admin.locator('#tab-appearance').click();await admin.locator('#colorMode').selectOption(mode);
      await admin.locator('#tab-models').click();
      await download.locator('#locale').selectOption(language);await download.locator('#colorMode').selectOption(mode);
       for(const factor of [.8,1,1.25,1.5,2])for(const [name,page] of [['admin',admin],['downloader',download]]) {
         if(name==='downloader') {
           await page.locator('#newTask').click();await page.locator('[data-tab=network]').click();
           if(await page.locator('#pypiPicker').getAttribute('open')===null)await page.locator('#pypiPicker summary').click();
         } else {
           await page.locator('#downloadSettings').click();await embedded.locator('#network').waitFor({state:'visible'});
           await embedded.locator('#pypiPicker summary').click();
         }
         await zoom(page,factor);await check(page,`${name}-${language}-${mode}-zoom-${factor*100}`,'chrome.tabs.setZoom (real browser page zoom)',factor,1440);
         if(name==='admin') {
           await page.locator('#tab-models').click();
          await layout(page,`admin-models-${language}-${mode}-${factor}`,[page.locator('#tab-appearance'),page.locator('#viewDownloads')]);
          await page.locator('#downloadSettings').click();await embedded.locator('#network').waitFor({state:'visible'});
          await layout(page,`admin-settings-${language}-${mode}-${factor}`,[embedded.locator('#saveSettings')]);
          await page.evaluate(id=>openDownloadView('task',id,2),completed.id);
          await embedded.locator('#jobBody .resource-group').waitFor();
          await layout(page,`admin-detail-${language}-${mode}-${factor}`,[embedded.locator('#jobBody .stage-track button').last()]);
          await page.locator('#tab-models').click();
         } else {
          await page.locator('#defaults').click();
          await layout(page,`downloader-settings-${language}-${mode}-${factor}`,[page.locator('#saveSettings')]);
          await page.locator('[data-tab=orders]').click();
          await layout(page,`downloader-tasks-${language}-${mode}-${factor}`,[page.locator('#newTask')]);
        }
      }
    }
    for(const [name,page] of [['admin',admin],['downloader',download]]) {
      await zoom(page,1);await page.setViewportSize({width:360,height:900});
      if(name==='downloader')await page.evaluate(async()=>{
        await openView('new'); document.querySelector('#targetPlatform').value='linux-amd64';
        selected=new Set(catalog.map(item=>item.id)); settingsState(); renderCatalog();
      });
      if(name==='downloader')for(const step of ['network','catalog','confirmation']) {
        await page.evaluate(step=>{defaultsMode=false;tab(step);},step);
        assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
        const region=page.locator(step==='confirmation'?'#confirmationBody':'#cart');
        await region.scrollIntoViewIfNeeded();
        assert(await region.evaluate(el=>el.scrollHeight>el.clientHeight));
        await page.screenshot({path:path.join(data,`cart-${step}-360.png`)});
      }
      for(const language of ['en','zh'])for(const mode of ['light','dark']) {
         if(name==='admin') {
          await page.locator('#locale').selectOption(language);await page.locator('#tab-appearance').click();
          await page.locator('#colorMode').selectOption(mode);await page.locator('#tab-models').click();
          await page.locator('#downloadSettings').click();
          await embedded.locator('#network').waitFor({state:'visible'});
          await embedded.locator('#saveSettings').scrollIntoViewIfNeeded();
          await embedded.locator('#saveSettings').click({trial:true});
          await layout(page,`admin-embedded-${language}-${mode}-360`,[embedded.locator('#saveSettings')]);
           await embedded.locator('#pypiPicker summary').click();
         } else {
          await page.locator('#locale').selectOption(language);await page.locator('#colorMode').selectOption(mode);
           await page.locator('#newTask').click();await page.locator('[data-tab=network]').click();
           await page.locator('#pypiPicker summary').click();
        }
        await check(page,`${name}-${language}-${mode}-narrow-360`,'Playwright viewport emulation, not browser zoom',1,360);
      }
    }
    // Additional full-page detail/settings/catalog captures at normal layout.
    await admin.setViewportSize({width:1280,height:900});await download.setViewportSize({width:1280,height:900});
    for(const language of ['en','zh']) {
      await admin.bringToFront();
      await admin.locator('#locale').selectOption(language);await admin.locator('#tab-models').click();await admin.locator('#downloadSettings').click();
      await embedded.locator('#network').waitFor({state:'visible'});
      await admin.waitForFunction(()=>{
        const f=document.querySelector('#downloadFrame');
        return f.clientHeight>=f.contentDocument.body.scrollHeight;
      });
      const frameBounds=await admin.evaluate(()=>{
        const f=document.querySelector('#downloadFrame'),b=f.contentDocument.body;
        return {height:f.clientHeight,body:b.getBoundingClientRect().height,scroll:b.scrollHeight};
      });
      assert(frameBounds.height>=frameBounds.scroll,JSON.stringify(frameBounds));
      report.layoutChecks.push({label:`embedded-autoheight-${language}`,...frameBounds});
      await admin.screenshot({path:path.join(data,`admin-settings-${language}.png`),fullPage:true});
      await admin.evaluate(id=>openDownloadView('task',id,2),completed.id);
      await embedded.locator('#jobBody .resource-group').waitFor();
      await admin.screenshot({path:path.join(data,`admin-task-${language}.png`),fullPage:true});
      await download.bringToFront();
      await download.locator('#locale').selectOption(language);await download.locator('[data-tab=orders]').click();await download.locator('#newTask').click();
      await download.locator('[data-tab=network]').click();
      await download.locator('#targetPlatform').selectOption('linux-amd64');
      await download.locator('#nextModels').click();
      const model=download.locator('[data-model=whisper_small]');
      if(!(await model.getAttribute('class')).split(' ').includes('selected'))await model.click();
      await download.evaluate(()=>document.querySelector('main').scrollTop=0);
      await download.screenshot({path:path.join(data,`downloader-models-${language}.png`),fullPage:true});
    }
    assert.deepEqual(errors,[]);
    report.status='passed';fs.writeFileSync(path.join(data,'report.json'),JSON.stringify(report,null,2));
    console.log('PASS real browser zoom, responsive workspace, network defaults and automatic import: '+data);
  } finally {
    if(context)await context.close();
    for(const child of processes)if(child.exitCode===null){child.kill('SIGTERM');await new Promise(resolve=>child.once('exit',resolve));}
  }
}
main().catch(error=>{console.error(error);process.exitCode=1;});
