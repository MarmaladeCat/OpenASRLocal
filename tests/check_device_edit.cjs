/* Actual admin DOM/controller with discovered-GPU/config fixtures. No GPU inference. */
const assert = require('node:assert/strict');
module.exports = async function checkDeviceEdit(page) {
  const gpuA = {index:0, uuid:'GPU-review-fixture', name:'Fixture A', memory_mib:8192};
  const gpuB = {index:1, uuid:'GPU-other-fixture', name:'Fixture B', memory_mib:8192};
  let gpus = [gpuA, gpuB];
  const bindings = ['cpu', 'cuda:0', 'cuda:GPU-review-fixture', 'cuda:GPU-absent', 'cuda:9'];
  const profiles = bindings.map((device, index) => ({
    name:'device-edit-' + index, model:'qwen3_asr_06b', devices:[device], runtime:'auto',
    compute_type:'default', threads:1, queue_size:1, queue_timeout:3, load_timeout:60,
    language:null, hotwords:[], offline:true, auto_download:false
  }));
  const requests = [], results = [];
  const deviceRoute = async route => {
    const response = await route.fetch(), data = await response.json();
    await route.fulfill({json:{...data, gpus}});
  };
  const configRoute = async route => {
    const response = await route.fetch(), data = await response.json();
    await route.fulfill({json:{...data, deployments:[...data.deployments, ...profiles]}});
  };
  const submitRoute = async route => {
    requests.push(route.request().postDataJSON());
    await route.fulfill({json:{}}); // Never activate a fixture GPU on the service.
  };
  await page.route('**/v1/devices', deviceRoute);
  await page.route('**/v1/config', configRoute);
  await page.route('**/v1/deployments', submitRoute);
  const refresh = () => page.evaluate(async () => { await refresh(); });
  const state = () => page.evaluate(() => ({
    value:document.querySelector('#deviceChoice').value,
    devices:selectedDevices(),
    valid:document.querySelector('#deviceChoice').checkValidity(),
    advanced:document.querySelector('#multiDevice').checked,
    label:document.querySelector('#deviceChoice').selectedOptions[0]?.textContent,
    backend:selectedBackend()
  }));
  const expect = async (binding, valid) => {
    const actual = await state();
    assert.equal(actual.value, binding);
    assert.deepEqual(actual.devices, [binding]);
    assert.equal(actual.valid, valid);
    assert.equal(actual.advanced, false);
    assert.equal(actual.backend, binding === 'cpu' ? 'cpu' : 'cuda');
    return actual;
  };
  const save = async binding => {
    assert.deepEqual(await page.locator('#deploymentForm :invalid').evaluateAll(items => items.map(item => [item.id, item.validationMessage])), []);
    const response = page.waitForResponse(r => r.url().endsWith('/v1/deployments') && r.request().method() === 'POST');
    await page.locator('#deploymentForm button.primary').click();
    await response;
    assert.deepEqual(requests.at(-1).devices, [binding]);
    await page.waitForFunction(() => !document.querySelector('#deploymentForm button.primary').disabled);
  };
  try {
    await refresh();
    await page.locator('#tab-deployments').click();
    for (const language of ['en', 'zh']) {
      await page.locator('#locale').selectOption(language);
      for (const [index, binding] of bindings.entries()) {
        const card = page.locator('#deploymentList .card').filter({has:page.locator('h3', {hasText:'device-edit-' + index})});
        await card.getByRole('button', {name:language === 'en' ? 'Edit' : '编辑', exact:true}).click();
        const available = index < 3;
        await expect(binding, available);
        await refresh();
        const actual = await expect(binding, available);
        if (available) await save(binding);
        else {
          assert.match(actual.label, language === 'en' ? /not discovered/ : /未探测到设备/);
          assert.equal(await page.locator('#runtimeInstall').isDisabled(), true);
          const count = requests.length;
          await page.locator('#deploymentForm button.primary').click();
          assert.equal(await page.locator('#deploymentForm').evaluate(form => form.checkValidity()), false);
          assert.equal(requests.length, count);
        }
        results.push({language, ...actual});
      }
    }
    await page.locator('#locale').selectOption('en');
    await page.locator('#deploymentList .card').filter({has:page.locator('h3', {hasText:'device-edit-2'})})
      .getByRole('button', {name:'Edit', exact:true}).click();
    // Reordering changes the label/index only. Saving must still bind UUID A.
    gpus = [{...gpuA, index:1}, {...gpuB, index:0}];
    await refresh();
    assert.match((await expect('cuda:GPU-review-fixture', true)).label, /CUDA:1/);
    await save('cuda:GPU-review-fixture');
    // Another GPU at the original index cannot stand in for missing UUID A.
    gpus = [{...gpuB, index:0}];
    await refresh();
    results.push({case:'missing-after-reorder', ...await expect('cuda:GPU-review-fixture', false)});
    gpus = [{...gpuA, index:3}];
    await refresh();
    await expect('cuda:GPU-review-fixture', true);
    await save('cuda:GPU-review-fixture');
    await page.locator('#deviceChoice').selectOption('cuda:3');
    await expect('cuda:3', true);
    gpus = [];
    await refresh();
    await expect('cuda:3', false);
    // Explicit replacement is permitted; new profiles still default to one CPU.
    await page.locator('#deviceChoice').selectOption('cpu');
    await expect('cpu', true);
    await save('cpu');
    await page.evaluate(() => newProfile('qwen3_asr_06b'));
    await expect('cpu', true);
    return {scope:'actual UI, simulated GPU discovery/configuration, intercepted saves; no GPU inference',
      results, submittedDevices:requests.map(request => request.devices)};
  } finally {
    await page.unroute('**/v1/devices', deviceRoute);
    await page.unroute('**/v1/config', configRoute);
    await page.unroute('**/v1/deployments', submitRoute);
    await refresh();
    await page.evaluate(() => { newProfile(); page('overview'); });
  }
};
