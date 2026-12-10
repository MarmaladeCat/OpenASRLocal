/* Real browser + real isolated service. Empty-model errors are not inference acceptance. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const net = require('node:net');
const {spawn,spawnSync} = require('node:child_process');
const root=path.resolve(__dirname,'..');
process.env.PLAYWRIGHT_BROWSERS_PATH=path.join(root,'.cache/test-lab/browsers');
const {chromium}=require(path.join(root,'.cache/test-lab/ui/node_modules/playwright'));
async function main(){
  fs.mkdirSync(path.join(root,'test-results'),{recursive:true});
  const data=fs.mkdtempSync(path.join(root,'test-results/admin-browser-'));
  const reservation=net.createServer();await new Promise(resolve=>reservation.listen(0,'127.0.0.1',resolve));
  const port=reservation.address().port;await new Promise(resolve=>reservation.close(resolve));
  const address=process.env.OPENLOCALASR_TEST_URL||`http://127.0.0.1:${port}`;
  const key=process.env.OPENLOCALASR_TEST_PASSWORD||'browser-fixture-password';
  const logfile=fs.openSync(path.join(data,'service.log'),'w');
  const child=process.env.OPENLOCALASR_TEST_URL?null:spawn(process.argv[2],['-m','openlocalasr','--port',String(port)],{cwd:root,
    env:{...process.env,PYTHONPATH:path.join(root,'src'),OPENLOCALASR_DATA:data,OPENLOCALASR_MODEL:''},stdio:['ignore',logfile,logfile]});
  let browser;
  try {
    for(let n=0;;n++){try{if((await fetch(address+'/health')).ok)break;}catch{}if(n>100||(child&&child.exitCode!==null))throw Error('service startup failed');await new Promise(resolve=>setTimeout(resolve,100));}
    browser=await chromium.launch({headless:true,channel:'chromium'});
    const page=await browser.newPage({viewport:{width:1280,height:900}}),errors=[];
    page.on('pageerror',error=>errors.push(error.message));
    await page.goto(address+'/settings');
    await page.locator('#locale').selectOption('en');
    await page.waitForFunction(()=>!document.querySelector('#loginButton').disabled);
    const setup=await page.locator('#confirmLabel').isVisible();
    if(setup){
      await page.locator('#key').fill(key);await page.locator('#confirmPassword').fill('different-password');
      await page.locator('#loginButton').click();
      await page.waitForFunction(()=>document.querySelector('#notice').textContent.includes('match'));
      await page.locator('#confirmPassword').fill(key);
    }else{
      await page.locator('#key').fill('wrong');await page.locator('#loginButton').click();
      await page.waitForFunction(()=>document.querySelector('#notice').textContent.includes('Invalid'));
    }
    const loginResponse=page.waitForResponse(response=>response.url().includes('/v1/admin/auth/'+(setup?'setup':'login'))&&response.status()<300);
    await page.locator('#key').fill(key);await page.locator('#key').press('Enter');
    let adminToken=(await (await loginResponse).json()).token;
    await page.locator('#workspace').waitFor({state:'visible'});
    assert.equal(await page.locator('#status').textContent(),'Unconfigured');
    await page.locator('#tab-downloads').click();
    const downloads=page.frameLocator('#downloadFrame');
    await downloads.locator('#targetPlatform').waitFor();
    await downloads.locator('#locale').selectOption('en');
    await downloads.locator('#directory').filter({hasText:'downloads'}).waitFor();
    assert.equal(await downloads.locator('#quit').textContent(),'Return to environment installation');
    if(child){
      const fixture=spawnSync(process.argv[2],['-c',
        'import sys; from pathlib import Path; from test_offline_bundles import fixture_model; fixture_model(Path(sys.argv[1]))',
        path.join(data,'downloads/models')],{cwd:root,env:{...process.env,
          PYTHONPATH:[path.join(root,'src'),path.join(root,'tests')].join(path.delimiter)},encoding:'utf8'});
      assert.equal(fixture.status,0,fixture.stderr);
      await downloads.locator('#targetPlatform').selectOption('linux-amd64');
      await downloads.locator('#saveSettings').click();
      await downloads.locator('#nextModels').click();
      await downloads.locator('[data-model="whisper_small"] button').click();
      await downloads.locator('#includeEnvironments').uncheck();
      await downloads.locator('#review').click();
      await downloads.locator('#jobBody .verification-panel').waitFor();
      await page.locator('#tab-offline').click();
      await page.locator('#tab-downloads').click();
      await downloads.locator('[data-tab="orders"]').click();
      await downloads.locator('.job[data-status="ready"]').waitFor({timeout:30000});
      await downloads.locator('.job-select').click();
      assert.match(await downloads.locator('#jobBody').textContent(),/Verification passed/);
      assert.equal(await downloads.locator('#submit').count(),0);
      assert.equal(await downloads.locator('#jobBody .stage-track .done').count(),3);
    }
    for(const width of [1280,360]){
      await page.setViewportSize({width,height:900});
      assert.equal(await downloads.locator('html').evaluate(el=>el.scrollWidth<=innerWidth),true);
    }
    await page.setViewportSize({width:1280,height:900});
    await downloads.locator('#quit').click();
    await page.locator('#page-offline').waitFor({state:'visible'});
    // Only the locally owned service receives fixtures; external native acceptance retains its own data.
    if(child){
      const packagePath=path.join(data,'offline-fixture.zip');
      const prepared=spawnSync(process.argv[2],['-c',
        'import shutil,sys; from test_offline_bundles import BundleTests; f=BundleTests(); f.setUp(); p,_=f.bundle(environment=True); shutil.copyfile(p,sys.argv[1]); f.doCleanups()',
        packagePath],{cwd:root,env:{...process.env,PYTHONPATH:[path.join(root,'src'),path.join(root,'tests')].join(path.delimiter)},encoding:'utf8'});
      assert.equal(prepared.status,0,prepared.stderr);
      await page.locator('#tab-offline').click();
      await page.locator('#importFile').setInputFiles(packagePath);
      await page.locator('#importForm button').click();
      await page.locator('#importedEnvironments .card').waitFor();
      assert.match(await page.locator('#importJobs').textContent(),/whisper_small/);
      await page.locator('#importedEnvironments button').click();
      await page.locator('#importedEnvironments .badge[data-state="ready"]').waitFor({timeout:60000});
      const importedName=await page.locator('#importedEnvironments h3').textContent();
      await page.locator('#tab-models').click();
      await page.locator('#modelSearch').fill('whisper_small');
      await page.locator('#refreshModels').click();
      await page.locator('#modelList .badge[data-state="ready"]').waitFor();
      await page.locator('#modelList button').filter({hasText:'Download commands'}).click();
      await page.locator('#downloadInstructions').waitFor({state:'visible'});
      assert.match(await page.locator('#commandList').textContent(),/hf download/);
      await page.locator('#commandShell').selectOption('powershell');
      assert.match(await page.locator('#commandList').textContent(),/\$env:HF_ENDPOINT/);
      await page.locator('#modelList button.primary').click();
      await page.locator('#runtimeSelection').selectOption(importedName);
      await page.locator('#replicas').fill('cpu,cpu');
      assert.equal(await page.locator('#runtimeSelection').inputValue(),importedName);
      await page.locator('#replicas').fill('cpu');
      assert.equal(await page.locator('#runtimeSelection').inputValue(),importedName);
      await page.locator('#runtimeSelection').selectOption('auto');
      assert.match(await page.locator('#runtimeSummary').textContent(),/select an imported environment explicitly/);
      await page.locator('#runtimeSelection').selectOption(importedName);
      await page.locator('#locale').selectOption('zh');
      assert.equal(await page.locator('#runtimeSelection').inputValue(),importedName);
      await page.locator('#locale').selectOption('en');
      await page.locator('#tab-offline').click();
      await page.locator('#importFile').setInputFiles(packagePath);
      await page.locator('#importForm button').click();
      await page.waitForFunction(()=>document.querySelector('#importJobs').textContent.includes('Reused'));
      const damaged=path.join(data,'damaged.zip');fs.writeFileSync(damaged,'invalid');
      await page.locator('#importFile').setInputFiles(damaged);
      await page.locator('#importForm button').click();
      await page.waitForFunction(()=>document.querySelector('#importJobs').textContent.includes('damaged'));
      await page.screenshot({path:path.join(data,'offline-packages.png'),fullPage:true});
    }
    await page.locator('#tab-models').click();
    await page.locator('#modelSearch').fill('qwen3_asr_06b');
    assert.equal(await page.locator('#modelList .card').count(),1);
    await page.locator('#modelList button.primary').click();
    await page.locator('#model option[value="qwen3_asr_06b"]').waitFor({state:'attached'});
    await page.locator('#name').fill('browser-qwen');
    assert.match(await page.locator('#runtimeSummary').textContent(),/qwen-cpu/);
    assert.equal(await page.locator('#runtime, #engine').count(),0);
    await page.locator('#model').selectOption('funasr_sensevoice_small');
    assert.deepEqual(await page.locator('#precision option').evaluateAll(items=>items.map(item=>item.value)),['default','float32']);
    assert.equal(await page.locator('#hotwords').isDisabled(),true);
    await page.locator('#model').selectOption('zipformer_zh_en');
    await page.locator('#replicas').fill('cuda:0');
    assert.equal(await page.locator('#runtimeInstall').isDisabled(),true);
    assert.equal(await page.locator('#replicas').evaluate(el=>el.checkValidity()),false);
    await page.locator('#replicas').fill('cpu');
    await page.locator('#model').selectOption('qwen3_asr_06b');
    await page.locator('#hotwords').fill('OpenLocalASR');
    await page.locator('#offline').check();
    await page.locator('#autoDownload').uncheck();
    await page.locator('#locale').selectOption('zh');
    assert.equal(await page.locator('#name').inputValue(),'browser-qwen');
    await page.locator('#tab-appearance').click();
    await page.locator('#theme').selectOption('github');
    await page.locator('#colorMode').selectOption('dark');
    assert.equal(await page.locator('html').getAttribute('data-mode'),'dark');
    await page.locator('#tab-deployments').click();
    assert.equal(await page.locator('#name').inputValue(),'browser-qwen');
    await page.locator('#deploymentForm button.primary').click();
    await page.locator('#deploymentList .card h3').filter({hasText:'browser-qwen'}).waitFor();
    await page.waitForFunction(()=>document.querySelector('#deploymentList').textContent.includes('model missing'));
    const configuration=await (await fetch(address+'/v1/config',{headers:{Authorization:'Bearer '+adminToken}})).json();
    assert.equal(configuration.deployments[0].hotwords[0],'OpenLocalASR');
    assert.equal(configuration.deployments[0].runtime,'auto');
    await page.locator('#tab-benchmarks').click();
    const reference=JSON.parse(fs.readFileSync(path.join(root,'src/openlocalasr/domain/benchmark_reference.json'),'utf8'));
    assert.equal(await page.locator('#referenceTable tbody tr').count(),reference.asr.length);
    assert((await page.locator('#referenceMeta').textContent()).includes(reference.date));
    assert((await page.locator('#referenceMeta').textContent()).includes(reference.manifest_sha256));
    if(reference.hardware)assert((await page.locator('#referenceMeta').textContent()).includes(reference.hardware.zh));
    const cells=await page.locator('#referenceTable tbody tr').first().locator('td').allTextContents();
    assert.equal(cells[0],reference.asr[0][0]);
    assert.equal(cells[1],(reference.asr[0][1]*100).toFixed(2)+'%');
    await page.screenshot({path:path.join(data,'evaluation-zh.png'),fullPage:true});
    await page.locator('#locale').selectOption('en');
    assert((await page.locator('#referenceMeta').textContent()).includes(reference.date));
    if(reference.hardware)assert((await page.locator('#referenceMeta').textContent()).includes(reference.hardware.en));
    await page.screenshot({path:path.join(data,'evaluation-en.png'),fullPage:true});
    await page.locator('#referenceGroup').selectOption('online');
    assert.equal(await page.locator('#referenceTable tbody tr').count(),reference.online.length);
    assert((await page.locator('#referenceMeta').textContent()).includes('were not rerun'));
    assert((await page.locator('#referenceMeta').textContent()).includes(reference.online_date||reference.date));
    await page.locator('#referenceGroup').selectOption('asr');
    await page.locator('#locale').selectOption('zh');
    await page.locator('#tab-deployments').click();
    await page.screenshot({path:path.join(data,'desktop.png'),fullPage:true});
    await page.locator('#tab-access').click();
    await page.locator('#keyName').fill('Browser Portal');
    await page.locator('#keyForm button').click();
    await page.locator('#issuedKey').waitFor({state:'visible'});
    const clientKey=await page.locator('#keyValue').textContent();
    assert(clientKey.startsWith('olasr_'));
    await page.context().grantPermissions(['clipboard-read','clipboard-write'],{origin:address});
    // Real clipboard round-trips, including HTTP's missing API and denied async access.
    for(const mode of ['modern','missing','denied']){
      await page.evaluate(async mode=>{
        await navigator.clipboard.writeText('clipboard-regression-sentinel');
        document.querySelector('#notice').textContent='';
        if(mode!=='modern')Object.defineProperty(navigator,'clipboard',{configurable:true,value:
          mode==='missing'?undefined:{writeText:async()=>{throw new Error('Permission denied');}}});
      },mode);
      await page.locator('#copyKey').click();
      await page.waitForFunction(()=>document.querySelector('#notice').textContent==='Key 已复制');
      await page.evaluate(()=>{delete navigator.clipboard;});
      assert.equal(await page.evaluate(()=>navigator.clipboard.readText()),clientKey,mode);
    }
    await page.evaluate(()=>{
      Object.defineProperty(navigator,'clipboard',{configurable:true,value:undefined});
      window.savedExecCommand=document.execCommand;
      document.execCommand=()=>false;
    });
    await page.locator('#copyKey').click();
    await page.waitForFunction(()=>document.querySelector('#notice').textContent.includes('剪贴板不可用'));
    assert.equal(await page.evaluate(()=>getSelection().toString()),clientKey);
    assert.equal(await page.locator('#copyKey').evaluate(el=>document.activeElement===el),true);
    await page.evaluate(()=>{delete navigator.clipboard;document.execCommand=window.savedExecCommand;delete window.savedExecCommand;});
    const clientHeaders={Authorization:'Bearer '+clientKey};
    assert.equal((await fetch(address+'/v1/service',{headers:clientHeaders})).status,200);
    assert.equal((await fetch(address+'/v1/config',{headers:clientHeaders})).status,403);
    assert.equal((await fetch(address+'/admin/downloads/api/catalog',{headers:clientHeaders})).status,403);
    assert.equal((await fetch(address+'/admin/downloads/api/settings',{method:'POST',
      headers:{Authorization:'Bearer '+adminToken,Origin:'https://foreign.example','Content-Type':'application/json'},body:'{}'})).status,403);
    await page.locator('#locale').selectOption('en');
    await page.locator('#keyList input').fill('Renamed Portal');
    await page.locator('#keyList button').filter({hasText:'Rename'}).click();
    await page.locator('#keyList h3').filter({hasText:'Renamed Portal'}).waitFor();
    await page.locator('#keyList button').filter({hasText:'Disable'}).click();
    await page.locator('#keyList .badge[data-state="disabled"]').waitFor();
    assert.equal((await fetch(address+'/v1/service',{headers:clientHeaders})).status,401);
    await page.locator('#keyList button').filter({hasText:'Enable'}).click();
    await page.locator('#keyList .badge[data-state="enabled"]').waitFor();
    assert.equal((await fetch(address+'/v1/service',{headers:clientHeaders})).status,200);
    await page.locator('#hideKey').click();
    assert.equal(await page.locator('#keyValue').textContent(),'');
    await page.screenshot({path:path.join(data,'access.png'),fullPage:true});
    await page.setViewportSize({width:360,height:780});
    for(const tab of ['overview','models','offline','deployments','access','benchmarks','appearance']){
      await page.locator('#tab-'+tab).click();
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),tab+' page overflow');
    }
    await page.locator('#tab-deployments').click();
    await page.screenshot({path:path.join(data,'mobile.png'),fullPage:true});
    await page.locator('#deploymentList button').filter({hasText:'Remove deployment'}).click();
    await page.waitForFunction(()=>!document.querySelector('#deploymentList').textContent.includes('browser-qwen'));
    await page.locator('#logout').click();
    await page.locator('#login').waitFor({state:'visible'});
    assert.equal((await fetch(address+'/v1/config',{headers:{Authorization:'Bearer '+adminToken}})).status,401);
    assert.equal(await page.locator('#workspace').isVisible(),false);
    assert.equal(await page.evaluate(key=>Object.values(localStorage).some(v=>v.includes(key)),key),false);
    assert.equal(await page.evaluate(key=>Object.values(localStorage).some(v=>v.includes(key)),clientKey),false);
    await page.locator('#key').fill(clientKey);await page.locator('#key').press('Enter');
    await page.waitForFunction(()=>document.querySelector('#notice').textContent.includes('Invalid management password'));
    assert.equal(await page.locator('#workspace').isVisible(),false);
    await page.reload();
    assert.equal(await page.locator('html').getAttribute('data-theme'),'github');
    assert.equal(await page.locator('html').getAttribute('data-mode'),'dark');
    await page.locator('#key').fill(key);await page.locator('#key').press('Enter');
    await page.locator('#workspace').waitFor({state:'visible'});
    await page.locator('#tab-access').click();
    assert.equal(await page.locator('#keyValue').textContent(),'');
    await page.locator('#keyList button').filter({hasText:'Revoke'}).click();
    await page.locator('#keyList .badge[data-state="revoked"]').waitFor();
    assert.equal((await fetch(address+'/v1/service',{headers:clientHeaders})).status,401);
    await page.locator('#currentPassword').fill(key);
    await page.locator('#newPassword').fill('changed-browser-password');
    await page.locator('#newPasswordConfirm').fill('changed-browser-password');
    const changed=page.waitForResponse(response=>response.url().endsWith('/v1/admin/auth/password')&&response.ok());
    await page.locator('#passwordForm button').click();
    adminToken=(await (await changed).json()).token;
    assert.equal((await fetch(address+'/v1/config',{headers:{Authorization:'Bearer '+adminToken}})).status,200);
    await page.locator('#tab-overview').focus();
    await page.keyboard.press('ArrowDown');
    assert.equal(await page.locator('#tab-models').getAttribute('aria-selected'),'true');
    // A session revoked elsewhere must return this page to login on its next request.
    assert.equal((await fetch(address+'/v1/admin/auth/logout',{method:'POST',headers:{Authorization:'Bearer '+adminToken}})).status,200);
    await page.locator('#refresh').click();
    await page.locator('#login').waitFor({state:'visible'});
    assert.equal(await page.locator('#keyValue').textContent(),'');
    assert.deepEqual(errors,[]);
    console.log('PASS sidebar, model-owned settings, bilingual drafts, persistent profiles, key lifecycle, themes, responsive layout and logout:',data);
  } finally {
    if(browser)await browser.close();
    if(child){
      if(process.platform==='win32'&&child.exitCode===null){
        const killer=spawn('taskkill',['/PID',String(child.pid),'/T','/F']);
        await new Promise(resolve=>killer.once('exit',resolve));
      }else child.kill();
      await new Promise(resolve=>child.exitCode!==null?resolve():child.once('exit',resolve));
    }
    fs.closeSync(logfile);
  }
}
main().catch(error=>{console.error(error);process.exitCode=1;});
