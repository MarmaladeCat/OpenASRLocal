/* Real admin controls, simulated hardware/configuration. Never run a GPU worker. */
const assert = require('node:assert/strict');
const path = require('node:path');
module.exports = async function checkDeviceEdit(page, data) {
  const gpuA = {index:0, uuid:'GPU-review-fixture', name:'Fixture A', memory_mib:8192};
  const gpuB = {index:1, uuid:'GPU-other-fixture', name:gpuA.name, memory_mib:8192};
  let gpus = [gpuB, gpuA], profiles = [];
  const bindings = ['cpu', 'cuda:0', 'cuda:GPU-review-fixture', 'cuda:GPU-absent', 'cuda:9',
    'cuda:1,cuda:0', 'cpu,cpu'];
  const requests = [], results = [];
  const model = 'qwen3_asr_06b', other = 'funasr_sensevoice_small';
  const card = (id, name = '') => page.locator(`#deploymentList [data-model="${id}"][data-profile="${name}"]`);
  const devices = form => form.locator('[name=devices]');
  const device = (form, value) => form.locator(`.device-options input[value="${value}"]`);
  const save = async (form, expected) => {
    const count = requests.length;
    await form.locator('.primary').click();
    await page.waitForFunction(() => !document.querySelector('.deployment[aria-busy=true]'));
    assert.equal(requests.length, count + 1);
    assert.deepEqual(requests.at(-1).devices, expected);
    assert.equal(requests.at(-1).model, await form.getAttribute('data-model'));
  };
  const routes = {
    devices:async current => ({...current, gpus}),
    config:async current => ({...current, deployments:profiles}),
    models:async current => ({...current, models:current.models.map(item => ({
      ...item, installed:[model, other, 'zipformer_zh_en', 'whisper_small'].includes(item.name)
    })), deployments:profiles.filter(item => item.devices.length > 1).map(item => ({...item, waiting:0,
      status:'ready', replicas:item.devices.map(device => ({device, sessions:0, status:'ready'}))}))})
  };
  const handlers = new Map();
  for (const [key, transform] of Object.entries(routes)) {
    handlers.set(key, async route => route.fulfill({json:await transform(await (await route.fetch()).json())}));
  }
  handlers.set('deployments', async route => {
    requests.push(route.request().postDataJSON());
    await route.fulfill({json:{}});
  });
  const refresh = () => page.evaluate(async () => { await refresh(); });
  try {
    await page.waitForFunction(() => pageConnection.ready && !document.querySelector('#workspace').inert);
    await page.evaluate(() => pageConnection.setVisible(false));
    await page.waitForFunction(() => !pendingRefresh);
    for (const [key, handler] of handlers) await page.route('**/v1/' + key, handler);
    // Force fresh cards so a draft created with the real host inventory isn't reused.
    await page.evaluate(() => {
      snapshot[0].models.forEach(item => item.installed = false);
      renderDeployments();
    });
    await refresh();
    await page.locator('#tab-deployments').click();
    const first = card(model), second = card(other);
    assert.equal(await devices(first).inputValue(), 'cuda:0');
    assert.equal(await devices(second).inputValue(), 'cuda:0');
    assert.equal(await devices(card('zipformer_zh_en')).inputValue(),'cpu');
    assert.equal(await card('zipformer_zh_en').locator('.device-options input').count(),1);
    await device(first, 'cuda:1').focus();
    await page.keyboard.press('Space');
    await refresh();
    assert(await device(first, 'cuda:1').evaluate(el => document.activeElement === el));
    assert.equal(await devices(first).inputValue(), 'cuda:0,cuda:1');
    await device(second, 'cpu').check();
    await first.locator('.advanced > summary').click();
    await first.locator('[name=threads]').fill('7');
    await first.locator('[name=hotwords]').fill('Fixture');
    await page.locator('#locale').selectOption('zh');
    await refresh();
    assert(await first.locator('.advanced').evaluate(el => el.open));
    assert.equal(await devices(second).inputValue(), 'cpu');
    assert.equal(await second.locator('[name=threads]').inputValue(), '4');
    await first.locator('.advanced > summary').click();
    await page.evaluate(() => { document.querySelector('main').scrollTop = 0; });
    await page.screenshot({path:path.join(data,'deployment-gpu-fixture.png')});
    await page.setViewportSize({width:360,height:800});
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    await first.evaluate(el=>el.scrollIntoView({block:'center'}));
    await page.screenshot({path:path.join(data,'deployment-gpu-fixture-mobile.png')});
    await page.setViewportSize({width:1280,height:900});
    await save(first, ['cuda:0','cuda:1']);
    assert.equal(requests.at(-1).threads, 7);
    assert.deepEqual(requests.at(-1).hotwords, ['Fixture']);
    await save(second, ['cpu']);
    assert.deepEqual(requests.at(-1).hotwords, []);
    profiles = bindings.map((binding, index) => ({
      name:'device-edit-' + index, model, devices:binding.split(','), runtime:'auto',
      compute_type:'default', threads:1, queue_size:1, queue_timeout:3, load_timeout:60,
      language:null, hotwords:[], offline:true, auto_download:false
    }));
    await refresh();
    const saved = index => card(model, 'device-edit-' + index);
    for (const language of ['en', 'zh']) {
      await page.locator('#locale').selectOption(language);
      for (const [index, value] of bindings.entries()) {
        const form = saved(index), valid = ![3,4].includes(index);
        assert.equal(await devices(form).inputValue(), value);
        assert.equal(await devices(form).evaluate(el => el.checkValidity()), valid);
        if (valid) await save(form, value.split(','));
        else {
          assert.match(await form.locator('.device-error').textContent(), language === 'en' ? /not discovered/ : /未探测到设备/);
          assert(await form.locator('[data-action=install]').isDisabled());
          assert(await form.locator('.primary').isDisabled());
        }
        results.push({language,value,valid});
      }
    }
    assert.deepEqual(await saved(5).locator('.live .badge').allTextContents(), ['cuda:1 · 就绪','cuda:0 · 就绪']);
    const pinned = saved(2);
    // Identical labels can survive a poll that swaps both UUIDs.
    await pinned.locator('.advanced > summary').click();
    await pinned.locator('[name=threads]').fill('8');
    await device(pinned, 'cuda:1').focus();
    gpus = [{...gpuA,index:1},{...gpuB,index:0}]; await refresh();
    assert(await device(pinned, 'cuda:1').isChecked());
    assert(!await device(pinned, 'cuda:0').isChecked());
    assert(await device(pinned, 'cuda:1').evaluate(el => document.activeElement === el));
    assert.equal(await devices(pinned).inputValue(),bindings[2]);
    await page.keyboard.press('Space');
    assert.equal(await devices(pinned).inputValue(),'');
    assert(await pinned.locator('.primary').isDisabled());
    await pinned.locator('[data-action=reset]').click();
    await pinned.locator('[name=threads]').fill('8');
    await device(pinned, 'cuda:0').check();
    await refresh();
    assert.equal(await devices(pinned).inputValue(),bindings[2] + ',cuda:0');
    assert.equal(await pinned.locator('.device-options :checked').count(),2);
    await save(pinned, [bindings[2], 'cuda:0']);
    assert.equal(requests.at(-1).threads,8);
    results.push({identicalGpuReorder:true, focus:true, deselected:true, submitted:requests.at(-1).devices});
    await device(pinned, 'cuda:0').uncheck();
    await save(pinned, [bindings[2]]);
    await pinned.locator('.advanced > summary').click();
    gpus = [{...gpuB,index:0}]; await refresh();
    assert(await pinned.locator('.primary').isDisabled());
    gpus = [{...gpuA,index:3}]; await refresh();
    await save(pinned, ['cuda:GPU-review-fixture']);
    gpus = []; await refresh();
    assert(await pinned.locator('.primary').isDisabled());
    await device(pinned, 'cpu').check();
    await save(pinned, ['cpu']);
    await pinned.locator('.advanced > summary').click();
    await pinned.locator('[data-action=add]').click();
    assert.equal(await devices(first).inputValue(), 'cpu');
    await first.locator('[name=name]').fill('device-edit-1');
    const before = requests.length;
    await first.locator('.primary').click();
    assert.equal(requests.length, before);
    assert.match(await first.locator('.feedback').textContent(), /占用/);
    await first.locator('[data-action=reset]').click();
    return {scope:'actual UI, simulated devices/profiles/replica status, intercepted saves; no GPU inference',
      results, submittedDevices:requests.map(request => request.devices)};
  } finally {
    for (const [key, handler] of handlers) await page.unroute('**/v1/' + key, handler);
    await page.evaluate(() => {
      snapshot[0].models.forEach(item => item.installed = false);
      snapshot[3].deployments = [];
      renderDeployments(); page('overview');
    });
    await page.locator('#locale').selectOption('en');
    await refresh();
    await page.evaluate(() => pageConnection.setVisible(true));
  }
};
