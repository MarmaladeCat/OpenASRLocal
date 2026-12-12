/* Shared real-browser regressions. Probe replies and rejected submissions below
 * are labelled HTTP fixtures; fixture weights/real worker are covered by caller. */
const assert = require('node:assert/strict');
const path = require('node:path');
module.exports = async ({admin,download,data,embedded}) => {
  const observations=[];
  for (const [name,page,view,prefix] of [
    ['standalone',download,download,''],
    ['embedded',admin,embedded,'/admin/downloads']
  ]) {
    await page.bringToFront();
    if (name==='embedded') {
      await page.locator('#tab-models').click();await page.locator('#downloadSettings').click();
    } else await view.locator('#defaults').click();
    await view.locator('#network').waitFor({state:'visible'});
    await view.locator('#connectionMode').selectOption('direct');
    // Exercise the actual authenticated backend before deterministic color/race fixtures.
    for(const group of ['pypi','hf']) {
      const response=page.waitForResponse(r=>r.url().endsWith(prefix+'/api/source-latency') && r.request().method()==='POST');
      await view.locator(`#${group}Picker summary`).click();
      let reply=await response;
      if(reply.status()===429)reply=await page.waitForResponse(r=>r.url().endsWith(prefix+'/api/source-latency')&&r.status()===200,{timeout:22000});
      assert.equal(reply.status(),200);
      const body=await reply.json();assert.equal(body.sources.length,group==='pypi'?7:3);
      observations.push({host:name,realBackendGroup:group,results:body.sources});
      await view.locator(`#${group}Picker summary`).click();
    }
    await view.locator('#connectionMode').selectOption('direct'); // Clear prior policy observations.
    const calls=[];
    let rtt=37, latency=180, status=200;
    await page.route(`**${prefix}/api/source-latency`,async route=>{
      const body=route.request().postDataJSON();calls.push({at:Date.now(),body});
      const value=rtt, code=status;
      await new Promise(resolve=>setTimeout(resolve,latency));
      await route.fulfill({status:code,headers:code===429?{'Retry-After':'1'}:{},json:{sources:body.group==='pypi'?
        [{id:'official',status:'reachable',rtt_ms:value},{id:'sdu',status:'unreachable',rtt_ms:null},
         {id:'tsinghua',rtt_ms:200},{id:'sjtu',rtt_ms:500},{id:'ustc',rtt_ms:900}]:
        [{id:'official',status:'unreachable',rtt_ms:null},{id:'hf-mirror',status:'reachable',rtt_ms:19}]}});
    });
    const row=(id,value)=>view.locator(`#${id}Options .source-option:has(input[value="${value}"])`);
    await view.locator('#pypiPicker summary').click();
    assert.equal(await row('mirror','official').locator('.source-rtt').textContent(),'');
    await view.locator('#mirrorOptions input[value=official]').focus();
    await row('mirror','official').filter({hasText:'37 ms'}).waitFor();
    assert(await view.locator('#mirrorOptions input[value=official]').evaluate(el=>el===el.ownerDocument.activeElement));
    assert.equal(await view.locator('#mirrorOptions input').count(),8);
    assert.deepEqual(await view.locator('#mirrorOptions input').evaluateAll(rows=>rows.map(row=>row.value)),
      await view.locator('#mirror option').evaluateAll(rows=>rows.map(row=>row.value)));
    assert.match(await row('mirror','sdu').textContent(),/Unreachable/);
    for(const [id,tone] of [['official','green'],['tsinghua','yellow'],['sjtu','orange'],['ustc','red'],['sdu','red'],['custom','neutral']])
      assert.equal(await row('mirror',id).locator('.source-rtt').getAttribute('data-tone'),tone);
    await page.waitForTimeout(5100);
    assert.equal(calls.length,1,'one batch per opening, no polling');
    assert(calls.every(call=>call.body.network.connection==='direct'));
    await page.keyboard.press('ArrowDown');
    assert.equal(await view.locator('#mirror').inputValue(),'tsinghua');
    await view.locator('#mirrorOptions input[value=sdu]').check();
    assert.equal(await view.locator('#indexUrl').inputValue(),'https://mirrors.sdu.edu.cn/pypi/simple');
    assert.notEqual(await view.locator('#pypiPicker').getAttribute('open'),null);
    await page.keyboard.press('Escape');
    assert(await view.locator('#pypiPicker summary').evaluate(el=>el===el.ownerDocument.activeElement));
    rtt=80;latency=350;
    await view.locator('#pypiPicker summary').click();
    assert.match(await row('mirror','official').textContent(),/37 ms/,'refresh retains old RTT');
    await row('mirror','official').filter({hasText:'80 ms'}).waitFor();
    assert.equal(await view.locator('#mirror').inputValue(),'sdu');
    await view.locator('#pypiPicker summary').click();
    status=429;
    const beforeBusy=calls.length;
    await view.locator('#pypiPicker summary').click();
    await page.waitForTimeout(450);
    assert.match(await row('mirror','official').textContent(),/80 ms/,'busy is not unreachable');
    const recovery=page.waitForResponse(r=>r.url().endsWith(prefix+'/api/source-latency')&&r.status()===200);
    status=200;await recovery;
    assert.equal(calls.length,beforeBusy+2,'deferred admission recovery');
    await page.waitForTimeout(1300);assert.equal(calls.length,beforeBusy+2,'no polling after success');
    await view.locator('#pypiPicker summary').click();status=200;
    await view.locator('#hfPicker summary').click();
    await row('hfSource','hf-mirror').filter({hasText:'19 ms'}).waitFor();
    await view.locator('#hfSourceOptions input[value=custom]').check();
    assert.equal(await view.locator('#hfEndpoint').isDisabled(),false);
    await page.keyboard.press('Escape');
    assert.equal(await view.locator('#hfPicker').getAttribute('open'),null);
    // Rapid close/reopen: the older request must not overwrite the newer one.
    rtt=9999;latency=700;
    await view.locator('#pypiPicker summary').click();
    await page.waitForTimeout(80);
    await view.locator('#pypiPicker summary').click();
    rtt=65;latency=100;
    await view.locator('#pypiPicker summary').click();
    await row('mirror','official').filter({hasText:'65 ms'}).waitFor();
    await page.waitForTimeout(800);
    assert.match(await row('mirror','official').textContent(),/65 ms/);
    await view.locator('#pypiPicker summary').click();
    rtt=9999;latency=500;
    await view.locator('#pypiPicker summary').click();await page.waitForTimeout(80);
    await view.locator('#connectionMode').selectOption('proxy');
    await view.locator('#proxy').fill('http://127.0.0.1:9');
    await page.waitForTimeout(600);
    assert.equal(await row('mirror','official').locator('.source-rtt').textContent(),'','old policy result discarded');
    await view.locator('#connectionMode').selectOption('direct');
    await view.locator('#pypiPicker summary').click();await page.waitForTimeout(80);
    if(name==='embedded')await page.locator('#home').click();else await view.locator('#home').click();
    await page.waitForTimeout(600);
    assert.equal(await view.locator('#pypiPicker').getAttribute('open'),null);
    assert.equal(await row('mirror','official').locator('.source-rtt').textContent(),'');
    const closed=calls.length;await page.waitForTimeout(5100);assert.equal(calls.length,closed);
    await page.unroute(`**${prefix}/api/source-latency`);
    observations.push({host:name,fixtureProbeCalls:calls.length,oneBatchPerOpen:true,close:true,escape:true,
      keyboardSelection:true,focusStable:true,retainedRtt:true,busyRetained:true,allFourColors:true,hidden:true,staleResponse:true});
  }
  // A real model-card selection must open the shared editable settings first.
  await admin.bringToFront();await admin.locator('#tab-models').click();
  await admin.locator('#modelSearch').fill('whisper_large_v3');
  await admin.locator('#modelList [data-model=whisper_large_v3]').click();
  let payload=null;
  await admin.route('**/admin/downloads/api/jobs',async route=>{
    if(route.request().method()!=='POST')return route.continue();
    payload=route.request().postDataJSON();
    await route.fulfill({status:400,json:{message:'Fixture: submission rejected; no transfer'}});
  });
  await admin.locator('#downloadSelected').click();
  await embedded.locator('#network').waitFor({state:'visible'});
  // The same section was visible in Defaults: wait for the new-draft transition,
  // not merely the previous form, before interacting with the wizard.
  await embedded.locator('#wizardNav').waitFor({state:'visible'});
  assert.equal(payload,null);
  await embedded.locator('#connectionMode').selectOption('direct');
  await embedded.locator('#pypiPicker summary').click();await embedded.locator('#mirrorOptions input[value=sdu]').check();
  await embedded.locator('#nextModels').click();await embedded.locator('#includeEnvironments').uncheck();
  await embedded.locator('#review').click();
  assert.match(await embedded.locator('#confirmationBody').innerText(),/mirrors.sdu.edu.cn/);
  assert.equal(payload,null);
  await admin.screenshot({path:path.join(data,'confirmation-before-submit.png'),fullPage:true});
  await embedded.locator('#confirmTask').click();
  await embedded.locator('#confirmation .operation-message').filter({hasText:'Fixture: submission rejected'}).waitFor();
  assert.deepEqual(payload.selection.models,['whisper_large_v3']);
  assert.equal(payload.network.connection,'direct');assert.equal(payload.auto_import,true);
  assert.equal(payload.network.index_url,'https://mirrors.sdu.edu.cn/pypi/simple');
  await admin.unroute('**/admin/downloads/api/jobs');
  await admin.locator('#home').focus();await admin.keyboard.press('Enter');
  assert(await admin.locator('#page-overview').isVisible());
  await download.bringToFront();await download.locator('#home').focus();await download.keyboard.press('Enter');
  assert(await download.locator('#orders').isVisible());
  observations.push({confirmation:'all model-card submissions review editable shared settings',keyboardHome:true});
  return observations;
};
