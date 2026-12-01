/* Auth uses the HttpOnly startup session. Network credentials never enter storage. */
const $ = id => document.getElementById(id);
const zh = Object.fromEntries([...document.querySelectorAll('[data-i]')].map(el => [el.dataset.i, el.textContent]));
Object.assign(zh, {
  add:'加入清单', remove:'移除', empty:'尚未选择模型', cached:'本地缓存', noResults:'没有符合筛选条件的模型',
  environment:'运行环境', languages:'支持语言', modelBytes:'模型全部文件',
  archiveBytes:'模型归档下载', environmentBytes:'依赖文件下载', installedEstimate:'环境展开占用估计',
  verifySize:'选择后核实环境文件与大小', inventoryMissing:'没有可验证的文件清单，请重新核实',
  files:'文件清单', filename:'文件', exactBytes:'大小（GB）', checksum:'校验值',
  capabilities:'能力与支持语言', languageChoice:'允许指定识别语言', autoLanguage:'按模型自动识别',
  hotwords:'热词方式', context_prompt:'上下文提示', decoder_bias:'解码器偏置', none:'不支持',
  devices:'运行设备', precision:'支持精度', unavailable:'当前系统 / 架构不支持此完整环境',
  nativeHelp:'WeNet 原生环境使用匹配平台的预构建程序、动态库和许可证。核实和离线导入均不需要 Docker 或编译器。',
  pythonHelp:'完整 Python 环境：包含所有依赖 wheels 和必要前端，导入后在私有环境离线安装。',
  benchmark:'与设置页一致的 FLEURS 实测', noBenchmark:'该适配器没有已发布实测结果',
  quietWer:'低音量英语 WER', first:'首字（秒）', tail:'收尾（秒）', success:'成功 / 测试', emptyResults:'空结果',
  benchmarkHelp:'CER/WER 越低越好，包含失败与空转写。RTF 为整文件 HTTP 耗时，不含加载；首字/收尾来自单条等速 WebSocket 观测，不是语料集分位数。',
  dataset:'语料', testDate:'测试日期', hardware:'测试硬件', revision:'固定版本', modelCard:'上游模型说明',
  modelsCount:'个模型', envCount:'个独立环境', shared:'共享文件去重后只保存一份；安装占用不含 Python 基础环境、字节码和临时空间。',
  planHelp:'核实依赖版本和文件元数据，确认后下载完整环境；小型源码依赖可能需要单独构建。',
  total:'资源总大小（共享依赖去重）', preparingPlan:'正在核实版本与文件大小', prepared:'清单已核实',
  inventory:'核实模型文件', dependencies:'准备完整环境依赖', packaging:'校验并生成导入包',
  queued:'排队中', running:'执行中', ready:'已完成', error:'失败', cancelled:'已取消', starting:'准备中',
  models:'模型下载', complete:'完成', preparing:'准备中', checking:'校验中', steps:'阶段',
  noJobs:'还没有下载任务', cancel:'取消任务', download:'保存导入包', retry:'请修正错误后重新核实',
  wheelMissing:'未找到匹配版本产品 wheel。请使用最新独立下载器，或提供 --product-wheel。',
  submitted:'已提交下载，可在下载任务中查看进度。', finished:'下载完成，导入包已准备好。',
  changed:'选择或下载来源已改变，请重新核实清单。', connection:'连接中断；请检查下载器终端。',
  quitConfirm:'退出会取消未完成任务，并关闭下载器。确定退出？', closed:'下载器已关闭，可以关闭此页面。',
  audioBlocked:'浏览器未允许声音，请先点击“试听提示音”。', soundPlayed:'提示音已播放，下载完成会再次响一声。',
  completeLanguages:'语言列表', supplemental:'专用前端 / 原生组件', bytesPrepared:'完整依赖已缓存',
  metadataReady:'版本与大小已核实；确认后下载文件', pending:'待核实', checking:'正在核实', building:'构建源码依赖', downloading:'正在下载',
  verification:'清单核实', name:'模型 / 依赖', version:'版本', state:'核实状态',
  saved:'已保存并生效', unsaved:'有未保存修改；当前任务仍使用已保存设置',
  realtimeBadge:'Realtime · 原生实时', segmentedBadge:'非 Realtime · WS 分段预览', auxiliaryBadge:'非 Realtime · 标点',
  adapter:'运行适配器（评测、文件和依赖对应此选项）', taskDirectory:'本任务目录', componentProgress:'组件下载进度',
  selectTarget:'请先选择并保存目标 OpenLocalASR 系统 / 架构',
});
const en = {
  title:'Offline resource downloader', sound:'Test notification sound', quit:'Quit downloader',
  catalog:'Models & environments', orders:'Downloads', network:'Download settings', verification:'Inventory verification',
  choose:'Choose models and complete runtimes', chooseHelp:'Classified by actual inference mode. Evaluation records match Settings. Prepare complete environments online, then install offline.',
  search:'Search model / runtime', inferenceType:'Inference mode', allModels:'All models',
  realtime:'Native realtime', segmented:'Non-realtime · segmented', auxiliary:'Punctuation',
  languageFilter:'Supported language', allLanguages:'All languages',
  realtimeHelp:'Segmented models can preview WebSocket audio, but do not perform native streaming inference. Capabilities describe the current adapter.',
  cart:'Download cart', backend:'Target device', includeEnvironments:'Include complete environments',
  targetHelp:'Environments match the saved target OpenLocalASR OS / architecture. CPU-only models remain CPU. Model weights are portable.',
  review:'Verify files and environment sizes', summary:'Inventory & verification results', submit:'Confirm download & export',
  ordersHelp:'Each task has its own directory. Open a task for component progress, or arrange another task. Quit cancels unfinished work.',
  pypi:'Python package mirror', official:'Official PyPI', tsinghua:'Tsinghua mirror', custom:'Custom',
  torchIndex:'PyTorch source', proxy:'HTTP(S) proxy',
  recipes:'Optional environment recipe JSON: requirements / constraints by engine',
  networkHelp:'Changes apply only after Save. Models, dependencies, metadata and temporary caches stay in the target directory. Non-sensitive settings survive restart; the proxy is session-only. Running jobs keep their original settings. Wait for active jobs before changing directories.',
  directory:'Active directory', footer:'Complete models and dependencies · Import in LocalASR Settings',
  targetDirectory:'Download target directory (absolute path)', saveSettings:'Save settings', resetSettings:'Restore saved values',
  saved:'Saved and applied', unsaved:'Unsaved changes; jobs still use saved settings',
  hfSource:'Hugging Face source', hfOfficial:'Official Hugging Face', automatic:'Automatic CPU / cu128',
  torchHelp:'cu124 selects the PyTorch/Torchaudio 2.6.0 pair; CPU/cu128 select 2.9.1. Verification checks each model’s dependency compatibility and never silently switches to CPU.',
  verifyHelp:'Verify versions and file sizes before downloading complete environments. Small source-only dependencies show their own build progress.',
  verifyEmpty:'Choose models in the catalog and start verification.',
  add:'Add to cart', remove:'Remove', empty:'No models selected', cached:'Cached locally', noResults:'No matching models',
  environment:'Runtime environment', languages:'Supported languages', modelBytes:'Complete model files',
  archiveBytes:'Model archive download', environmentBytes:'Dependency download', installedEstimate:'Estimated expanded environment',
  verifySize:'Select to verify environment files and size', inventoryMissing:'No verified file inventory; prepare it again',
  files:'File inventory', filename:'File', exactBytes:'Size (GB)', checksum:'Checksum',
  capabilities:'Capabilities & supported languages', languageChoice:'Recognition language can be specified', autoLanguage:'Model-controlled language detection',
  hotwords:'Hotword support', context_prompt:'Context prompt', decoder_bias:'Decoder bias', none:'Unsupported',
  devices:'Devices', precision:'Precisions', unavailable:'Complete runtime unavailable for this OS / architecture',
  nativeHelp:'WeNet uses matching prebuilt executables, shared libraries and licenses. Verification and offline import need neither Docker nor a compiler.',
  pythonHelp:'Complete Python runtime: all dependency wheels and required frontends, installed into a private environment offline.',
  benchmark:'FLEURS measurements · same as Settings', noBenchmark:'No published measurements for this adapter',
  quietWer:'Quiet English WER', first:'First text (s)', tail:'Finalization (s)', success:'Successful / tested', emptyResults:'Empty',
  benchmarkHelp:'Lower CER/WER is better; failures and empty transcripts are included. RTF is whole-file HTTP time excluding loading. First/finalization times are single-recording paced WebSocket observations, not corpus percentiles.',
  dataset:'Corpus', testDate:'Test date', hardware:'Test hardware', revision:'Pinned revision', modelCard:'Upstream model card',
  modelsCount:'models', envCount:'isolated environments', shared:'Shared files are stored once. Expanded size excludes the base Python, bytecode and temporary space.',
  planHelp:'Resolve dependency versions and file metadata before downloading. Small source-only dependencies may need an individual build.',
  total:'Total resource size (shared dependencies deduplicated)', preparingPlan:'Verifying versions and file sizes', prepared:'Inventory verified',
  inventory:'Verify model files', dependencies:'Prepare complete environment', packaging:'Verify and create import package',
  queued:'Queued', running:'Running', ready:'Completed', error:'Failed', cancelled:'Cancelled', starting:'Starting',
  models:'Model download', complete:'Complete', preparing:'Preparing', checking:'Checking', steps:'steps',
  noJobs:'No download jobs yet', cancel:'Cancel', download:'Save import package', retry:'Correct the error and prepare again',
  wheelMissing:'Matching product wheel not found. Use the latest standalone downloader or provide --product-wheel.',
  submitted:'Download submitted. See Downloads for progress.', finished:'Download complete. Import package is ready.',
  changed:'Selection or sources changed. Verify the inventory again.', connection:'Connection lost; check the downloader terminal.',
  quitConfirm:'Quit and cancel unfinished jobs?', closed:'Downloader closed. You may close this page.',
  audioBlocked:'Allow browser sound by clicking Test notification sound.', soundPlayed:'Sound played. It will play again when the download finishes.',
  completeLanguages:'Language list', supplemental:'Dedicated frontend / native component', bytesPrepared:'Complete dependencies cached',
  metadataReady:'Versions and sizes verified; files download after confirmation', pending:'Pending', checking:'Verifying', building:'Building source dependency', downloading:'Downloading',
  name:'Model / dependency', version:'Version', state:'Verification status',
  realtimeBadge:'Realtime · Native streaming', segmentedBadge:'Non-Realtime · WS segments', auxiliaryBadge:'Non-Realtime · Punctuation',
  stepSettings:'Connection & settings', stepModels:'Model selection', stepVerify:'Pre-download resolution', stepDownload:'Download & export',
  targetPlatform:'Target OpenLocalASR OS / architecture (not the downloader host)', selectTarget:'Select and save the target OpenLocalASR platform',
  connectionMode:'Connection mode', direct:'Direct (disable all proxies)', explicitProxy:'Explicit HTTP(S) proxy',
  environmentProxy:'Use process proxy environment', nextModels:'Next: select models', newTask:'Arrange another task',
  backJobs:'Back to tasks', adapter:'Runtime adapter (measurements, files and dependencies follow this choice)',
  taskDirectory:'Task directory', componentProgress:'Component download progress',
};
let locale = navigator.language.startsWith('zh') ? 'zh' : 'en';
let catalog = [], selected = new Set(), plan = null, preparation = null, jobs = [], reference = null;
let audio = null, stopped = false, polling = false, hasWheel = false, savedSettings = null;
let activeJobId = null, flowJobId = null;
const variants = new Map();
const notified = new Set(), environmentSizes = new Map();
const t = id => (locale === 'zh' ? zh : en)[id] || en[id] || id;
function node(tag, text, cls) {
  const el = document.createElement(tag);
  if (text !== undefined) el.textContent = text;
  if (cls) el.className = cls;
  return el;
}
function notice(text, error = false) { $('notice').textContent = text; $('notice').className = error ? 'error' : ''; }
function size(bytes) {
  if (!Number.isFinite(bytes)) return '—';
  if (bytes > 0 && bytes < 1000) return '< 0.000001 GB';
  return `${(bytes / 1e9).toFixed(bytes < 1e7 ? 6 : 3)} GB`;
}
function exact(bytes) { return size(bytes); }
function metric(value, percent = false, digits = 2) { return Number.isFinite(value) ? (value * (percent ? 100 : 1)).toFixed(digits) + (percent ? '%' : '') : '—'; }
function lang(code) { try { return new Intl.DisplayNames([locale], {type:'language'}).of(code); } catch { return code; } }
function action(text, fn, cls) { const el = node('button', text, cls); el.type = 'button'; el.onclick = () => perform(el, fn); return el; }
async function perform(el, fn) { el.disabled = true; try { await fn(); } catch (e) { notice(e.message, true); } finally { el.disabled = false; } }
async function api(path, method = 'GET', body) {
  const response = await fetch(path, {method, cache:'no-store', headers:body === undefined ? {} : {'Content-Type':'application/json'}, body:body === undefined ? undefined : JSON.stringify(body)});
  let data; try { data = await response.json(); } catch { throw Error(t('connection')); }
  if (!response.ok) throw Error(data.error || t('connection'));
  return data;
}
function tab(name) {
  for (const section of document.querySelectorAll('main > section')) section.hidden = section.id !== name;
  for (const button of document.querySelectorAll('[data-tab]')) button.setAttribute('aria-pressed', String(button.dataset.tab === (name === 'jobDetail' ? 'orders' : name)));
  renderSteps();
}
function renderSteps() {
  const complete = {network:!!savedSettings?.target, catalog:selected.size > 0,
    verification:!!plan?.prepared, orders:jobs.some(job => job.id === flowJobId && job.status === 'ready')};
  for (const button of document.querySelectorAll('[data-tab]')) button.classList.toggle('done', complete[button.dataset.tab]);
}
for (const button of document.querySelectorAll('[data-tab]')) button.onclick = () => tab(button.dataset.tab);
function facts(entries, cls = 'facts') {
  const dl = node('dl', undefined, cls);
  for (const [key, value] of entries) { const item = node('div'); item.append(node('dt', key), node('dd', value)); dl.append(item); }
  return dl;
}
function details(title, children) { const el = node('details'); el.append(node('summary', title), ...children); return el; }
function filesTable(files) {
  const wrap = node('div', undefined, 'file-table'), table = node('table'), head = node('tr'), body = node('tbody');
  for (const label of ['filename', 'exactBytes', 'checksum']) head.append(node('th', t(label)));
  const thead = node('thead'); thead.append(head);
  for (const file of files) { const row = node('tr'); row.append(node('td', file.path), node('td', size(file.bytes)), node('td', file.sha256 || file.digest || file.algorithm || '—')); body.append(row); }
  table.append(thead, body); wrap.append(table); return wrap;
}
function benchmark(item) {
  if (!item.benchmark) return details(t('benchmark'), [node('p', t('noBenchmark'), 'small')]);
  const b = item.benchmark;
  return details(t('benchmark'), [
    facts([['CER · 中文', metric(b.CER, true)], ['WER · English', metric(b.WER, true)],
      [t('quietWer'), metric(b.quiet_WER, true)], ['RTF', metric(b.RTF, false, 3)],
      [t('first'), metric(b.first)], [t('tail'), metric(b.tail)],
      [t('success'), `${b.ok} / ${b.count}`], [t('emptyResults'), String(b.empty)]]),
    facts([[t('testDate'), reference.date], [t('hardware'), reference.hardware[locale]],
      [t('dataset'), reference.dataset], ['SHA256', reference.manifest_sha256]], 'reference-facts'),
    node('p', t('benchmarkHelp'), 'small'),
  ]);
}
function invalidate() {
  if (preparation && ['queued','running'].includes(preparation.status)) api('/api/jobs/' + preparation.id + '/cancel', 'POST', {}).catch(e => notice(e.message, true));
  plan = null; preparation = null; flowJobId = null; environmentSizes.clear(); $('plan').hidden = true; $('verifyEmpty').hidden = false; renderCatalog(); renderSteps();
}
function selection() {
  return {models:[...selected], device:$('backend').value, include_environments:$('includeEnvironments').checked, recipes:savedSettings?.recipes || {}, target:savedSettings?.target};
}
function targetValue() {
  const key = $('targetPlatform').value;
  if (!key) return null;
  return {os:key.startsWith('windows') ? 'win32' : 'linux', arch:key.endsWith('arm64') ? 'aarch64' : 'x86_64',
    python:'3.12', implementation:'cpython', libc:key.startsWith('linux') ? ['glibc','2.36'] : ['','']};
}
function draftSettings() {
  let recipes; try { recipes = JSON.parse($('recipes').value); } catch { throw Error('Invalid recipe JSON'); }
  return {target:targetValue(), network:{hf_endpoint:$('hfEndpoint').value, index_url:$('indexUrl').value, torch_index:$('torchIndex').value,
    connection:$('connectionMode').value, proxy:$('connectionMode').value === 'proxy' ? $('proxy').value : ''},
    mirror:$('mirror').value, hf_source:$('hfSource').value, torch_source:$('torchSource').value, recipes, work_directory:$('targetDirectory').value};
}
function sourceControls() {
  $('proxy').disabled = $('connectionMode').value !== 'proxy';
  $('indexUrl').disabled = $('mirror').value !== 'custom';
  if ($('indexUrl').disabled) $('indexUrl').value = $('mirror').value === 'tsinghua' ? 'https://pypi.tuna.tsinghua.edu.cn/simple' : 'https://pypi.org/simple';
  $('hfEndpoint').disabled = $('hfSource').value !== 'custom';
  if ($('hfEndpoint').disabled) $('hfEndpoint').value = 'https://huggingface.co';
  $('torchIndex').disabled = $('torchSource').value !== 'custom';
  if ($('torchIndex').disabled) $('torchIndex').value = $('torchSource').value === 'auto' ? '' : 'https://download.pytorch.org/whl/' + $('torchSource').value;
}
function settingsState() {
  let dirty = true;
  const stable = value => JSON.stringify(value, (_, v) => v && !Array.isArray(v) && typeof v === 'object' ? Object.fromEntries(Object.entries(v).sort(([a],[b]) => a.localeCompare(b))) : v);
  try { dirty = stable(draftSettings()) !== stable(savedSettings); } catch {}
  $('settingsState').textContent = t(dirty ? 'unsaved' : 'saved');
  $('nextModels').disabled = !savedSettings?.target;
}
function restoreSettings() {
  if (!savedSettings) return;
  for (const [id, key] of [['mirror','mirror'],['hfSource','hf_source'],['torchSource','torch_source'],['targetDirectory','work_directory']]) $(id).value = savedSettings[key];
  for (const [id, key] of [['hfEndpoint','hf_endpoint'],['indexUrl','index_url'],['torchIndex','torch_index'],['proxy','proxy']]) $(id).value = savedSettings.network[key];
  const target = savedSettings.target;
  $('targetPlatform').value = target ? `${target.os === 'win32' ? 'windows' : 'linux'}-${target.arch === 'aarch64' ? 'arm64' : 'amd64'}` : '';
  $('connectionMode').value = savedSettings.network.connection || 'direct';
  $('selectedTarget').textContent = target ? `${target.os} / ${target.arch} · Python ${target.python}` : t('selectTarget');
  $('recipes').value = JSON.stringify(savedSettings.recipes, null, 2);
  $('directory').textContent = savedSettings.work_directory;
  sourceControls(); settingsState(); renderSteps();
}
function renderCatalog() {
  const query = $('search').value.toLowerCase(), category = $('category').value, language = $('languageFilter').value;
  $('products').replaceChildren();
  const families = new Map();
  for (const item of catalog) { const family = item.family || item.id; if (!families.has(family)) families.set(family, []); families.get(family).push(item); }
  for (const [family, adapters] of families) {
    const matches = adapters.filter(m => `${m.title} ${m.id} ${m.runtime} ${m.environment.title}`.toLowerCase().includes(query) &&
      (category === 'all' || m.category === category) && (!language || m.languages.codes.includes(language)));
    if (!matches.length) continue;
    const item = matches.find(m => selected.has(m.id)) || matches.find(m => m.id === variants.get(family)) || matches.find(m => m.id === family) || matches[0];
    const chosen = selected.has(item.id), card = node('article', undefined, 'card' + (chosen ? ' selected' : ''));
    card.dataset.model = item.id; card.dataset.category = item.category;
    const heading = node('div', undefined, 'model-heading'), identity = node('div');
    identity.append(node('h3', item.title), node('p', item.id, 'model-id'));
    heading.append(identity, node('span', t(item.category + 'Badge'), 'tag realtime-' + item.category)); card.append(heading);
    if (adapters.length > 1) {
      const label = node('label', t('adapter'), 'adapter-choice'), control = node('select');
      for (const adapter of adapters) control.append(new Option(`${adapter.runtime} · ${adapter.id}`, adapter.id));
      control.value = item.id;
      control.onchange = () => { for (const adapter of adapters) selected.delete(adapter.id); variants.set(family, control.value); invalidate(); };
      label.append(control); card.append(label);
    }
    card.append(facts([[t('environment'), item.environment.title],
      [t('languages'), item.languages.codes.slice(0, 5).map(lang).join(' / ') + (item.languages.codes.length > 5 ? ` · ${item.languages.codes.length}` : '')],
      [t('modelBytes'), exact(item.inventory?.download_bytes)]]));
    if (item.benchmark) card.append(facts([['CER · 中文', metric(item.benchmark.CER, true)], ['WER · English', metric(item.benchmark.WER, true)], ['RTF', metric(item.benchmark.RTF, false, 3)]], 'score-strip'));
    const languageText = item.languages.codes.map(code => `${lang(code)} (${code})`).join(' · ');
    const capability = [node('p', languageText || item.languages.note?.[locale], 'small')];
    if (item.languages.locales) capability.push(node('p', item.languages.locales.join(' · '), 'small'));
    if (item.languages.note && languageText) capability.push(node('p', item.languages.note[locale], 'small'));
    capability.push(facts([[t('devices'), item.execution.devices.join(' / ')],
      [t('precision'), item.execution.precisions[$('backend').value]?.join(' / ') || item.execution.precisions.cpu.join(' / ')],
      [t('hotwords'), t(item.capabilities.hotwords || 'none')],
      [t('languages'), t(item.capabilities.language ? 'languageChoice' : 'autoLanguage')],
      [t('revision'), item.revision]]));
    capability.push(node('p', t(item.environment.kind === 'native' ? 'nativeHelp' : 'pythonHelp'), 'small'));
    if (item.model_card) { const link = node('a', t('modelCard')); link.href = item.model_card; link.target = '_blank'; link.rel = 'noreferrer'; capability.push(link); }
    card.append(details(t('capabilities'), capability), benchmark(item));
    if (item.inventory) card.append(details(`${t('files')} · ${item.inventory.files.length}`, [filesTable(item.inventory.files)]));
    else card.append(node('p', t('inventoryMissing'), 'error'));
    if (!item.environment.supported) card.append(node('p', t('unavailable'), 'error'));
    if (item.cached) card.append(node('span', t('cached'), 'tag'));
    const button = action(t(chosen ? 'remove' : 'add'), () => { if (chosen) selected.delete(item.id); else selected.add(item.id); invalidate(); }, chosen ? '' : 'primary');
    button.setAttribute('aria-pressed', String(chosen));
    button.disabled = !chosen && $('includeEnvironments').checked && !item.environment.supported;
    card.append(button); $('products').append(card);
  }
  if (!$('products').children.length) $('products').append(node('p', t('noResults')));
  $('cartCount').textContent = selected.size; $('cart').replaceChildren();
  for (const id of selected) {
    const item = catalog.find(m => m.id === id), row = node('article', undefined, 'cart-card');
    row.append(node('h3', item?.title || id), node('p', id, 'model-id'),
      node('span', t(item.category + 'Badge'), 'tag realtime-' + item.category),
      node('p', item.environment.title, 'small'), node('strong', size(item.inventory?.download_bytes)),
      action(t('remove'), () => { selected.delete(id); invalidate(); }));
    row.lastChild.setAttribute('aria-label', t('remove') + ' ' + id); $('cart').append(row);
  }
  if (!selected.size) $('cart').append(node('p', t('empty')));
  $('review').disabled = !selected.size || !savedSettings?.target;
  renderSteps();
}
function renderPlan() {
  renderSteps();
  $('plan').hidden = !plan; $('verifyEmpty').hidden = !!plan; if (!plan) return;
  const el = $('planBody');
  el.replaceChildren(node('p', `${plan.models.length} ${t('modelsCount')} · ${plan.environments.length} ${t('envCount')}`),
    node('p', `${plan.target.os} / ${plan.target.arch} · Python ${plan.target.python}`));
  if (!plan.prepared) {
    el.append(node('p', preparation && ['queued','running'].includes(preparation.status) ? t('preparingPlan') : t('planHelp'), 'small'));
    if (preparation) {
      el.append(node('p', `${t(preparation.phase)} · ${preparation.item || ''}`, 'small'));
      if (preparation.error) el.append(node('p', `${preparation.error} · ${t('retry')}`, 'error'));
      if (['queued','running'].includes(preparation.status)) el.append(action(t('cancel'), async () => {
        preparation = await api('/api/jobs/' + preparation.id + '/cancel', 'POST', {}); renderPlan();
      }));
    }
  } else {
    el.append(node('p', t('prepared'), 'success'), facts([[t('modelBytes'), exact(plan.model_download_bytes)],
      [t('environmentBytes'), exact(plan.environment_download_bytes)], [t('total'), exact(plan.download_bytes)]]));
  }
  const entries = Object.values(preparation?.verification || {});
  if (entries.length) {
    const wrap=node('div', undefined, 'verification-table'), table=node('table'), head=node('thead'), row=node('tr'), body=node('tbody');
    for (const key of ['name','version','exactBytes','state']) row.append(node('th', t(key)));
    head.append(row);
    for (const item of entries) {
      const tr=node('tr'); tr.dataset.state=item.state;
      tr.append(node('td',item.name),node('td',item.version || '—'),node('td',size(item.bytes)),node('td',(item.state==='ready'?'✓ ':'')+t(item.state)));
      body.append(tr);
    }
    table.append(head,body); wrap.append(table); el.append(wrap);
  }
  for (const group of plan.environments) {
    const content = [node('p', `${group.recipe.device.toUpperCase()} · ${group.models.join(', ')}`, 'small')];
    if (group.files) content.push(facts([[t('environmentBytes'), exact(group.download_bytes)],
      ...(Number.isFinite(group.installed_bytes_estimate) ? [[t('installedEstimate'), exact(group.installed_bytes_estimate)]] : [])]), node('p', t(group.locked ? 'metadataReady' : 'bytesPrepared'), 'small'), filesTable(group.files));
    el.append(details(group.title || group.recipe.engine, content));
  }
  for (const model of plan.models) if (model.inventory) el.append(details(model.title + ' · ' + size(model.inventory.download_bytes), [filesTable(model.inventory.files)]));
  el.append(node('p', t('shared'), 'small'));
  $('submit').disabled = !plan.prepared || !!plan.environments.length && !hasWheel;
  if (plan.environments.length && !hasWheel) el.append(node('p', t('wheelMissing'), 'error'));
}
async function unlockAudio() { try { audio = audio || new (window.AudioContext || window.webkitAudioContext)(); await audio.resume(); return audio.state === 'running'; } catch { return false; } }
function beep() {
  if (!audio || audio.state !== 'running') return false;
  const oscillator = audio.createOscillator(), gain = audio.createGain();
  oscillator.frequency.value = 880; gain.gain.setValueAtTime(.0001, audio.currentTime);
  gain.gain.exponentialRampToValueAtTime(.18, audio.currentTime + .02); gain.gain.exponentialRampToValueAtTime(.0001, audio.currentTime + .35);
  oscillator.connect(gain); gain.connect(audio.destination); oscillator.start(); oscillator.stop(audio.currentTime + .36); return true;
}
$('sound').onclick = async () => { const ok = await unlockAudio(); if (ok) beep(); notice(t(ok ? 'soundPlayed' : 'audioBlocked'), !ok); };
function renderJobs() {
  const downloads = jobs.filter(job => job.kind !== 'preparation');
  $('orderCount').textContent = downloads.length; $('jobs').replaceChildren();
  for (const job of [...downloads].reverse()) {
    const el = node('article', undefined, 'job'); el.dataset.job = job.id; el.dataset.status = job.status;
    const head = action('', () => { activeJobId = job.id; renderJobDetail(); tab('jobDetail'); }, 'job-select job-head');
    head.append(node('h3', job.plan.models.map(m => m.title).join(' · ')), node('span', t(job.status), job.status === 'ready' ? 'success' : job.status === 'error' ? 'error' : 'tag'));
    el.append(head, node('p', t(job.phase) + (job.item ? ' · ' + job.item : ''), 'model-list'));
    const progress = node('progress'); progress.max = 100; progress.setAttribute('aria-label', t(job.phase));
    if (job.status === 'ready') progress.value = 100;
    else if (job.total > 0) progress.value = Math.min(100, job.received / job.total * 100);
    else if (job.status !== 'running') progress.value = 0;
    el.append(progress, node('p', `${job.completed}/${job.steps} ${t('steps')}` + (job.total > 0 ? ` · ${size(job.received)} / ${size(job.total)}` : '')));
    if (job.error) el.append(node('p', job.error, 'error'));
    el.append(node('p', `${job.id.slice(0,8)} · ${job.plan.target.os} / ${job.plan.target.arch}`, 'small'));
    jobActions(el, job);
    $('jobs').append(el);
  }
  if (!downloads.length) $('jobs').append(node('p', t('noJobs')));
  renderJobDetail(); renderSteps();
}
function jobActions(el, job) {
  if (job.status === 'ready') {
    const link = node('a', t('download'), 'button'); link.href = '/api/jobs/' + job.id + '/export'; link.download = '';
    el.append(link, node('p', exact(job.result.bytes)));
  } else if (['queued','running'].includes(job.status)) el.append(action(t('cancel'), async () => { await api('/api/jobs/' + job.id + '/cancel', 'POST', {}); await refresh(); }));
}
function renderJobDetail() {
  const job = jobs.find(item => item.id === activeJobId), el = $('jobBody');
  if (!job) { el.replaceChildren(); return; }
  el.replaceChildren(node('h2', job.plan.models.map(model => model.title).join(' · ')),
    node('p', `${job.id} · ${t(job.status)} · ${job.plan.target.os} / ${job.plan.target.arch}`),
    node('p', t('taskDirectory')), node('code', job.directory || '—'));
  if (job.error) el.append(node('p', job.error, 'error'));
  el.append(node('h3', t('componentProgress')));
  const components = new Map();
  for (const model of job.plan.models) components.set('models:' + model.id,
    {name:model.id, group:'models', state:'pending', bytes:model.inventory?.download_bytes});
  for (const group of job.plan.environments) for (const file of group.files || []) components.set(group.id + ':' + file.name,
    {name:file.name, group:group.id, version:file.version, state:'pending', bytes:file.bytes});
  for (const [key, value] of Object.entries(job.components || {})) components.set(key, {...components.get(key), ...value});
  for (const [key, value] of Object.entries(job.verification || {})) components.set(key, {...components.get(key), ...value});
  for (const component of components.values()) {
    const item = node('div', undefined, 'component');
    item.dataset.component = `${component.group}:${component.name}`;
    const state = job.status === 'ready' ? 'ready' : ['cancelled','error'].includes(job.status) && ['pending','downloading','preparing','checking'].includes(component.state) ? job.status : component.state;
    item.append(node('strong', component.name + (component.version ? ' · ' + component.version : '')), node('p', t(state), state === 'ready' || state === 'cached' ? 'success' : 'small'));
    const progress = node('progress'), total = component.total || component.bytes;
    progress.max = 100; progress.setAttribute('aria-label', component.name);
    if (['ready','cached'].includes(state)) progress.value = 100;
    else if (total > 0) progress.value = Math.min(100, (component.received || 0) / total * 100);
    else if (state === 'pending' || state === 'cancelled' || state === 'error') progress.value = 0;
    item.append(progress, node('p', `${size(component.received || (state === 'ready' ? total : 0))} / ${size(total)}`, 'small'));
    el.append(item);
  }
  jobActions(el, job);
  if (job.result?.sha256) el.append(node('code', 'SHA-256 ' + job.result.sha256));
}
async function refresh(initial = false) {
  if (polling || stopped) return; polling = true;
  try {
    jobs = (await api('/api/jobs')).jobs;
    if (preparation) {
      const updated = jobs.find(job => job.id === preparation.id);
      if (updated) {
        const changed = preparation.status !== updated.status; preparation = updated;
        if (updated.status === 'ready') {
          plan = updated.result.plan;
          for (const group of plan.environments) environmentSizes.set(group.recipe.engine + '-' + group.recipe.device, group);
          if (changed) renderCatalog();
        }
        if (changed || updated.status !== 'ready') renderPlan();
      }
    }
    for (const job of jobs) if (job.kind !== 'preparation' && job.status === 'ready' && !notified.has(job.id)) {
      notified.add(job.id); if (!initial) { beep(); notice(t('finished')); }
    }
    renderJobs();
  } finally { polling = false; }
}
$('review').onclick = () => perform($('review'), async () => {
  if (preparation && ['queued','running'].includes(preparation.status)) await api('/api/jobs/' + preparation.id + '/cancel', 'POST', {});
  plan = await api('/api/plan', 'POST', selection()); preparation = null; renderPlan(); tab('verification');
  if (!plan.environments.length || hasWheel) {
    preparation = await api('/api/preparations', 'POST', {selection:selection()});
    renderPlan();
  }
});
$('submit').onclick = async () => { await unlockAudio(); perform($('submit'), async () => {
  if (!plan?.prepared || preparation?.status !== 'ready') throw Error(t('changed'));
   const job = await api('/api/jobs', 'POST', {selection:selection(), prepared_id:preparation.id});
   flowJobId = job.id;
  notice(t('submitted')); tab('orders'); await refresh();
}); };
$('quit').onclick = () => perform($('quit'), async () => {
  if (!confirm(t('quitConfirm'))) return;
  await api('/api/quit', 'POST', {}); stopped = true;
  for (const el of document.querySelectorAll('button,input,select,textarea')) el.disabled = true;
  notice(t('closed'));
});
for (const id of ['search','category','languageFilter']) $(id).addEventListener(id === 'search' ? 'input' : 'change', renderCatalog);
for (const id of ['backend','includeEnvironments']) $(id).onchange = invalidate;
for (const id of ['recipes','hfEndpoint','indexUrl','torchIndex','proxy','targetDirectory']) $(id).oninput = settingsState;
for (const id of ['mirror','hfSource','torchSource','connectionMode','targetPlatform']) $(id).onchange = () => { sourceControls(); settingsState(); };
$('nextModels').onclick = () => tab('catalog');
$('backJobs').onclick = () => tab('orders');
$('newTask').onclick = () => { selected.clear(); invalidate(); tab('network'); };
$('resetSettings').onclick = restoreSettings;
$('saveSettings').onclick = () => perform($('saveSettings'), async () => {
  if (!targetValue()) throw Error(t('selectTarget'));
  const previous = savedSettings?.work_directory;
  savedSettings = await api('/api/settings','POST',draftSettings());
  const data = await api('/api/catalog'); catalog = data.models;
  restoreSettings(); invalidate();
  if (previous !== savedSettings.work_directory) {
    jobs=[]; notified.clear(); await refresh(true);
  }
  notice(t('saved'));
});
function translate() {
  document.documentElement.lang = locale === 'zh' ? 'zh-CN' : 'en'; $('locale').value = locale;
  for (const el of document.querySelectorAll('[data-i]')) el.textContent = t(el.dataset.i);
  const selectedLanguage = $('languageFilter').value;
  $('languageFilter').replaceChildren(new Option(t('allLanguages'), ''));
  for (const code of [...new Set(catalog.flatMap(m => m.languages.codes))].sort((a,b) => lang(a).localeCompare(lang(b), locale))) $('languageFilter').append(new Option(lang(code), code));
  $('languageFilter').value = selectedLanguage; renderCatalog(); renderPlan(); renderJobs(); settingsState();
}
$('locale').onchange = () => { locale = $('locale').value; translate(); };
translate();
(async () => { try {
  const data = await api('/api/catalog'); catalog = data.models; reference = data.benchmark_reference;
  savedSettings = await api('/api/settings'); restoreSettings();
  hasWheel = data.product_wheel_available; $('version').textContent = data.version; $('directory').textContent = data.work_directory;
  translate(); await refresh(true);
} catch (e) { notice(e.message, true); } })();
setInterval(() => refresh().catch(e => notice(e.message, true)), 1000);
