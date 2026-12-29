/* Real HTTP/Chromium/child-worker journey. Fixture weights are not inference acceptance. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {spawn, spawnSync} = require('node:child_process');
const root = path.resolve(__dirname, '..');
process.env.PLAYWRIGHT_BROWSERS_PATH = path.join(root, '.cache/test-lab/browsers');
const {chromium} = require(path.join(root, '.cache/test-lab/ui/node_modules/playwright'));
async function main() {
  const data = fs.mkdtempSync(path.join(root, 'test-results/downloader-browser-'));
  const env = {...process.env, PYTHONPATH:[path.join(root,'src'),path.join(root,'tests')].join(path.delimiter),
    OPENLOCALASR_WHEELHOUSE:path.join(data,'no-wheels')};
  const fixture = spawnSync(process.argv[2], ['-c',
    'import sys; from pathlib import Path; from test_offline_bundles import fixture_model; fixture_model(Path(sys.argv[1]))',
    path.join(data,'models')], {cwd:root,env,encoding:'utf8'});
  assert.equal(fixture.status, 0, fixture.stderr);
  const child = spawn(process.argv[2], ['scripts/downloader.py','--port','0','--work-dir',data],
    {cwd:root,env,stdio:['ignore','pipe','pipe']});
  let output = '', stderr = '', browser;
  child.stdout.on('data', chunk => output += chunk);
  child.stderr.on('data', chunk => stderr += chunk);
  try {
    let url;
    for (let n=0; !url; n++) {
      url = output.match(/http:\/\/[^\s]+\/\?key=[^\s]+/)?.[0];
      if (url) break;
      if (n>100 || child.exitCode !== null) throw Error('Startup failed: ' + stderr);
      await new Promise(resolve => setTimeout(resolve,100));
    }
    const origin = new URL(url).origin;
    assert.equal((await fetch(origin + '/')).status,401);
    browser = await chromium.launch({headless:false,channel:'chromium'});
    const context = await browser.newContext({viewport:{width:1280,height:900}});
    const page = await context.newPage(), errors = [];
    page.on('pageerror', error => errors.push(error.message));
    await page.addInitScript(() => {
      window.beepCount = 0;
      const original = OscillatorNode.prototype.start;
      OscillatorNode.prototype.start = function(...args) { window.beepCount++; return original.apply(this,args); };
    });
    await page.goto(url);
    await page.locator('#orders').waitFor();
    await require('./themes.cjs')(page);
    await page.locator('#locale').selectOption('en');
    assert.equal(await page.locator('#network').isVisible(),false);
    await page.locator('#defaults').click();
    await page.locator('#targetPlatform').selectOption('windows-amd64');
    await page.locator('#saveSettings').click();
    await page.locator('#network .operation-message').filter({hasText:'Saved and applied'}).waitFor();
    await page.locator('[data-tab="orders"]').click();
    await page.locator('#newTask').click();
    await page.locator('#backend').waitFor();
    assert.equal(await page.locator('#backend').inputValue(),'cuda');
    assert.equal(await page.locator('#targetPlatform').inputValue(),'windows-amd64');
    assert.match(await page.locator('#selectedTarget').textContent(), /Windows x64/);
    await page.locator('#targetPlatform').selectOption('linux-amd64');
    assert.match(await page.locator('#selectedTarget').textContent(), /Linux x64/);
    await page.locator('#torchSource').selectOption('cpu');
    assert.equal(await page.locator('#backend').inputValue(),'cpu');
    await page.locator('#backend').selectOption('cuda');
    assert.equal(await page.locator('#torchSource').inputValue(),'auto');
    const exportDirectory = path.join(data,'chosen export 中文');
    await page.locator('#targetDirectory').fill(exportDirectory);
    await page.locator('#nextModels').click();
    await page.locator('#search').fill('Quantized');
    assert.match(await page.locator('#products').innerText(), /WeNet WenetSpeech · Quantized/);
    await page.locator('#search').fill('Qwen3-ASR 0.6B');
    assert.deepEqual(await page.locator('#products .card').evaluateAll(cards=>cards.map(c=>c.dataset.model)),['qwen3_asr_06b']);
    await page.screenshot({path:path.join(data,'qwen-cuda.png'),fullPage:true});
    await page.locator('#search').fill('');
    await page.locator('#backend').selectOption('cpu');
    await page.locator('#category').selectOption('realtime');
    assert.ok(await page.locator('#products .card').count()>0);
    assert.equal(await page.locator('#products .card:not([data-category="realtime"])').count(),0);
    await page.locator('#category').selectOption('all');
    for (const model of ['whisper_small','funasr_sensevoice_small']) {
      await page.locator(`#products [data-model="${model}"]`).focus();
      await page.keyboard.press('Enter');
      assert.equal(await page.evaluate(()=>document.activeElement.dataset.model),model);
    }
    assert.equal(await page.locator('#products .selected').count(),2);
    assert.doesNotMatch(await page.locator('#products').innerText(), /\p{Script=Han}/u);
    await page.locator('#locale').selectOption('zh');
    assert.match(await page.locator('#products').innerText(), /WeNet WenetSpeech · 量化/);
    assert.equal(await page.locator('#cartCount').textContent(),'2');
    assert.equal(await page.locator('#backend').inputValue(),'cpu');
    await page.locator('#locale').selectOption('en');
    await page.locator('[data-model="funasr_sensevoice_small"]').click();
    await page.locator('#includeEnvironments').uncheck();
    await page.screenshot({path:path.join(data,'model-selection.png'),fullPage:true});
    await page.locator('#review').click();
    assert.match(await page.locator('#confirmationBody').textContent(),/Whisper/);
    assert.equal(await page.locator('#orders').isVisible(),false);
    await page.locator('#confirmTask').click();
    await page.locator('#orders').waitFor();
    await page.locator('.job[data-status="ready"]').waitFor({timeout:30000});
    await page.screenshot({path:path.join(data,'task-list.png'),fullPage:true});
    const jobs = await page.evaluate(() => fetch('/api/jobs').then(r=>r.json()));
    assert.equal(jobs.jobs.length,1);
    const job = jobs.jobs[0];
    assert.equal(job.plan.models[0].device,'cpu');
    assert.equal(job.export_directory,exportDirectory);
    assert.equal(job.result.filename,job.id+'.tar.bz2');
    assert.ok(fs.existsSync(path.join(exportDirectory,job.result.filename)));
    assert.equal(job.export_path,path.join(exportDirectory,job.result.filename));
    assert.equal(await page.locator('.job .export-location code').textContent(),job.export_path);
    await context.grantPermissions(['clipboard-read','clipboard-write'],{origin});
    await page.locator('.job [data-control^="copyPath-"]').click();
    await page.locator('.job .export-location [role=status]').filter({hasText:'Copied'}).waitFor();
    assert.equal(await page.evaluate(()=>navigator.clipboard.readText()),job.export_path);
    const before = await page.evaluate(() => window.beepCount);
    assert.ok(before > 0, 'task state transition schedules a notification');
    await page.waitForTimeout(2200);
    assert.equal(await page.evaluate(() => window.beepCount),before,'progress polling must not beep repeatedly');
    await require('./check_notification_sound.cjs')(page,job,path.join(data,'notification-sound.json'));
    await page.locator('.job-select').click();
    assert.equal(await page.locator('#jobBody h2').textContent(),job.id);
    assert.equal(await page.locator('#jobBody .export-location code').textContent(),job.export_path);
    await page.evaluate(()=>Object.defineProperty(navigator,'clipboard',{value:undefined,configurable:true}));
    await page.locator('#jobBody [data-control^="copyDirectory-"]').click();
    await page.evaluate(()=>delete navigator.clipboard);
    assert.equal(await page.evaluate(()=>navigator.clipboard.readText()),exportDirectory);
    assert.equal(await page.locator('#jobBody .stage-track .done').count(),4);
    for (const stage of ['Details','Verify inventory','Download resources','Complete export']) {
      await page.locator('#jobBody .stage-track button').filter({hasText:stage}).click();
      if (stage === 'Verify inventory') assert.ok(await page.locator('#jobBody .verification-table tbody tr').count()>0);
      if (stage === 'Download resources') assert.ok(await page.locator('#jobBody .component').count()>0);
    }
    await require('./check_task_focus.cjs')(page, page.mainFrame(), job, path.join(data,'task-focus.json'));
    for (const locale of ['zh','en']) {
      await page.locator('#locale').selectOption(locale);
      for (const mode of ['light','dark']) {
        await page.locator('#colorMode').selectOption(mode);
        for (const width of [1280,360]) {
          await page.setViewportSize({width,height:900});
          assert.equal(await page.evaluate(() => document.documentElement.scrollWidth<=innerWidth),true);
          await page.screenshot({path:path.join(data,`task-${locale}-${mode}-${width}.png`),fullPage:true});
        }
      }
    }
    const imported = spawnSync(process.argv[2],['-c',
      'import sys; from pathlib import Path; from openlocalasr.storage.offline_bundle import BundleStore; from openlocalasr.storage.model_catalog import ModelDownloads; root=Path(sys.argv[2]); result=BundleStore(root/"bundles",ModelDownloads(root/"models")).import_bundle(sys.argv[1]); assert result["models"][0]["status"]=="imported"',
      path.join(exportDirectory,job.result.filename),path.join(data,'imported')],{cwd:root,env,encoding:'utf8'});
    assert.equal(imported.status,0,imported.stderr);
    await page.reload();
    await page.locator('.job[data-status="ready"]').waitFor();
    assert.equal(await page.locator('.job .export-location code').textContent(),job.export_path);
    assert.equal(await page.evaluate(() => window.beepCount),0);
    assert.equal(await page.locator('html').getAttribute('data-mode'),'dark');
    const moved = job.export_path + '.moved';
    fs.renameSync(job.export_path,moved);
    try {
      await page.locator('.job .export-location').waitFor({state:'detached'});
      assert.equal(await page.locator('.job a[download]').count(),0);
      assert.doesNotMatch(await page.locator('.job .progress-summary').innerText(), /package is ready|导入包已准备好/);
    } finally { fs.renameSync(moved,job.export_path); }
    await page.locator('.job .export-location').waitFor();
    await page.locator('.job [data-control^="delete-"]').click();
    await page.waitForFunction(() => !document.querySelector('.job'));
    assert.ok(fs.existsSync(path.join(exportDirectory,job.result.filename)));
    assert.ok(fs.existsSync(path.join(data,'models/whisper_small/model.bin')));
    assert.deepEqual(errors,[]);
    page.on('dialog', dialog => dialog.accept());
    await page.locator('#quit').click();
    await page.waitForFunction(() => /Downloader closed/.test(document.querySelector('#connectionMessage').textContent));
    await new Promise(resolve => child.exitCode!==null ? resolve() : child.once('exit',resolve));
    assert.equal(child.exitCode,0,stderr);
    fs.writeFileSync(path.join(data,'report.json'),JSON.stringify({passed:true,
      checks:['default task list','saved defaults and independent task export directory','three-step wizard',
        'compact multiselect cards','realtime filter','bilingual light/dark responsive UI',
        'real child automatic tar.bz2 export','four clickable stages','no repeated progress beep',
        'fixture LocalASR import','reload','delete preserves export/shared model','shutdown'],
      archive:path.join(exportDirectory,job.result.filename)},null,2));
    console.log('Downloader browser acceptance passed: '+data);
  } finally {
    if (browser) await browser.close();
    if (child.exitCode===null) child.kill('SIGTERM');
  }
}
main().catch(error => { console.error(error); process.exitCode=1; });
