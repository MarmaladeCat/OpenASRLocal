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
  const env={...process.env,PYTHONPATH:[path.join(root,'src'),path.join(root,'tests')].join(path.delimiter)};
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
    await page.locator('#products .card').first().waitFor();
    assert.equal(page.url(),address+'/');
    await page.locator('#locale').selectOption('en');
    for(const model of ['funasr_sensevoice_small','funasr_paraformer_zh'])
      await page.locator(`[data-model="${model}"] button`).click();
    await page.locator('#review').click();
    await page.locator('#plan').waitFor({state:'visible'});
    assert.match(await page.locator('#planBody').textContent(),/2 models · 1 isolated environments/);
    await page.locator('#locale').selectOption('zh');
    assert.equal(await page.locator('#cartCount').textContent(),'2');
    await page.locator('#locale').selectOption('en');
    await page.screenshot({path:path.join(data,'cart-desktop.png'),fullPage:true});
    await page.setViewportSize({width:360,height:800});
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),true);
    await page.screenshot({path:path.join(data,'cart-mobile.png'),fullPage:true});
    await page.setViewportSize({width:1280,height:900});
    for(const model of ['funasr_sensevoice_small','funasr_paraformer_zh'])
      await page.locator(`[data-model="${model}"] button`).click();
    await page.locator('[data-model="whisper_small"] button').click();
    await page.locator('#includeEnvironments').uncheck();
    await page.locator('#sound').click();
    await page.waitForFunction(()=>window.beepCount===1);
    await page.locator('#review').click();
    await page.locator('#plan').waitFor({state:'visible'});
    await page.locator('#submit').click();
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
    await page.reload();
    await page.locator('[data-tab="orders"]').click();
    await page.locator('.job[data-status="ready"]').waitFor();
    assert.equal(await page.evaluate(()=>window.beepCount),0);
    await page.screenshot({path:path.join(data,'completed.png'),fullPage:true});
    page.on('dialog',dialog=>dialog.accept());
    await page.locator('#quit').click();
    await page.waitForFunction(()=>document.querySelector('#notice').textContent.includes('closed'));
    const [code]=await exited;
    assert.equal(code,0,errorsText);
    await assert.rejects(fetch(address+'/api/jobs'));
    assert.deepEqual(errors,[]);
    fs.writeFileSync(path.join(data,'report.json'),JSON.stringify({passed:true,checks:['key redirect','cart grouping','bilingual selection','mobile layout','audio oscillator on completion','real worker export','LocalASR import','reload','explicit shutdown']},null,2));
    console.log('Downloader browser acceptance passed: '+data);
  }finally{
    if(browser)await browser.close();
    if(child.exitCode===null)child.kill('SIGTERM');
  }
}
main().catch(error=>{console.error(error);process.exitCode=1;});
