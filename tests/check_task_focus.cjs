/* Real Chromium timer/HTTP-response rerenders on both shared UI hosts.
 * Progress/state responses are controlled fixtures; this is not a transfer test. */
const assert = require('node:assert/strict');
const fs = require('node:fs');

module.exports = async function checkTaskFocus(page, frame, completed, output, embedded = false) {
  const prefix = embedded ? '/admin/downloads/api' : '/api';
  const id = completed.id, model = completed.plan.models[0].id;
  let state = 'running', present = true, received = 100;
  const observations = [];
  const jobsURL = '**' + prefix + '/jobs', actionURL = jobsURL + '/' + id + '/*';
  const jobsRoute = async route => {
    if (route.request().method() !== 'GET') return route.continue();
    received += 7;
    const job = {...completed, status:state, stage:state === 'ready' ? 'complete' : 'download',
      phase:'models', state:state === 'running' ? 'downloading' : state, received, total:100000,
      import_result:state === 'ready' ? completed.import_result : undefined,
      components:{['models:' + model]:{name:model, group:'models', state:'downloading', received, total:100000}}};
    await route.fulfill({json:{jobs:present ? [job] : []}});
  };
  const actionRoute = async route => {
    const operation = route.request().url().split('/').at(-1);
    state = {pause:'paused', resume:'running', stop:'stopped', retry:'running'}[operation] || state;
    if (operation === 'delete') present = false;
    await route.fulfill({json:{}});
  };
  const control = (operation, root = '#jobBody') => operation.startsWith('stage-')
    ? frame.locator(`${root} .stage-track button`).nth(Number(operation.slice(6)))
    : frame.locator(`${root} [data-control="${operation}-${id}"]`);
  const observation = async label => {
    const result = await frame.evaluate(() => {
      const active = document.activeElement;
      return {tag:active.tagName, control:active.dataset.control, id:active.id,
        inDetail:!!active.closest('#jobBody'), inList:!!active.closest('#jobs'),
        visible:!!active.getClientRects().length, documentFocused:document.hasFocus(),
        progress:document.querySelector('#jobBody .component progress')?.value};
    });
    observations.push({label, ...result});
    return result;
  };
  const nextRender = async () => {
    await frame.evaluate(() => {
      window.focusProbeNode = document.querySelector('#jobBody .stage-track button');
    });
    await frame.waitForFunction(() => !window.focusProbeNode.isConnected);
  };
  const expectFocus = async (label, operation, inDetail = true) => {
    const result = await observation(label);
    assert.equal(result.control, operation + '-' + id, label);
    assert.equal(result.inDetail, inDetail, label);
    assert.equal(result.visible, true, label);
    assert.equal(result.documentFocused, true, label);
    return result;
  };
  try {
    await page.route(jobsURL, jobsRoute); await page.route(actionURL, actionRoute);
    await frame.evaluate(id => openView('task', id, 2), id);
    await control('pause').waitFor();
    assert.equal(await frame.locator('.export-location').count(), 0, 'in-progress retry cannot display a previous result');
    // A hidden list contains the exact same action identity as the visible detail.
    assert.equal(await control('pause', '#jobs').count(), 1);
    assert.equal(await control('pause', '#jobs').isVisible(), false);
    await control('stage-2').focus();
    const before = await observation('stage-before-progress');
    await nextRender();
    const after = await expectFocus('stage-after-progress', 'stage-2');
    assert(after.progress > before.progress, 'must exercise changed progress, not the signature no-op');
    await control('stage-1').click();
    await expectFocus('stage-click-rebuild', 'stage-1');
    await nextRender(); await expectFocus('verification-stage-after-progress', 'stage-1');
    await control('stage-2').click();
    await control('pause').focus();
    await nextRender(); await expectFocus('pause-after-progress-with-hidden-duplicate', 'pause');
    // Actual UI requests drive changed responses, not direct renderer calls.
    await control('pause').press('Enter');
    await control('resume').waitFor();
    await expectFocus('pause-to-resume', 'resume');
    await nextRender(); await expectFocus('resume-after-progress', 'resume');
    await control('resume').press('Enter');
    await control('pause').waitFor(); await expectFocus('resume-to-pause', 'pause');
    await control('stop').press('Enter');
    await control('retry').waitFor(); await expectFocus('stop-to-retry', 'retry');
    assert.equal(await frame.locator('.export-location').count(), 0, 'stopped tasks have no export');
    await control('retry').press('Enter');
    await control('pause').waitFor(); await expectFocus('retry-to-pause', 'pause');
    state = 'ready';
    await nextRender(); await expectFocus('removed-action-to-selected-stage', 'stage-2');
    // The list uses its own context even while a duplicate detail remains mounted.
    state = 'running'; await nextRender();
    await frame.locator('#backJobs').click();
    await control('pause', '#jobs').focus();
    await nextRender(); await expectFocus('list-pause-after-progress', 'pause', false);
    await control('stage-2', '#jobs').click();
    await expectFocus('list-stage-opens-visible-detail', 'stage-2');
    // Polling must leave an editor outside the task renderer alone.
    await frame.locator('#defaults').click(); await frame.locator('#network').waitFor({state:'visible'});
    await frame.locator('#targetDirectory').focus();
    assert.equal((await observation('settings-editor-before-progress')).id, 'targetDirectory');
    const draft = await frame.locator('#targetDirectory').inputValue();
    await nextRender();
    assert.equal((await observation('settings-editor-after-progress')).id, 'targetDirectory');
    assert.equal(await frame.locator('#targetDirectory').inputValue(), draft);
    await frame.evaluate(id => openView('task', id, 2), id);
    await control('pause').focus();
    if (embedded) {
      // iframe activeElement can remember a task button while its parent owns focus.
      await page.locator('#locale').focus();
      await nextRender();
      assert.equal(await page.evaluate(() => document.activeElement.id), 'locale');
      await observation('parent-control-not-stolen');
      await page.locator('#tab-models').click();
      await page.locator('#modelSearch').fill('focus regression draft');
      await frame.evaluate(() => { window.hiddenProbeNode=document.querySelector('#jobBody .stage-track button'); });
      await page.waitForTimeout(2200); // Two downloader intervals: the hidden frame must suspend polling.
      assert.equal(await frame.evaluate(() => window.hiddenProbeNode.isConnected),true);
      assert.equal(await page.evaluate(() => document.activeElement.id), 'modelSearch');
      assert.equal(await page.locator('#modelSearch').inputValue(), 'focus regression draft');
      await observation('hidden-frame-parent-editor-not-stolen');
      await page.locator('#modelSearch').fill('');
      await page.locator('#tab-downloads').click();
      await control('pause').focus();
    }
    present = false;
    // A refresh started when the frame became visible may still contain the
    // task. Assert focus only after the deletion response has actually rendered.
    await frame.waitForFunction(() => !document.querySelector('#jobBody').dataset.job);
    assert.equal((await observation('deleted-task-to-back')).id, 'backJobs');
  } finally {
    await page.unroute(jobsURL, jobsRoute); await page.unroute(actionURL, actionRoute);
    await frame.evaluate(() => refresh());
    fs.writeFileSync(output, JSON.stringify({host:embedded ? 'embedded' : 'standalone',
      scope:'controlled progress responses, actual HTTP polling and Chromium focus', observations}, null, 2));
  }
};
