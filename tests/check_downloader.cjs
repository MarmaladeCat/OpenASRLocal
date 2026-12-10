/* Real browser + owned downloader process. Fixture weights do not establish inference. */
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const {spawn,spawnSync}=require('node:child_process');
const {once}=require('node:events');
const root=path.resolve(__dirname,'..');
process.env.PLAYWRIGHT_BROWSERS_PATH=path.join(root,'.cache/test-lab/browsers');
const {chromium}=require(path.join(root,'.cache/test-lab/ui/node_modules/playwright'));
async function main(){
  fs.mkdirSync(path.join(root,'test-results'),{recursive:true});
  const data=fs.mkdtempSync(path.join(root,'test-results/downloader-browser-'));
  const env={...process.env,PYTHONPATH:[path.join(root,'src'),path.join(root,'tests')].join(path.delimiter),
    OPENLOCALASR_WHEELHOUSE:path.join(data,'no-release-wheels')};
  const fixture=spawnSync(process.argv[2],['-c','import sys; from pathlib import Path; from test_offline_bundles import fixture_model; fixture_model(Path(sys.argv[1]))',path.join(data,'models')],{cwd:root,env,encoding:'utf8'});
  assert.equal(fixture.status,0,fixture.stderr);
  const child=spawn(process.argv[2],['scripts/downloader.py','--port','0','--work-dir',data],{cwd:root,env,stdio:['ignore','pipe','pipe']});
  let output='',errorsText='',browser;
  child.stdout.on('data',chunk=>output+=chunk);
  child.stderr.on('data',chunk=>errorsText+=chunk);
  const exited=once(child,'exit');
  try{
    let url;
    for(let n=0;!url;n++){
      url=output.match(/http:\/\/[^\s]+\/\?key=[^\s]+/)?.[0];
      if(url)break;
      if(n>100||child.exitCode!==null)throw Error('Startup failed: '+errorsText);
      await new Promise(resolve=>setTimeout(resolve,100));
    }
    const address=new URL(url).origin;
    assert.equal((await fetch(address+'/')).status,401);
    browser=await chromium.launch({headless:true,channel:'chromium'});
    const page=await browser.newPage({viewport:{width:1280,height:900}}),errors=[];
    page.on('pageerror',error=>errors.push(error.message));
    await page.addInitScript(()=>{
      window.beepCount=0;
      const original=OscillatorNode.prototype.start;
      OscillatorNode.prototype.start=function(...args){window.beepCount++;return original.apply(this,args);};
    });
    await page.goto(url);
    await page.locator('#targetPlatform').waitFor();
    assert.equal(page.url(),address+'/');
    await page.locator('#locale').selectOption('en');
    // Settings contain long platform names, URLs and work paths; grid min-content
    // sizing must not push the entire page beyond a phone viewport.
    for(const locale of ['zh','en']){
      await page.locator('#locale').selectOption(locale);
      for(const width of [1280,900,360]){
        await page.setViewportSize({width,height:900});
        assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true,
          `settings overflow: ${locale} ${width}`);
        await page.screenshot({path:path.join(data,`settings-${locale}-${width}.png`),fullPage:true});
      }
    }
    await page.setViewportSize({width:1280,height:900});
    assert.equal(await page.locator('#review').isDisabled(),true);
    await page.locator('#targetPlatform').selectOption('windows-amd64');
    await page.locator('#connectionMode').selectOption('direct');
    await page.locator('#saveSettings').click();
    await page.waitForFunction(()=>document.querySelector('[data-tab="network"]').classList.contains('done'));
    await page.locator('#nextModels').click();
    await page.locator('#products .card').first().waitFor();
    for(const locale of ['zh','en']){
      await page.locator('#locale').selectOption(locale);
      for(const width of [1280,900,360]){
        await page.setViewportSize({width,height:900});
        const boxes=await page.locator('.filters input,.filters select').evaluateAll(items=>items.map(item=>{
          const {y,height}=item.getBoundingClientRect();return {y,height};
        }));
        assert.ok(Math.abs(boxes[1].y-boxes[2].y)<1,'filter selects must align');
        if(width>540)assert.ok(Math.abs(boxes[0].y-boxes[1].y)<1,'search must align with filters');
        assert.ok(boxes.every(box=>Math.abs(box.height-boxes[0].height)<1),'equal control heights');
        assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
        await page.screenshot({path:path.join(data,`filters-${locale}-${width}.png`),fullPage:true});
      }
    }
    await page.setViewportSize({width:1280,height:900});
    const qwen17=page.locator('[data-model="qwen3_asr_1_7b"]');
    assert.equal(await qwen17.count(),1);
    assert.equal(await qwen17.locator('select').count(),0);
    assert.equal(await page.locator('[data-model="qwen3_asr_17b"]').count(),0);
    await qwen17.locator('button').click();
    assert.match(await page.locator('#cart').textContent(),/qwen3_asr_1_7b/);
    await qwen17.locator('button').click();
    assert.equal(await page.locator('[data-model="qwen3_asr_06b"]').count(),1);
    assert.equal(await page.locator('[data-model="qwen3_asr_0_6b"]').count(),0);
    await page.locator('[data-model="qwen3_asr_06b"] select').selectOption('qwen3_asr_0_6b');
    assert.equal(await page.locator('[data-model="qwen3_asr_0_6b"]').count(),1);
    assert.equal(await page.locator('[data-model="qwen3_asr_06b"]').count(),0);
    const catalog=await page.evaluate(()=>fetch('/api/catalog').then(r=>r.json()));
    await page.locator('#category').selectOption('realtime');
    assert.ok(await page.locator('#products .card').count()>0);
    assert.equal(await page.locator('#products .card:not([data-category="realtime"])').count(),0);
    await page.locator('#category').selectOption('segmented');
    assert.equal(await page.locator('#products .card[data-category="realtime"]').count(),0);
    await page.locator('#languageFilter').selectOption('ja');
    for(const id of await page.locator('#products .card').evaluateAll(cards=>cards.map(c=>c.dataset.model)))
      assert.ok(catalog.models.find(m=>m.id===id).languages.codes.includes('ja'));
    await page.locator('#category').selectOption('all');
    await page.locator('#languageFilter').selectOption('');
    const whisperCard=page.locator('[data-model="whisper_small"]');
    const inventory=catalog.models.find(m=>m.id==='whisper_small').inventory;
    assert.ok((await whisperCard.textContent()).includes((inventory.download_bytes/1e9).toFixed(3)+' GB'));
    assert.ok(!(await whisperCard.textContent()).includes('Weights'));
    assert.ok(!(await whisperCard.textContent()).includes('Dependency download'));
    assert.ok((await whisperCard.locator('.tag').first().textContent()).includes('Realtime'));
    await whisperCard.locator('summary').filter({hasText:'File inventory'}).click();
    assert.equal(await whisperCard.locator('tbody tr').count(),inventory.files.length);
    const measured=catalog.models.find(m=>m.benchmark);
    const measuredCard=page.locator(`[data-model="${measured.id}"]`);
    await measuredCard.locator('summary').filter({hasText:'FLEURS measurements'}).click();
    assert.ok((await measuredCard.textContent()).includes(catalog.benchmark_reference.date));
    for(const model of ['funasr_sensevoice_small','funasr_paraformer_zh'])
      await page.locator(`[data-model="${model}"] button`).click();
    await page.locator('#review').click();
    await page.waitForFunction(()=>document.querySelector('#notice').textContent.includes('product wheel'));
    assert.equal(await page.locator('[data-tab="verification"]').count(),0);
    assert.equal(await page.locator('#submit').count(),0);
    await page.locator('#locale').selectOption('zh');
    assert.equal(await page.locator('#cartCount').textContent(),'2');
    assert.equal(await page.locator('#cart .cart-card').count(),2);
    await page.locator('#locale').selectOption('en');
    await page.screenshot({path:path.join(data,'cart-desktop.png'),fullPage:true});
    await page.setViewportSize({width:360,height:800});
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
    await page.screenshot({path:path.join(data,'cart-mobile.png'),fullPage:true});
    await page.setViewportSize({width:1280,height:900});
    await page.locator('[data-tab="catalog"]').click();
    for(const model of ['funasr_sensevoice_small','funasr_paraformer_zh'])
      await page.locator(`[data-model="${model}"] button`).click();
    await page.locator('[data-model="whisper_small"] button').click();
    await page.locator('#includeEnvironments').uncheck();
    await page.locator('#sound').click();
    await page.waitForFunction(()=>window.beepCount===1);
    await page.locator('[data-tab="network"]').click();
    assert.equal(await page.locator('#indexUrl').isDisabled(),true);
    assert.equal(await page.locator('#hfEndpoint').isDisabled(),true);
    assert.equal(await page.locator('#torchIndex').isDisabled(),true);
    await page.locator('#mirror').selectOption('custom');
    await page.locator('#indexUrl').fill('https://example.com/simple');
    await page.locator('#hfSource').selectOption('custom');
    await page.locator('#hfEndpoint').fill('https://hf.example.com');
    await page.locator('#torchSource').selectOption('cu124');
    assert.equal(await page.locator('#torchIndex').inputValue(),'https://download.pytorch.org/whl/cu124');
    await page.locator('#recipes').fill('{not yet valid');
    await page.locator('#locale').selectOption('zh');
    assert.equal(await page.locator('#recipes').inputValue(),'{not yet valid');
    await page.locator('#locale').selectOption('en');
    const unchanged=await page.evaluate(()=>fetch('/api/settings').then(r=>r.json()));
    assert.equal(unchanged.mirror,'official');
    await page.locator('#saveSettings').click();
    assert.match(await page.locator('#notice').textContent(),/Invalid recipe/);
    await page.locator('#resetSettings').click();
    assert.equal(await page.locator('#recipes').inputValue(),'{}');
    await page.locator('#mirror').selectOption('tsinghua');
    await page.locator('#saveSettings').click();
    await page.waitForFunction(()=>document.querySelector('#notice').textContent==='Saved and applied');
    const saved=await page.evaluate(()=>fetch('/api/settings').then(r=>r.json()));
    assert.equal(saved.network.index_url,'https://pypi.tuna.tsinghua.edu.cn/simple');
    await page.locator('[data-tab="catalog"]').click();
    await page.locator('#backend').selectOption('cuda');
    await page.locator('#review').click();
    await page.locator('#jobBody .verification-panel').waitFor();
    await page.locator('#backJobs').click();
    await page.locator('.job[data-status="ready"]').waitFor({timeout:30000});
    await page.waitForFunction(()=>window.beepCount===2);
    const downloadEvent=page.waitForEvent('download');
    await page.locator('.job a').click();
    const download=await downloadEvent,archive=path.join(data,'browser-export.zip');
    await download.saveAs(archive);
    const imported=spawnSync(process.argv[2],['-c',
      'import sys; from pathlib import Path; from openlocalasr.storage.offline_bundle import BundleStore; from openlocalasr.storage.model_catalog import ModelDownloads; root=Path(sys.argv[2]); result=BundleStore(root/"bundles",ModelDownloads(root/"models")).import_bundle(sys.argv[1]); assert result["models"][0]["status"]=="imported"',
      archive,path.join(data,'localasr')],{cwd:root,env,encoding:'utf8'});
    assert.equal(imported.status,0,imported.stderr);
    await page.locator('.job-select').click();
    await page.locator('#jobBody .component').first().waitFor();
    assert.ok(await page.locator('#jobBody .verification-table tr[data-state="ready"]').count()>0);
    assert.match(await page.locator('#jobBody').textContent(),/Verification passed/);
    assert.equal(await page.locator('#jobBody .stage-track .done').count(),3);
    assert.ok(await page.locator('#jobBody svg.model').count()>0);
    assert.ok(await page.locator('#jobBody svg.environment').count()>0);
    assert.ok((await page.locator('#jobBody').textContent()).includes('whisper_small'));
    const firstTasks=await page.evaluate(()=>fetch('/api/jobs').then(r=>r.json()));
    assert.equal(firstTasks.jobs.length,1,'verification and download use one task');
    assert.equal(firstTasks.jobs[0].plan.prepared,true);
    const firstDirectory=firstTasks.jobs.find(j=>j.kind==='download').directory;
    await page.locator('#backJobs').click();
    await page.locator('#newTask').click();
    assert.equal(await page.locator('[data-tab="catalog"]').evaluate(e=>e.classList.contains('done')),false);
    await page.locator('#nextModels').click();
    await page.locator('[data-model="whisper_small"] button').click();
    await page.locator('#review').click();
    await page.locator('#jobBody .verification-panel').waitFor();
    await page.locator('#backJobs').click();
    await page.waitForFunction(()=>document.querySelectorAll('.job[data-status="ready"]').length===2);
    const nextTasks=await page.evaluate(()=>fetch('/api/jobs').then(r=>r.json()));
    const downloads=nextTasks.jobs.filter(j=>j.kind==='download');
    assert.equal(new Set(downloads.map(j=>j.directory)).size,2);
    assert.ok(downloads.every(j=>fs.existsSync(path.join(j.directory,j.id+'.zip'))));
    assert.ok(downloads.some(j=>j.directory===firstDirectory));
    await page.locator('#jobFilter').selectOption('active');
    assert.equal(await page.locator('.job').count(),0);
    await page.locator('#jobFilter').selectOption('ready');
    assert.equal(await page.locator('.job').count(),2);
    await page.locator('.job-select').last().click();
    assert.equal(await page.locator('#jobBody').getAttribute('data-job'),downloads[0].id);
    for(const locale of ['zh','en']){
      await page.locator('#locale').selectOption(locale);
      for(const width of [1280,360]){
        await page.setViewportSize({width,height:900});
        assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
        await page.screenshot({path:path.join(data,`task-detail-${locale}-${width}.png`),fullPage:true});
      }
    }
    await page.setViewportSize({width:1280,height:900});
    // Deterministic display-only snapshots exercise long-running states; real-worker
    // completion/export is checked above. These fixtures are not network acceptance.
    const base=structuredClone(downloads[0]), live=structuredClone(base);
    live.id='display-transfer'; live.status='running'; live.stage='download'; live.phase='dependencies';
    live.state='downloading'; live.item='fixture-runtime'; live.received=250; live.total=1000;
    live.plan.environments=[{id:'fixture-env',title:'Fixture runtime',recipe:{engine:'fixture',device:'cpu'},
      models:['whisper_small'],files:[{name:'fixture-runtime',path:'fixture.whl',version:'1.0',bytes:1000}]}];
    live.verification['fixture-env:fixture-runtime']={group:'fixture-env',name:'fixture-runtime',version:'1.0',bytes:1000,state:'ready'};
    live.components={};
    const checking={...structuredClone(live),id:'display-verification',stage:'verification',phase:'inventory',state:'checking'};
    checking.plan.prepared=false; checking.verification={};
    const failed={...structuredClone(live),id:'display-error',status:'error',error:'Fixture source unavailable'};
    const cancelled={...structuredClone(live),id:'display-cancelled',status:'cancelled'};
    const queued={...structuredClone(checking),id:'display-queued',status:'queued',phase:'queued'};
    await page.route('**/api/jobs',route=>route.fulfill({json:{jobs:[...downloads,live,checking,failed,cancelled,queued]}}));
    await page.locator('[data-tab="orders"]').click();
    await page.locator('#jobFilter').selectOption('all');
    await page.locator('.job[data-job="display-transfer"]').waitFor();
    for(const locale of ['zh','en']){
      await page.locator('#locale').selectOption(locale);
      for(const width of [1280,360]){
        await page.setViewportSize({width,height:900});
        assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
        await page.screenshot({path:path.join(data,`task-states-fixture-${locale}-${width}.png`),fullPage:true});
      }
    }
    await page.locator('.job[data-job="display-transfer"] .job-select').click();
    const dependency=page.locator('[data-component="fixture-env:fixture-runtime"]');
    assert.equal(await dependency.locator('progress').getAttribute('value'),'0','verified does not mean downloaded');
    live.components['fixture-env:fixture-runtime']={group:'fixture-env',name:'fixture-runtime',bytes:1000,received:250,state:'downloading'};
    await page.waitForFunction(()=>document.querySelector('[data-component="fixture-env:fixture-runtime"] progress')?.value===25);
    await page.locator('details[data-detail="fixture-env"] summary').click();
    live.components['fixture-env:fixture-runtime'].received=500;
    await page.waitForFunction(()=>document.querySelector('[data-component="fixture-env:fixture-runtime"] progress')?.value===50);
    assert.equal(await page.locator('details[data-detail="fixture-env"]').getAttribute('open'),null,'polling preserves collapse state');
    live.components['fixture-env:fixture-runtime'].state='retrying';
    await page.waitForFunction(()=>document.querySelector('[data-component="fixture-env:fixture-runtime"]')?.textContent.includes('waiting to retry'));
    assert.equal(await dependency.locator('progress').getAttribute('value'),'50','rate limiting keeps received progress');
    await page.locator('#locale').selectOption('zh');
    assert.ok((await dependency.textContent()).includes('等待重试'));
    await page.unroute('**/api/jobs');
    await page.setViewportSize({width:1280,height:900});
    await page.reload();
    await page.locator('[data-tab="orders"]').click();
    await page.locator('.job[data-status="ready"]').first().waitFor();
    assert.equal(await page.evaluate(()=>window.beepCount),0);
    await page.screenshot({path:path.join(data,'completed.png'),fullPage:true});
    page.on('dialog',dialog=>dialog.accept());
    await page.locator('#quit').click();
    await page.waitForFunction(()=>/Downloader closed|下载器已关闭/.test(document.querySelector('#notice').textContent));
    const [code]=await exited;
    assert.equal(code,0,errorsText);
    await assert.rejects(fetch(address+'/api/jobs'));
    assert.deepEqual(errors,[]);
    fs.writeFileSync(path.join(data,'report.json'),JSON.stringify({passed:true,checks:['key redirect','realtime filter and badge','language filter','model totals in GB without weights or dependencies','shared benchmark date','cart cards','bilingual selection and settings draft','mobile layout','single-task automatic verification and download','retained verification results','model/environment SVG icons','task filtering and independent details','unsaved settings isolation','save validation and restore','mirror and HF custom-only URL editing','Torch source options','audio oscillator on completion','real worker fixture export','LocalASR import','reload','explicit shutdown']},null,2));
    console.log('Downloader browser acceptance passed: '+data);
  }finally{
    if(browser)await browser.close();
    if(child.exitCode===null)child.kill('SIGTERM');
  }
}
main().catch(error=>{console.error(error);process.exitCode=1;});
