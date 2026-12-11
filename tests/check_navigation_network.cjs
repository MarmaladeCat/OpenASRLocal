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
    const calls=[];
    await page.route(`**${prefix}/api/source-latency`,async route=>{
      const body=route.request().postDataJSON();calls.push({at:Date.now(),body});
      await new Promise(resolve=>setTimeout(resolve,180));
      await route.fulfill({json:{sources:body.group==='pypi'?
        [{id:'official',status:'reachable',rtt_ms:37},{id:'sdu',status:'unreachable',rtt_ms:null}]:
        [{id:'official',status:'unreachable',rtt_ms:null},{id:'hf-mirror',status:'reachable',rtt_ms:19}]}});
    });
    await view.locator('#pypiPicker summary').click();
    await view.locator('#mirror option[value=official]').filter({hasText:'37 ms'}).waitFor({state:'attached'});
    assert.equal(await view.locator('#mirror option').count(),8);
    assert.match(await view.locator('#mirror option[value=sdu]').textContent(),/Unreachable/);
    await page.waitForTimeout(5100);
    assert.equal(calls.length,2);
    assert(calls[1].at-calls[0].at>=4800);
    assert(calls.every(call=>call.body.network.connection==='direct'));
    await view.locator('#mirror').selectOption('sdu');
    assert.equal(await view.locator('#indexUrl').inputValue(),'https://mirrors.sdu.edu.cn/pypi/simple');
    assert.equal(await view.locator('#pypiPicker').getAttribute('open'),null);
    await page.waitForTimeout(5200);assert.equal(calls.length,2,'closing stops probes');
    await view.locator('#hfPicker summary').click();
    await view.locator('#hfSource option[value=hf-mirror]').filter({hasText:'19 ms'}).waitFor({state:'attached'});
    await page.keyboard.press('Escape');
    assert.equal(await view.locator('#hfPicker').getAttribute('open'),null);
    // Cancel an old response by changing view, then verify no stale rewrite.
    await view.locator('#pypiPicker summary').click();
    await view.locator('#mirror option[value=official]').filter({hasText:'Measuring'}).waitFor({state:'attached'});
    const pendingText=await view.locator('#mirror option[value=official]').textContent();
    if(name==='embedded')await page.locator('#home').click();else await view.locator('#home').click();
    await page.waitForTimeout(300);
    assert.equal(await view.locator('#pypiPicker').getAttribute('open'),null);
    // The parent translates on navigation, resetting labels; neither host may apply the late result.
    const afterClose=await view.locator('#mirror option[value=official]').textContent();
    assert(!afterClose.includes('37 ms'),`${name}: stale response rewrote ${pendingText}`);
    const closed=calls.length;await page.waitForTimeout(5100);assert.equal(calls.length,closed);
    await page.unroute(`**${prefix}/api/source-latency`);
    observations.push({host:name,fixtureProbeCalls:calls.length,interval:true,close:true,escape:true,hidden:true,staleResponse:true});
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
  assert.equal(payload,null);
  await embedded.locator('#connectionMode').selectOption('direct');
  await embedded.locator('#pypiPicker summary').click();await embedded.locator('#mirror').selectOption('sdu');
  await embedded.locator('#nextModels').click();await embedded.locator('#includeEnvironments').uncheck();
  await embedded.locator('#review').click();
  assert.match(await embedded.locator('#confirmationBody').innerText(),/mirrors.sdu.edu.cn/);
  assert.equal(payload,null);
  await admin.screenshot({path:path.join(data,'confirmation-before-submit.png'),fullPage:true});
  await embedded.locator('#confirmTask').click();
  await embedded.locator('#notice').filter({hasText:'Fixture: submission rejected'}).waitFor();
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
