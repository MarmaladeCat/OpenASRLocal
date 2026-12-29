/* Auth uses the HttpOnly startup session. Network credentials never enter storage. */
const $ = id => document.getElementById(id);
const embedded = location.pathname === '/admin/downloads/';
document.documentElement.dataset.embedded = String(embedded);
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
  planHelp:'自动核实依赖版本和文件元数据后下载完整环境；小型源码依赖可能需要单独构建。',
  total:'资源总大小（共享依赖去重）', preparingPlan:'正在核实版本与文件大小', prepared:'清单已核实',
  inventory:'核实模型文件', dependencies:'准备完整环境依赖', packaging:'校验并生成导入包',
  queued:'排队中', running:'执行中', ready:'已完成', error:'失败', cancelled:'已取消', starting:'准备中',
  installing:'正在安装独立环境', target_install_required:'目标平台不同，将在导入时自动安装并检查',
  models:'模型下载', complete:'完成', preparing:'准备中', checking:'校验中', steps:'阶段',
  noJobs:'还没有下载任务', cancel:'取消任务', download:'保存导入包', retry:'请修正错误后重新核实',
  wheelMissing:'未找到匹配版本产品 wheel。请使用最新独立下载器，或提供 --product-wheel。',
  finished:'下载完成，导入包已准备好。',
  changed:'选择或下载来源已改变，请重新核实清单。', connection:'连接中断；请检查下载器终端。',
  quitConfirm:'退出会取消未完成任务，并关闭下载器。确定退出？', closed:'下载器已关闭，可以关闭此页面。',
  enableSound:'开启提示音', disableSound:'关闭提示音',
  completeLanguages:'语言列表', supplemental:'专用前端 / 原生组件', bytesPrepared:'完整依赖已缓存',
  metadataReady:'版本与大小已核实', pending:'等待中', checking:'正在核实', building:'构建源码依赖', downloading:'正在下载', retrying:'下载源限流，等待重试',
  verification:'清单核实', name:'模型 / 依赖', version:'版本', state:'核实状态',
  saved:'已保存并生效', unsaved:'有未保存修改；当前任务仍使用已保存设置',
  realtimeBadge:'Realtime · 原生实时', segmentedBadge:'非 Realtime · WS 分段预览', auxiliaryBadge:'非 Realtime · 标点',
  adapter:'运行适配器（评测、文件和依赖对应此选项）', taskDirectory:'本任务目录', componentProgress:'组件下载进度',
  selectTarget:'请选择目标 OpenLocalASR 系统 / 架构',
  importLocal:'导入本机', importStarted:'正在后台导入并检查配套环境；请到“离线导入包”查看结果。',
  returnAdmin:'返回环境安装', embeddedTitle:'模型与环境下载',
  model:'模型', verifyStage:'核实清单', downloadStage:'下载资源', packageStage:'校验打包',
  filterJobs:'筛选任务', allJobs:'全部任务', activeJobs:'进行中', resourceProgress:'资源进度',
  verifiedItems:'已核实条目', downloadedItems:'已完成组件', currentItem:'当前操作',
  verificationResult:'核实结果', verificationPending:'核实成功后自动继续下载',
  verificationPassed:'核实通过，已自动进入下载', unknownSize:'大小待核实',
  viewTask:'查看任务详情', noMatchingJobs:'没有符合筛选条件的任务', created:'创建时间',
  verified:'已核实', transferPending:'等待下载', resourceTypes:'资源类型',
  stageProgress:'当前阶段进度', transferProgress:'当前文件传输', stoppedProgress:'任务已停止',
});
const en = {
  title:'Offline resource downloader', quit:'Quit downloader',
  catalog:'Models & environments', orders:'Downloads', network:'Download settings', verification:'Inventory verification',
  choose:'Choose models and complete runtimes', chooseHelp:'Classified by actual inference mode. Evaluation records match Settings. Prepare complete environments online, then install offline.',
  search:'Search model / runtime', inferenceType:'Inference mode', allModels:'All models',
  realtime:'Native realtime', segmented:'Non-realtime · segmented', auxiliary:'Punctuation',
  languageFilter:'Supported language', allLanguages:'All languages',
  realtimeHelp:'Segmented models can preview WebSocket audio, but do not perform native streaming inference. Capabilities describe the current adapter.',
  cart:'Download cart', backend:'Target device', includeEnvironments:'Include complete environments',
  targetHelp:'Environments match the saved target OpenLocalASR OS / architecture. CPU-only models remain CPU. Model weights are portable.',
  review:'Start download', autoHelp:'Automatically verify models and dependencies, show the results, then download without another confirmation.',
  ordersHelp:'Each task verifies, downloads and packages automatically. Open it for verification results and component progress. Quit cancels unfinished work.',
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
  installing:'Installing private environment', target_install_required:'Different target: installation and checks run automatically on import',
  models:'Model download', complete:'Complete', preparing:'Preparing', checking:'Checking', steps:'steps',
  noJobs:'No download jobs yet', cancel:'Cancel', download:'Save import package', retry:'Correct the error and prepare again',
  wheelMissing:'Matching product wheel not found. Use the latest standalone downloader or provide --product-wheel.',
  finished:'Download complete. Import package is ready.',
  changed:'Selection or sources changed. Verify the inventory again.', connection:'Connection lost; check the downloader terminal.',
  quitConfirm:'Quit and cancel unfinished jobs?', closed:'Downloader closed. You may close this page.',
  enableSound:'Enable notification sound', disableSound:'Disable notification sound',
  completeLanguages:'Language list', supplemental:'Dedicated frontend / native component', bytesPrepared:'Complete dependencies cached',
  metadataReady:'Versions and sizes verified', pending:'Waiting', checking:'Verifying', building:'Building source dependency', downloading:'Downloading', retrying:'Source rate limited; waiting to retry',
  name:'Model / dependency', version:'Version', state:'Verification status',
  realtimeBadge:'Realtime · Native streaming', segmentedBadge:'Non-Realtime · WS segments', auxiliaryBadge:'Non-Realtime · Punctuation',
  stepSettings:'Connection & settings', stepModels:'Model selection', stepDownload:'Download tasks',
  targetPlatform:'Target OpenLocalASR OS / architecture (not the downloader host)', selectTarget:'Select the target OpenLocalASR OS / architecture',
  connectionMode:'Connection mode', direct:'Direct (disable all proxies)', explicitProxy:'Explicit HTTP(S) proxy',
  environmentProxy:'Use process proxy environment', nextModels:'Next: select models', newTask:'Arrange another task',
  backJobs:'Back to tasks', adapter:'Runtime adapter (measurements, files and dependencies follow this choice)',
  taskDirectory:'Task directory', componentProgress:'Component download progress',
  importLocal:'Import into this service', importStarted:'Import and environment checks started. Open Offline packages to view results.',
  returnAdmin:'Return to environment installation', embeddedTitle:'Model and environment downloads',
  model:'Model', verifyStage:'Verify inventory', downloadStage:'Download resources', packageStage:'Check & package',
  filterJobs:'Filter tasks', allJobs:'All tasks', activeJobs:'In progress', resourceProgress:'Resource progress',
  verifiedItems:'Verified items', downloadedItems:'Completed components', currentItem:'Current operation',
  verificationResult:'Verification results', verificationPending:'Downloads start automatically after successful verification',
  verificationPassed:'Verification passed; download started automatically', unknownSize:'Size pending verification',
  viewTask:'View task details', noMatchingJobs:'No matching tasks', created:'Created',
  verified:'Verified', transferPending:'Waiting to download', resourceTypes:'Resource types',
  stageProgress:'Current stage progress', transferProgress:'Current file transfer', stoppedProgress:'Task stopped',
};
Object.assign(zh, {paused:'已暂停', stopped:'已停止', error:'出错中断', running:'下载中',
  unknown:'未知',
  pause:'暂停', resume:'恢复', stop:'停止', delete:'删除任务及专属缓存', retry:'重试',
  defaults:'默认设置', confirmModels:'3 确认所有所选模型', confirmTask:'确认并创建任务',
  review:'下一步：确认模型', detailsStage:'详情', packageStage:'完成导出', newTask:'新增任务',
  stepSettings:'1 基本设置', stepModels:'2 模型选择', source:'来源', import:'导入中',
  networkHelp:'新任务使用此处的设置及导出目录；“保存默认值”仅影响以后新建任务。代理凭据仅保留在当前会话。',
  saveSettings:'保存默认值', ordersHelp:'任务按提交顺序执行。停止保留缓存；重试复用有效下载。导出成功才完成。'});
Object.assign(en, {paused:'Paused', stopped:'Stopped', error:'Interrupted by error', running:'Downloading',
  unknown:'Unknown',
  pause:'Pause', resume:'Resume', stop:'Stop', delete:'Delete task & private cache', retry:'Retry',
  defaults:'Default settings', confirmModels:'3 Confirm all selected models', confirmTask:'Confirm & create task',
  review:'Next: confirm models', detailsStage:'Details', packageStage:'Complete export', newTask:'New task',
  stepSettings:'1 Basic settings', stepModels:'2 Model selection', source:'Source', import:'Importing',
  networkHelp:'These settings and export directory apply to this task. Save defaults only affects future tasks. Proxy credentials remain session-only.',
  saveSettings:'Save defaults', ordersHelp:'Tasks run in submission order. Stop retains caches; retry reuses valid downloads. Completion requires successful export.'});
Object.assign(en, {settingsEyebrow:'CONNECTION & STORAGE', settingsIntro:'Choose explicit sources and a connection policy. Changes apply to new tasks.',
  targetSection:'Runtime target', sourcesSection:'Download sources', connectionSection:'Network connection', storageSection:'Storage',
  workDirectory:'Work & shared cache directory (absolute path)', targetDirectory:'Package output directory (absolute path)',
  hostTargetHelp:'Service downloads match this host. Use the standalone downloader to prepare another platform.',
  proxyHelp:'The backend connects to this address: localhost inside a container means that container. Proxy addresses and credentials are session-only; enter them again after restart.',
  advancedRecipes:'Advanced dependency constraints', importStage:'Import locally', importWaiting:'The package is verified and published locally before the task completes.',
  imported:'Imported into this service', importPending:'Local import has not completed.', importResults:'Imported resources',
  snapshot:'Task source snapshot', retryHelp:'Retry keeps this task’s original sources. To use changed defaults, create a replacement task.',
  replacement:'New task with current defaults', settingsLink:'Network & storage settings',
  legacySelection:'Some models are no longer offered. Review the selection or retry the original task to keep its exact files.',
  workHelp:'Shared caches use the work directory. Change it only when no task is active. Output can be set per task.',
  import:'Importing locally', running:'Running', packagingStage:'Build import package', reused:'Reused', light:'Light', dark:'Dark'});
Object.assign(zh, {importStage:'导入本机', importWaiting:'导入时核实并发布到本机，成功后任务才完成。', imported:'已导入本机',
  importPending:'本机导入尚未完成。', importResults:'已导入资源', snapshot:'本任务来源快照',
  retryHelp:'重试沿用本任务原来源。更改默认设置后，请新建替代任务以应用新来源。', replacement:'用当前默认设置新建任务',
  legacySelection:'部分模型已不再提供。请重新确认选择，或重试原任务以保留原始文件版本。',
  settingsLink:'网络与存储设置', workHelp:'共享缓存使用工作目录，仅在没有活动任务时可更改；输出目录可按任务指定。',
  import:'导入本机中', running:'执行中', packagingStage:'生成导入包', reused:'已复用', targetDirectory:'导入包输出目录（绝对路径）'});
if (embedded) {
  Object.assign(zh, {title:zh.embeddedTitle, quit:zh.returnAdmin,
    targetPlatform:'当前服务宿主系统 / 架构',
    ordersHelp:'任务依次核实、下载、生成导入包并导入本机。完整包按模型安装环境，关闭页面不会停止任务。',
    footer:'LocalASR 内置下载 · 与独立下载器共用同一流程',
    wheelMissing:'服务缺少匹配版本产品 wheel；请配置 OPENLOCALASR_WHEELHOUSE 或使用完整安装包。'});
  Object.assign(en, {title:en.embeddedTitle, quit:en.returnAdmin,
    targetPlatform:'Current service host OS / architecture',
    ordersHelp:'Verify, download, build a package and import locally, in order. Complete packages install per-model environments. Closing this page leaves tasks running.',
    footer:'Built-in LocalASR downloads · Shared standalone workflow',
    wheelMissing:'Service product wheel missing; configure OPENLOCALASR_WHEELHOUSE or use a complete installer.'});
}
Object.assign(en, {exportedFile:'Exported package on the downloader host', copyPath:'Copy file path',
  copyDirectory:'Copy directory', copied:'Copied', manualCopy:'Select the path and copy it manually.',
  importHint:'In LocalASR → Offline packages, paste the full path if the service can read it. Otherwise transfer the file or upload it.',
  missingExport:'Export unavailable on this host. The file may have been moved or changed.'});
Object.assign(zh, {exportedFile:'已导出到下载器所在机器', copyPath:'复制文件路径',
  copyDirectory:'复制目录', copied:'已复制', manualCopy:'请选中路径手动复制。',
  importHint:'若 LocalASR 服务能读取此文件，在“离线导入包”粘贴完整路径即可。否则请先传输文件或上传导入。',
  missingExport:'当前机器上无法使用此导出包，文件可能已移动或变更。'});
let locale = navigator.language.startsWith('zh') ? 'zh' : 'en';
let catalog = [], selected = new Set(), jobs = [], reference = null;
let audio = null, stopped = false, polling = null, hasWheel = false, savedSettings = null;
// As before, sound permission/preference is page-session only, never stored.
let soundEnabled = true;
let soundRebaseline = false;
const sounding = new Set();
const soundPatterns = {
  success:[[523.25,0,.5],[659.25,.3,.5],[783.99,.6,1.1]],
  error:[[196,0,.55],[164.81,.65,.55],[146.83,1.3,.7]],
  attention:[[440,0,.5],[349.23,.55,.75]],
  start:[[392,0,.4],[523.25,.35,.65]],
};
let activeJobId = null, detailStage = null, defaultsMode = false;
const embeddedReads = new Set();
let sources = {pypi:[], hf:[]}, probeController = null, probeTimer = null, probeEpoch = 0, hostVisible = true;
let probeTransaction = null, probeDeadlineTimer = null;
const probeBudgetMs = 30000, probeMaxAttempts = 6;
let wizardStarted = false, wizardStep = 'network', suspendedDraft = null;
const sourceResults = {pypi:new Map(), hf:new Map()};
Object.assign(zh, {backendRtt:'后端 RTT', sourceRtt:'后端访问 RTT（ms）', unreachable:'不可达',
  choose:'选择模型', unknownSize:'精确大小未知', notProbed:'不探测', probeFailed:'来源测量暂不可用'});
Object.assign(en, {backendRtt:'Backend RTT', sourceRtt:'Backend access RTT (ms)', unreachable:'Unreachable',
  choose:'Select models', unknownSize:'Exact size unknown', notProbed:'Not probed', probeFailed:'Source measurement unavailable'});
const variants = new Map();
const notified = new Map(), environmentSizes = new Map();
const operationMessages = new Map();
const t = id => (locale === 'zh' ? zh : en)[id] || en[id] || id;
function node(tag, text, cls) {
  const el = document.createElement(tag);
  if (text !== undefined) el.textContent = text;
  if (cls) el.className = cls;
  return el;
}
function notice(text, error = false, anchor = document.activeElement) {
  const task = anchor?.closest('[data-job]')?.dataset.job;
  if (task) {
    if (text) operationMessages.set(task, {text,error}); else operationMessages.delete(task);
    renderJobs(); return;
  }
  const scope = anchor?.closest('.job,.source-picker,aside,.settings,section') ||
    document.querySelector('main > section:not([hidden])');
  if (!scope) return;
  let message = scope.querySelector(':scope > .operation-message');
  if (!message) { message = node('p', '', 'operation-message'); message.setAttribute('role','status'); scope.append(message); }
  message.textContent = text; message.classList.toggle('error', error); message.hidden = !text;
}
function validateTarget(focus = false) {
  const field = $('targetPlatform'), invalid = !targetValue();
  let message = $('targetError');
  if (!message) {
    message = node('span', '', 'field-error'); message.id = 'targetError'; message.setAttribute('role','status');
    field.after(message); field.setAttribute('aria-describedby', 'targetError');
  }
  field.setAttribute('aria-invalid', String(invalid));
  message.textContent = invalid ? '● ' + t('selectTarget') : ''; message.hidden = !invalid;
  if (invalid && focus) { tab('network'); field.focus(); field.scrollIntoView({block:'center'}); }
  return !invalid;
}
function size(bytes) {
  if (!Number.isFinite(bytes)) return '—';
  if (bytes > 0 && bytes < 1000) return '< 0.000001 GB';
  return `${(bytes / 1e9).toFixed(bytes < 1e7 ? 6 : 3)} GB`;
}
function exact(bytes) { return size(bytes); }
function metric(value, percent = false, digits = 2) { return Number.isFinite(value) ? (value * (percent ? 100 : 1)).toFixed(digits) + (percent ? '%' : '') : t('unknown'); }
function lang(code) { try { return new Intl.DisplayNames([locale], {type:'language'}).of(code); } catch { return code; } }
function action(text, fn, cls) { const el = node('button', text, cls); el.type = 'button'; el.onclick = () => perform(el, fn); return el; }
async function perform(el, fn) {
  if (el.disabled || el.getAttribute('aria-disabled') === 'true') return;
  // Task controls stay focusable while a request is pending. Native disabled
  // would blur them before a progress refresh can capture their identity.
  const taskControl = !!el.dataset.control;
  if (/^(pause|resume|stop|retry|delete|import)-/.test(el.dataset.control || ''))
    operationMessages.delete(el.closest('[data-job]')?.dataset.job);
  if (taskControl) el.setAttribute('aria-disabled', 'true'); else el.disabled = true;
  try { await fn(); } catch (e) { if (e.name !== 'AbortError') notice(e.message, true, el); }
  finally { if (taskControl) el.removeAttribute('aria-disabled'); else el.disabled = false; }
}
async function api(path, method = 'GET', body, signal) {
  if (embedded) {
    if (method !== 'GET' && !pageConnection.ready) throw Error(t('connection'));
    const controller = new AbortController(), abort = () => controller.abort();
    signal?.addEventListener('abort', abort, {once:true});
    if (signal?.aborted) abort();
    if (method === 'GET') embeddedReads.add(controller);
    try { return await parent.localASRDownloads(path, method, body, controller.signal); }
    catch (error) {
      if ([401,403].includes(error.status)) pageConnection.status(error.status);
      else if (!error.status || error.status >= 500) pageConnection.fail(error);
      throw error;
    }
    finally { embeddedReads.delete(controller); signal?.removeEventListener('abort', abort); }
  }
  const response = await pageConnection.request(path, {method, signal, cache:'no-store', headers:body === undefined ? {} : {'Content-Type':'application/json'}, body:body === undefined ? undefined : JSON.stringify(body)});
  const data = await response.json();
  if (signal?.aborted) throw new DOMException('Request superseded', 'AbortError');
  if (!response.ok) {
    const error = Error(data.error || t('connection')); error.status = response.status;
    error.retryAfter = Number(response.headers.get('Retry-After'));
    throw error;
  }
  return data;
}
function tab(name) {
  if (['catalog','confirmation'].includes(name) && !targetValue()) { validateTarget(true); return; }
  closeSources();
  if (['orders','jobDetail'].includes(name)) $('wizardNav').hidden = true;
  const inWizard = !defaultsMode && ['network','catalog','confirmation'].includes(name);
  $('network').classList.toggle('draft-settings', inWizard && name === 'network');
  (inWizard && name === 'network' ? $('network') : document.querySelector('.shopping')).append($('draftCart'));
  if (inWizard) { wizardStep = name; $('wizardNav').hidden = false; }
  $('newTask').setAttribute('aria-pressed', String(inWizard));
  if (name === 'confirmation') renderConfirmation();
  for (const section of document.querySelectorAll('main > section')) section.hidden = section.id !== name;
  for (const button of document.querySelectorAll('[data-tab]')) button.setAttribute('aria-pressed', String(button.dataset.tab === (name === 'jobDetail' ? 'orders' : name)));
  renderSteps();
  sizeInventories();
}
function sizeInventories() {
  const viewport = embedded ? parseFloat(document.documentElement.style.getPropertyValue('--workspace-height')) || innerHeight : innerHeight;
  for (const [id,reserve,property] of [['draftCart',16,'--cart-height'],['confirmationBody',80,'--confirmation-height']]) {
    const el = $(id);
    if (!el.getClientRects().length) continue;
    const height = Math.max(120, Math.floor(viewport - el.getBoundingClientRect().top - reserve));
    el.style.setProperty(property,height + 'px');
  }
}
window.addEventListener('resize',sizeInventories);
document.querySelector('main').addEventListener('scroll',sizeInventories,{passive:true});
function renderSteps() {
  const complete = {network:!!savedSettings?.target, catalog:selected.size > 0};
  for (const button of document.querySelectorAll('[data-tab]')) button.classList.toggle('done', complete[button.dataset.tab]);
}
for (const button of document.querySelectorAll('[data-tab]')) button.onclick = () => tab(button.dataset.tab);
function facts(entries, cls = 'facts') {
  const dl = node('dl', undefined, cls);
  for (const [key, value] of entries) { const item = node('div'); item.append(node('dt', key), node('dd', value)); dl.append(item); }
  return dl;
}
function details(title, children) { const el = node('details'); el.append(node('summary', title), ...children); return el; }
function safeSource(value) {
  if (!value) return '—';
  if (value === 'cache') return locale === 'zh' ? '本地已核实缓存' : 'Verified local cache';
  try { const url = new URL(value); return url.protocol === 'file:' ? (locale === 'zh' ? '本地文件' : 'Local file') : ['https:','http:'].includes(url.protocol) ? url.origin : '—'; } catch { return '—'; }
}
function filesTable(files) {
  const wrap = node('div', undefined, 'file-table'), table = node('table'), head = node('tr'), body = node('tbody');
  for (const label of ['filename', 'exactBytes', 'checksum', 'source']) head.append(node('th', t(label)));
  const thead = node('thead'); thead.append(head);
  for (const file of files) { const row = node('tr'); row.append(node('td', file.path), node('td', size(file.bytes)), node('td', file.sha256 || file.digest || file.algorithm || '—'), node('td', safeSource(file.source || file.url))); body.append(row); }
  table.append(thead, body); wrap.append(table); return wrap;
}
function benchmark(item) {
  if (!item.benchmark) return details(t('benchmark'), [node('p', t('noBenchmark'), 'small')]);
  const b = item.benchmark;
  return details(t('benchmark'), [
    facts([[`CER · ${lang('zh')}`, metric(b.CER, true)], [`WER · ${lang('en')}`, metric(b.WER, true)],
      [t('quietWer'), metric(b.quiet_WER, true)], ['RTF', metric(b.RTF, false, 3)],
      [t('first'), metric(b.first)], [t('tail'), metric(b.tail)],
      [t('success'), `${b.ok} / ${b.count}`], [t('emptyResults'), String(b.empty)]]),
    facts([[t('testDate'), reference.date], [t('hardware'), reference.hardware[locale]],
      [t('dataset'), reference.dataset], ['SHA256', reference.manifest_sha256]], 'reference-facts'),
    node('p', t('benchmarkHelp'), 'small'),
  ]);
}
function invalidate() {
  environmentSizes.clear(); renderCatalog(); renderSteps();
}
function selection() {
  const draft = draftSettings();
  return {models:[...selected], device:$('backend').value, include_environments:$('includeEnvironments').checked, recipes:draft.recipes, target:draft.target};
}
function targetValue() {
  const key = $('targetPlatform').value;
  if (!key) return null;
  return {os:key.startsWith('windows') ? 'win32' : 'linux', arch:key.endsWith('arm64') ? 'aarch64' : 'x86_64',
    python:'3.12', implementation:'cpython', libc:key.startsWith('linux') ? ['glibc','2.36'] : ['','']};
}
function targetLabel(target) {
  if (!target) return t('selectTarget');
  const system = target.os === 'win32' ? 'Windows' : 'Linux';
  const arch = target.arch === 'aarch64' ? 'ARM64' : 'x64';
  return `${system} ${arch} · Python ${target.python}`;
}
function draftSettings() {
  let recipes; try { recipes = JSON.parse($('recipes').value); } catch { throw Error('Invalid recipe JSON'); }
  return {target:targetValue(), network:{hf_endpoint:$('hfEndpoint').value, index_url:$('indexUrl').value, torch_index:$('torchIndex').value,
    connection:$('connectionMode').value, proxy:$('connectionMode').value === 'proxy' ? $('proxy').value : ''},
    mirror:$('mirror').value, hf_source:$('hfSource').value, torch_source:$('torchSource').value, recipes,
    work_directory:$('workDirectory').value, export_directory:$('targetDirectory').value};
}
function sourceControls() {
  $('proxy').disabled = $('connectionMode').value !== 'proxy';
  $('indexUrl').disabled = $('mirror').value !== 'custom';
  if ($('indexUrl').disabled) $('indexUrl').value = sources.pypi.find(item => item.id === $('mirror').value)?.url || 'https://pypi.org/simple';
  $('hfEndpoint').disabled = $('hfSource').value !== 'custom';
  if ($('hfEndpoint').disabled) $('hfEndpoint').value = sources.hf.find(item => item.id === $('hfSource').value)?.url || 'https://huggingface.co';
  $('torchIndex').disabled = $('torchSource').value !== 'custom';
  if ($('torchIndex').disabled) $('torchIndex').value = $('torchSource').value === 'auto' ? '' : 'https://download.pytorch.org/whl/' + $('torchSource').value;
  for (const id of ['mirror','hfSource']) {
    $(id + 'Value').textContent = $(id).selectedOptions[0]?.textContent || t('custom');
    for (const radio of $(id + 'Options').querySelectorAll('input')) radio.checked = radio.value === $(id).value;
  }
}
function sourceOptions() {
  for (const [group, id] of [['pypi','mirror'],['hf','hfSource']]) {
    const value = $(id).value;
    $(id).replaceChildren(...sources[group].map(item => new Option(item[locale], item.id)), new Option(t('custom'), 'custom'));
    $(id).value = value || 'official';
    // Native radios provide selection, arrow keys and screen-reader semantics.
    // Update labels in place so arriving RTTs and language changes retain focus.
    for (const option of $(id).options) {
      let radio = [...$(id + 'Options').querySelectorAll('input')].find(input => input.value === option.value);
      if (!radio) {
        const row = node('label', undefined, 'source-option');
        radio = node('input'); radio.type = 'radio'; radio.name = id + 'Choice'; radio.value = option.value;
        radio.onchange = () => { if (radio.checked) { $(id).value = radio.value; $(id).dispatchEvent(new Event('change')); } };
        row.append(radio, node('span', '', 'source-name'), node('span', '', 'source-rtt'));
        // The initial untranslated/empty catalog already contains Custom.
        // Insert arriving presets before it without moving any focused row.
        const custom = $(id + 'Options').querySelector('input[value="custom"]')?.parentElement;
        $(id + 'Options').insertBefore(row, custom || null);
      }
      radio.parentElement.querySelector('.source-name').textContent = option.textContent;
    }
    renderSourceResults(group);
  }
  sourceControls();
}
function stopProbe() {
  clearTimeout(probeTimer); probeTimer = null;
  clearTimeout(probeDeadlineTimer); probeDeadlineTimer = null; probeTransaction = null;
  ++probeEpoch; probeController?.abort(); probeController = null;
}
function renderSourceResults(group) {
  const id = group === 'pypi' ? 'mirror' : 'hfSource';
  for (const radio of $(id + 'Options').querySelectorAll('input')) {
    const result = sourceResults[group].get(radio.value), rtt = result?.rtt_ms;
    const label = radio.parentElement.querySelector('.source-rtt');
    label.textContent = radio.value === 'custom' ? t('notProbed') :
      !result ? '' : Number.isFinite(rtt) ? `${rtt} ms` : t('unreachable');
    label.dataset.tone = !result ? 'neutral' : !Number.isFinite(rtt) ? 'red' :
      rtt <= 100 ? 'green' : rtt <= 300 ? 'yellow' : rtt <= 800 ? 'orange' : 'red';
  }
}
function networkChanged() {
  closeSources();
  for (const group of ['pypi','hf']) { sourceResults[group].clear(); renderSourceResults(group); }
}
function closeSources() {
  stopProbe();
  for (const id of ['pypiPicker','hfPicker']) $(id).open = false;
}
function finishProbe(transaction, failed = false) {
  if (transaction !== probeTransaction) return;
  stopProbe();
  if (failed) notice(t('probeFailed'), true, $(transaction.group + 'Picker'));
}
async function measureSources(group, transaction = null) {
  if (!transaction) {
    stopProbe();
    transaction = {epoch:probeEpoch, group, attempts:0, deadline:performance.now() + probeBudgetMs};
    probeTransaction = transaction;
    probeDeadlineTimer = setTimeout(() => finishProbe(transaction, true), probeBudgetMs);
  }
  if (transaction !== probeTransaction) return;
  const epoch = transaction.epoch, picker = $(group + 'Picker');
  if (!picker.open || document.hidden || !hostVisible || $('network').hidden || stopped) {
    finishProbe(transaction); return;
  }
  if (performance.now() >= transaction.deadline || transaction.attempts >= probeMaxAttempts) {
    finishProbe(transaction, true); return;
  }
  transaction.attempts++;
  probeController = new AbortController();
  try {
    const data = await api('/api/source-latency','POST',{group, network:draftSettings().network},probeController.signal);
    if (epoch !== probeEpoch || !picker.open) return;
    if (performance.now() >= transaction.deadline) { finishProbe(transaction, true); return; }
    for (const result of data.sources) {
      if (sources[group].some(item => item.id === result.id)) sourceResults[group].set(result.id, result);
    }
    renderSourceResults(group);
    finishProbe(transaction);
  } catch (error) {
    if (epoch !== probeEpoch || error.name === 'AbortError') return;
    // Admission is not a reservation: other windows may win the next slot.
    // Recover within this opening's deadline/request budget, never after success.
    if (error.status === 429 && transaction.attempts < probeMaxAttempts && Number.isFinite(error.retryAfter) &&
        error.retryAfter >= 1 && error.retryAfter <= 30) {
      // Positive jitter separates competing windows without retrying too early.
      const delay = error.retryAfter * 1000 + 50 + Math.random() * 150;
      if (performance.now() + delay < transaction.deadline) {
        probeTimer = setTimeout(() => {
          if (epoch !== probeEpoch) return;
          probeTimer = null;
          measureSources(group, transaction);
        }, delay);
      } // Otherwise the deadline timer ends this transaction without another request.
    } else {
      // Retain observations; admission/transport failure is not destination failure.
      finishProbe(transaction, true);
    }
  } finally {
    if (epoch === probeEpoch) probeController = null;
  }
}
for (const group of ['pypi','hf']) $(group + 'Picker').addEventListener('toggle', () => {
  if ($(group + 'Picker').open) {
    const other = group === 'pypi' ? 'hf' : 'pypi'; $(other + 'Picker').open = false;
    measureSources(group);
  } else if (!['pypi','hf'].some(name => $(name + 'Picker').open)) stopProbe();
});
document.addEventListener('visibilitychange', () => {
  if (document.hidden) { closeSources(); stopSounds(); soundRebaseline = true; }
});
document.addEventListener('keydown', event => {
  if (event.key === 'Escape') {
    const picker = document.activeElement?.closest('.source-picker');
    closeSources(); picker?.querySelector('summary').focus();
  }
});
// Collapse after the target's click: closing on pointerdown can move a button
// under the pointer before pointerup and swallow its navigation action.
document.addEventListener('click', event => { if (!event.target.closest('.source-picker')) closeSources(); });
function settingsState() {
  let dirty = true;
  const stable = value => JSON.stringify(value, (_, v) => v && !Array.isArray(v) && typeof v === 'object' ? Object.fromEntries(Object.entries(v).sort(([a],[b]) => a.localeCompare(b))) : v);
  try { dirty = stable(draftSettings()) !== stable(savedSettings); } catch {}
  $('settingsState').textContent = t(dirty ? 'unsaved' : 'saved');
  validateTarget();
  $('selectedTarget').textContent = targetLabel(targetValue());
}
function restoreSettings() {
  networkChanged();
  if (!savedSettings) return;
  for (const [id, key] of [['mirror','mirror'],['hfSource','hf_source'],['torchSource','torch_source'],['targetDirectory','export_directory']]) $(id).value = savedSettings[key] || savedSettings.work_directory;
  for (const [id, key] of [['hfEndpoint','hf_endpoint'],['indexUrl','index_url'],['torchIndex','torch_index'],['proxy','proxy']]) $(id).value = savedSettings.network[key];
  const target = savedSettings.target;
  $('targetPlatform').value = target ? `${target.os === 'win32' ? 'windows' : 'linux'}-${target.arch === 'aarch64' ? 'arm64' : 'amd64'}` : '';
  $('connectionMode').value = savedSettings.network.connection || 'direct';
  $('recipes').value = JSON.stringify(savedSettings.recipes, null, 2);
  $('directory').textContent = savedSettings.work_directory;
  $('workDirectory').value = savedSettings.work_directory;
  $('workDirectory').disabled = !defaultsMode;
  $('targetPlatform').disabled = embedded;
  $('hostTargetHelp').hidden = !embedded;
  sourceControls(); settingsState(); renderSteps();
}
function renderCatalog() {
  const focused = $('products').contains(document.activeElement) ? document.activeElement.closest('[data-model]')?.dataset.model : null;
  const cartFocus = [...$('cart').querySelectorAll('button')].indexOf(document.activeElement);
  const query = $('search').value.toLowerCase(), category = $('category').value, language = $('languageFilter').value;
  $('products').replaceChildren();
  const families = new Map(catalog.map(item => [item.id, [item]]));
  for (const [family, adapters] of families) {
    const matches = adapters.filter(m => `${modelTitle(m)} ${m.id} ${m.runtime} ${m.environment.title}`.toLowerCase().includes(query) &&
      (category === 'all' || m.category === category) && (!language || m.languages.codes.includes(language)));
    if (!matches.length) continue;
    const item = matches.find(m => selected.has(m.id)) || matches.find(m => m.id === variants.get(family)) || matches.find(m => m.id === family) || matches[0];
    const chosen = selected.has(item.id), card = node('article', undefined, 'card' + (chosen ? ' selected' : ''));
    card.dataset.model = item.id; card.dataset.category = item.category;
    const heading = node('div', undefined, 'model-heading'), identity = node('div');
    const title = node('h3'); title.append(resourceLabel('model', modelTitle(item)));
    identity.append(title);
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
    if (item.benchmark) card.append(facts([[`CER · ${lang('zh')}`, metric(item.benchmark.CER, true)], [`WER · ${lang('en')}`, metric(item.benchmark.WER, true)], ['RTF', metric(item.benchmark.RTF, false, 3)]], 'score-strip'));
    if (!item.benchmark) card.append(facts([['CER / WER / RTF', t('unknown')]]));
    card.setAttribute('role', 'button'); card.tabIndex = 0; card.setAttribute('aria-pressed', String(chosen));
    const toggle = () => { if (chosen) selected.delete(item.id); else selected.add(item.id); invalidate(); };
    card.onclick = toggle;
    card.onkeydown = event => { if (['Enter',' '].includes(event.key)) { event.preventDefault(); toggle(); } };
    $('products').append(card);
  }
  if (!$('products').children.length) $('products').append(node('p', t('noResults')));
  $('cartCount').textContent = selected.size; $('cart').replaceChildren();
  for (const id of selected) {
    const item = catalog.find(m => m.id === id), row = node('article', undefined, 'cart-card');
    const title = node('h3'); title.append(resourceLabel('model', item ? modelTitle(item) : id));
    row.append(title, node('p', id, 'model-id'),
      node('span', t(item.category + 'Badge'), 'tag realtime-' + item.category),
      resourceLabel('environment', item.environment.title), node('strong', size(item.inventory?.download_bytes)),
      action(t('remove'), () => { selected.delete(id); invalidate(); }));
    row.lastChild.setAttribute('aria-label', t('remove') + ' ' + id); $('cart').append(row);
  }
  if (!selected.size) $('cart').append(node('p', t('empty')));
   $('review').disabled = !selected.size || !targetValue();
  renderSteps();
  if (focused) $('products').querySelector(`[data-model="${CSS.escape(focused)}"]`)?.focus({preventScroll:true});
  if (cartFocus >= 0) {
    const controls = [...$('cart').querySelectorAll('button')];
    (controls[Math.min(cartFocus, controls.length-1)] || $('draftCart')).focus();
  }
  sizeInventories();
}
async function unlockAudio() {
  if (!soundEnabled || document.hidden || !hostVisible) return false;
  try {
    if (!audio) {
      audio = new (window.AudioContext || window.webkitAudioContext)();
      audio.onstatechange = () => { if (audio.state !== 'running') stopSounds(); };
    }
    await audio.resume(); return soundEnabled && audio.state === 'running';
  } catch { return false; }
}
function stopSounds() {
  for (const {oscillator,gain} of sounding) {
    oscillator.stop(); oscillator.disconnect(); gain.disconnect();
  }
  sounding.clear();
}
function beep(kind) {
  if (!soundEnabled || document.hidden || !hostVisible || !audio || audio.state !== 'running') return false;
  stopSounds(); // Latest event replaces unfinished audio; never build a backlog.
  scheduleSound(audio, kind);
  return true;
}
function scheduleSound(context, kind) {
  for (const [frequency,offset,duration] of soundPatterns[kind]) {
    const oscillator = context.createOscillator(), gain = context.createGain();
    const start = context.currentTime + offset, end = start + duration;
    oscillator.frequency.value = frequency;
    gain.gain.setValueAtTime(0, start);
    gain.gain.linearRampToValueAtTime(.045, start + .04);
    gain.gain.linearRampToValueAtTime(0, end);
    oscillator.connect(gain); gain.connect(context.destination);
    const voice = {oscillator,gain}; sounding.add(voice);
    oscillator.onended = () => { oscillator.disconnect(); gain.disconnect(); sounding.delete(voice); };
    oscillator.start(start); oscillator.stop(end);
  }
}
function renderSound() {
  $('sound').textContent = t(soundEnabled ? 'disableSound' : 'enableSound');
  $('sound').setAttribute('aria-pressed', String(soundEnabled));
}
$('sound').onclick = () => {
  soundEnabled = !soundEnabled; renderSound();
  if (soundEnabled) unlockAudio(); else stopSounds();
};
function resourceIcon(kind) {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('viewBox', '0 0 24 24'); svg.setAttribute('aria-hidden', 'true');
  svg.setAttribute('class', 'resource-icon ' + kind);
  const path = document.createElementNS(svg.namespaceURI, 'path');
  path.setAttribute('d', kind === 'model'
    ? 'M12 3 3 8l9 5 9-5-9-5ZM3 8v9l9 5 9-5V8M12 13v9'
    : 'M4 4h16v6H4zM4 14h16v6H4zM7 7h1M7 17h1M12 7h5M12 17h5');
  svg.append(path); return svg;
}
function resourceLabel(kind, text) {
  const el = node('span', undefined, 'resource-label');
  el.dataset.kind = kind; el.append(resourceIcon(kind), node('span', text)); return el;
}
function stageOf(job) {
  return job.stage || (job.status === 'ready' ? 'complete' : job.phase === 'packaging' ? 'packaging' : job.plan.prepared ? 'download' : 'verification');
}
function stageTrack(job) {
  const track = node('ol', undefined, 'stage-track'), stage = stageOf(job);
  const labels = ['detailsStage','verifyStage','downloadStage',job.auto_import ? 'packagingStage' : 'packageStage', ...(job.auto_import ? ['importStage'] : [])];
  const current = {verification:1, download:2, packaging:3, import:4, complete:labels.length}[stage] ?? 1;
  labels.forEach((label, index) => {
    const item = node('li', undefined, index < current ? 'done' : index === current ? 'current' : '');
    if (index === current) item.setAttribute('aria-current', 'step');
    const button = action(t(label), () => { activeJobId = job.id; detailStage = index; renderJobDetail(); tab('jobDetail'); });
    button.dataset.control = `stage-${index}-${job.id}`;
    button.addEventListener('click', () => {
      if (!$('jobDetail').hidden) $('jobBody').querySelector(`[data-control="${button.dataset.control}"]`)?.focus({preventScroll:true});
    });
    button.setAttribute('aria-pressed', String(index === (detailStage ?? Math.min(current, labels.length - 1))));
    item.append(node('span', index < current ? '✓' : String(index + 1), 'stage-dot'), button);
    track.append(item);
  });
  return track;
}
function componentRows(job) {
  const components = new Map();
  for (const model of job.plan.models) components.set('models:' + model.id,
    {name:model.id, title:model.title, group:'models', state:'pending', bytes:model.inventory?.download_bytes});
  for (const group of job.plan.environments) for (const file of group.files || []) components.set(group.id + ':' + file.name,
    {name:file.name, group:group.id, version:file.version, state:'pending', bytes:file.bytes});
  for (const [key, value] of Object.entries(job.components || {})) components.set(key, {...components.get(key), ...value});
  return [...components.values()];
}
function componentState(job, component) {
  if (job.status === 'ready') return 'ready';
  if (['cancelled','error','paused','stopped'].includes(job.status) && !['ready','cached','error'].includes(component.state)) return job.status;
  return component.state;
}
function meter(state, received, total, label) {
  const progress = node('progress'); progress.max = 100; progress.setAttribute('aria-label', label);
  if (['ready','cached'].includes(state)) progress.value = 100;
  else if (total > 0) progress.value = Math.min(100, (received || 0) / total * 100);
   else if (!['running','checking','preparing','downloading','retrying','building','verifying','importing'].includes(state)) progress.value = 0;
  return progress;
}
function jobProgress(job) {
  const wrap = node('div', undefined, 'job-progress'), stage = stageOf(job);
  const verified = Object.values(job.verification || {}), components = componentRows(job);
  const terminal = ['error','cancelled','paused','stopped'].includes(job.status);
  let text = t('queued');
  if (job.status === 'ready') text = t(job.import_result ? 'imported' : job.export_path ? 'finished' : 'ready');
  else if (job.status !== 'queued') {
    if (stage === 'verification') text = `${t('verifiedItems')} · ${verified.filter(item => item.state === 'ready').length} / ${verified.length || '—'}`;
    else if (stage === 'packaging') text = `${t(job.auto_import ? 'packagingStage' : 'packageStage')} · ${size(job.received)} / ${size(job.total)}`;
    else if (stage === 'import') text = t('importWaiting');
    else text = `${t('downloadedItems')} · ${components.filter(item => ['ready','cached'].includes(item.state)).length} / ${components.length}`;
  }
  wrap.append(node('p', text, 'progress-summary'));
  // The byte counter describes the current operation, never a fictitious overall percentage.
  if (job.status !== 'ready' && job.status !== 'queued') {
    wrap.append(node('p', `${terminal ? t('stoppedProgress') : t(job.phase)}${job.item ? ' · ' + job.item : ''}`, 'small current-item'));
    wrap.append(meter(terminal ? job.status : job.state || 'running', job.received, stage === 'import' ? 0 : job.total, t('stageProgress')));
    if (stage === 'download' && job.total > 0) wrap.append(node('p', `${t('transferProgress')} · ${size(job.received)} / ${size(job.total)}`, 'small'));
  }
  return wrap;
}
function resourceCounts(job) {
  const row = node('div', undefined, 'resource-counts');
  row.append(resourceLabel('model', `${job.plan.models.length} ${t('modelsCount')}`),
    resourceLabel('environment', `${job.plan.environments.length} ${t('envCount')}`));
  return row;
}
let renderedJobs = '';
function captureTaskFocus(root) {
  const active = document.activeElement;
  if (!document.hasFocus() || !root.contains(active) || !active.getClientRects().length || !active.dataset.control) return null;
  return {job:active.closest('[data-job]')?.dataset.job, control:active.dataset.control};
}
function restoreTaskFocus(root, focused, fallback) {
  if (!focused || !document.hasFocus()) return;
  // Only repair the synchronous removal of a focused task node, never move
  // focus from an editor, another view, or the embedding administration page.
  if (document.activeElement !== document.body && !root.contains(document.activeElement)) return;
  const scope = root.dataset.job === focused.job ? root : root.querySelector(`[data-job="${CSS.escape(focused.job)}"]`);
  const find = identity => scope?.querySelector(`[data-control="${CSS.escape(identity)}"]`);
  const operation = focused.control.slice(0, -(focused.job.length + 1));
  const next = {pause:'resume', resume:'pause', stop:'retry', retry:'pause'}[operation];
  const candidates = [find(focused.control), next && find(next + '-' + focused.job),
    scope?.querySelector('.job-select'), scope?.querySelector('.stage-track button[aria-pressed="true"]'), fallback];
  const target = candidates.find(item => item && !item.disabled && item.getClientRects().length);
  target?.focus({preventScroll:true});
}
function renderJobs() {
  const downloads = jobs.filter(job => job.kind !== 'preparation');
  const signature = JSON.stringify([downloads, locale, $('jobFilter').value, [...operationMessages]]);
  if (signature === renderedJobs) return;
  renderedJobs = signature;
  const focused = captureTaskFocus($('jobs'));
  $('orderCount').textContent = downloads.length; $('jobs').replaceChildren();
  $('jobStats').replaceChildren(facts([[t('allJobs'), downloads.length],
    [t('activeJobs'), downloads.filter(job => ['queued','running'].includes(job.status)).length],
    [t('ready'), downloads.filter(job => job.status === 'ready').length],
    [t('error'), downloads.filter(job => job.status === 'error').length]], 'task-counts'));
  const filter = $('jobFilter').value;
  for (const job of [...downloads].reverse()) {
    if (filter === 'active' ? !['queued','running'].includes(job.status) : filter !== 'all' && job.status !== filter) continue;
    const el = node('article', undefined, 'job'); el.dataset.job = job.id; el.dataset.status = job.status;
    const head = action('', () => {
      activeJobId = job.id; detailStage = null; renderJobDetail(); tab('jobDetail');
      $('jobBody').querySelector('.stage-track button[aria-pressed="true"]')?.focus({preventScroll:true});
    }, 'job-select job-head');
    head.dataset.control = 'open-' + job.id;
    const title = job.plan.models.map(modelTitle).join(' · ');
    head.setAttribute('aria-label', t('viewTask') + ' · ' + title);
    head.append(node('h3', title), node('span', t(job.status) + (job.status === 'running' ? ' · ' + t(job.state === 'retrying' ? 'retrying' : job.phase) : ''), 'status-badge ' + job.status));
    el.append(head, resourceCounts(job), stageTrack(job), jobProgress(job));
    showExport(el, job);
    if (job.error) el.append(node('p', job.error, 'error'));
    el.append(node('code', job.id), node('p', targetLabel(job.plan.target), 'small'));
    jobActions(el, job);
    $('jobs').append(el);
  }
  if (!$('jobs').children.length) $('jobs').append(node('p', t(downloads.length ? 'noMatchingJobs' : 'noJobs'), 'empty-state'));
  renderJobDetail(); renderSteps();
  restoreTaskFocus($('jobs'), focused, $('newTask'));
}
function showExport(el, job) {
  if (job.status !== 'ready' || job.kind === 'preparation') return;
  if (!job.export_path) { el.append(node('p', t('missingExport'), 'error')); return; }
  const box = node('div', undefined, 'export-location');
  const code = node('code', job.export_path), controls = node('div', undefined, 'actions');
  const feedback = node('span', '', 'small'); feedback.setAttribute('role', 'status');
  for (const [label, value] of [['copyPath', job.export_path], ['copyDirectory', job.export_directory]]) {
    const copy = action(t(label), async () => {
      let copied = false;
      try { await navigator.clipboard.writeText(value); copied = true; }
      catch {
        // Plain HTTP or a denied clipboard permission: keep a manual selection.
        const range = document.createRange(), selection = window.getSelection();
        range.selectNodeContents(code); range.setEnd(code.firstChild, value.length);
        selection.removeAllRanges(); selection.addRange(range);
        try { copied = document.execCommand('copy'); } catch { /* manual copy */ }
      }
      feedback.textContent = copied ? `${t(label)} · ${t('copied')}` : t('manualCopy');
    });
    copy.dataset.control = label + '-' + job.id;
    controls.append(copy);
  }
  controls.append(feedback);
  box.append(node('strong', t('exportedFile')), code, controls, node('p', t('importHint'), 'small'));
  el.append(box);
}
function jobActions(el, job) {
  const message = operationMessages.get(job.id);
  if (message) {
    const feedback = node('p', message.text, 'operation-message' + (message.error ? ' error' : ''));
    feedback.setAttribute('role','status'); el.append(feedback);
  }
  const controls = node('div', undefined, 'actions');
  const control = operation => {
    const button = action(t(operation), async () => { await unlockAudio(); await api('/api/jobs/' + job.id + '/' + operation, 'POST', {}); if (operation === 'delete') beep('attention'); await refresh(); });
    button.dataset.control = operation + '-' + job.id; controls.append(button);
  };
  if (job.status === 'ready' && job.export_path) {
    if (embedded && !job.import_result) {
      const button = action(t('importLocal'), async () => {
        await api('/api/jobs/' + job.id + '/import', 'POST', {});
        notice(t('importStarted'));
      });
      button.dataset.control = 'import-' + job.id; el.append(button);
    } else if (!embedded) {
      const link = node('a', t('download'), 'button'); link.href = '/api/jobs/' + job.id + '/export'; link.download = '';
      link.dataset.control = 'export-' + job.id;
      el.append(link);
    }
    if (job.result) el.append(node('p', exact(job.result.bytes)));
  }
  if (['queued','running','paused'].includes(job.status)) {
    control(job.status === 'paused' ? 'resume' : 'pause'); control('stop');
  }
  if (['stopped','error','cancelled'].includes(job.status)) control('retry');
  if (job.status === 'error') {
    el.append(node('p', t('retryHelp'), 'small'));
    const settings = action(t('settingsLink'), () => openView('settings'));
    settings.dataset.control = 'settings-' + job.id;
    const replacement = action(t('replacement'), async () => {
        const models = job.plan.models.map(model => model.id);
        await openView('new', null, null, models);
        $('includeEnvironments').checked = job.plan.environments.length > 0;
        // A replacement carries the original target; a plain New task uses defaults.
        const devices = job.plan.models.map(model => model.device).filter(Boolean);
        if (devices.length && models.length === selected.size) {
          $('backend').value = devices.includes('cuda') ? 'cuda' : 'cpu';
          $('backend').onchange();
        }
        if (models.length !== selected.size) notice(t('legacySelection'), true, $('network'));
      });
    replacement.dataset.control = 'replacement-' + job.id;
    controls.append(settings, replacement);
  }
  control('delete'); el.append(controls);
}
function verificationPanel(job) {
  const passed = job.plan.prepared, panel = details(t('verificationResult'), []);
  panel.className = 'verification-panel'; panel.dataset.detail = 'verification';
  panel.open = true;
  panel.append(node('p', t(passed ? 'verificationPassed' : 'verificationPending'), passed ? 'success' : 'small'));
  const inventorySize = bytes => Number.isFinite(bytes) ? size(bytes) : t('unknownSize');
  if (passed) panel.append(facts([[t('modelBytes'), inventorySize(job.plan.model_download_bytes)],
    [t('environmentBytes'), inventorySize(job.plan.environment_download_bytes)], [t('total'), inventorySize(job.plan.download_bytes)]]));
  const entries = Object.values(job.verification || {});
  if (entries.length) {
    const wrap = node('div', undefined, 'verification-table'), table = node('table'), head = node('thead'), row = node('tr'), body = node('tbody');
    for (const key of ['name','version','exactBytes','state']) row.append(node('th', t(key)));
    head.append(row);
    for (const item of entries) {
      const tr = node('tr'), identity = node('td'); tr.dataset.state = item.state;
      identity.append(resourceLabel(item.group === 'models' ? 'model' : 'environment', item.name));
      tr.append(identity, node('td', item.version || '—'), node('td', inventorySize(item.bytes)), node('td', t(item.state === 'ready' ? 'verified' : item.state)));
      body.append(tr);
    }
    table.append(head, body); wrap.append(table); panel.append(wrap);
  }
  for (const model of job.plan.models) if (model.inventory) {
    const sources = [...new Set(model.inventory.files.map(file => safeSource(file.source || file.url)).filter(value => value !== '—'))];
    const repository = model.repository.includes('://') ? safeSource(model.repository) : model.repository;
    const isModelScope = model.runtime === 'funasr' || !model.repository;
    const item = details(modelTitle(model), [facts([[t('source'), [repository, model.inventory.kind === 'cached' ? safeSource('cache') : '', ...sources].filter(Boolean).join(' · ')],
      [isModelScope ? 'ModelScope' : 'HF endpoint', isModelScope ? 'https://modelscope.cn' : safeSource(job.network?.hf_endpoint)],
      [t('version'), model.inventory.files[0]?.revision || model.revision]]), filesTable(model.inventory.files)]); item.dataset.detail = 'files-' + model.id; panel.append(item);
  }
  for (const group of job.plan.environments) if (group.files) {
    const sources = [...new Set(group.files.map(file => safeSource(file.source || file.url)))].join(' · ');
    const item = details(group.title || group.recipe.engine, [facts([[t('source'), sources], [t('backend'), group.recipe.device]]), filesTable(group.files)]); item.dataset.detail = 'files-' + group.id; panel.append(item);
  }
  panel.append(node('p', t('shared'), 'small')); return panel;
}
function componentCard(job, component) {
  const item = node('div', undefined, 'component'), state = componentState(job, component), total = component.total || component.bytes;
  item.dataset.component = `${component.group}:${component.name}`; item.dataset.state = state;
  const head = node('div', undefined, 'component-head');
  head.append(node('strong', component.group === 'models' ? modelTitle(component) : component.title || component.name), node('span', t(state === 'pending' && job.plan.prepared ? 'transferPending' : state), 'status-badge ' + state));
  item.append(head);
  if (component.version) item.append(node('p', component.version, 'small'));
  item.append(meter(state, component.received, total, component.name),
    node('p', Number.isFinite(total) ? `${size(['ready','cached'].includes(state) ? total : component.received || 0)} / ${size(total)}` : t('unknownSize'), 'small'));
  return item;
}
function renderJobDetail() {
  const job = jobs.find(item => item.id === activeJobId), el = $('jobBody');
  const focused = captureTaskFocus(el);
  if (!job) { el.replaceChildren(); delete el.dataset.job; restoreTaskFocus(el, focused, $('backJobs')); return; }
  const expanded = new Map([...el.querySelectorAll('details[data-detail]')].map(item => [item.dataset.detail, item.open]));
  const sameJob = el.dataset.job === job.id; el.dataset.job = job.id;
  el.replaceChildren(node('h2', job.id),
    node('p', `${t(job.status)} · ${targetLabel(job.plan.target)}`));
  if (job.created_at) el.append(node('p', `${t('created')} · ${new Date(job.created_at * 1000).toLocaleString(locale)}`, 'small'));
  el.append(resourceCounts(job), stageTrack(job), jobProgress(job));
  showExport(el, job);
  if (job.error) el.append(node('p', job.error, 'error'));
  const stage = detailStage ?? ({verification:1, download:2, packaging:3, import:4, complete:job.auto_import ? 4 : 3}[stageOf(job)] ?? 1);
  if (stage === 0) {
    el.append(node('h3', t('snapshot')), facts([[t('pypi'), safeSource(job.network?.index_url)],
      [t('hfSource'), safeSource(job.network?.hf_endpoint)], [t('torchIndex'), safeSource(job.network?.torch_index)],
      [t('connectionMode'), t({proxy:'explicitProxy',environment:'environmentProxy'}[job.network?.connection] || 'direct')]]));
    for (const model of job.plan.models) el.append(node('h3', modelTitle(model)), facts([[t('model'), model.id], [t('environment'), model.runtime]]));
  }
  if (stage === 1) el.append(verificationPanel(job));
  if (stage === 2) {
  el.append(node('h3', t('resourceProgress')));
  const components = componentRows(job), models = node('section', undefined, 'resource-group');
  models.append(resourceLabel('model', t('model')));
  for (const component of components.filter(item => item.group === 'models')) models.append(componentCard(job, component));
  el.append(models);
  for (const group of job.plan.environments) {
    const rows = components.filter(item => item.group === group.id), section = node('section', undefined, 'resource-group');
    section.append(resourceLabel('environment', `${t('environment')} · ${group.title || group.recipe.engine}`),
      node('p', `${group.recipe.device.toUpperCase()} · ${group.models.join(', ')}`, 'small'),
      node('p', `${t('downloadedItems')} · ${rows.filter(item => ['ready','cached'].includes(componentState(job, item))).length} / ${rows.length || '—'}`));
    if (!rows.length) section.append(node('p', t('unknownSize'), 'small'));
    else {
      const files = details(t('componentProgress'), rows.map(item => componentCard(job, item)));
      files.dataset.detail = group.id; files.open = true; section.append(files);
    }
    el.append(section);
  }
  }
  if (stage === 3) {
    el.append(node('h3', t(job.auto_import ? 'packagingStage' : 'packageStage')));
    if (job.status !== 'ready' && job.export_directory) el.append(node('p', t('targetDirectory')), node('code', job.export_directory));
    if (job.status === 'ready') for (const runtime of job.result?.runtimes || []) el.append(node('p', `${runtime.model} · ${runtime.provider || ''} ${t(runtime.status)}`));
  }
  if (stage === 4) {
    el.append(node('h3', t('importStage')), node('p', t(job.import_result ? 'imported' : 'importPending')));
    if (job.import_result) {
      const result = job.import_result;
      for (const model of result.models || []) el.append(resourceLabel('model', model.id), node('p', t(model.status)));
      for (const environment of result.environments || []) el.append(resourceLabel('environment', environment.name));
      for (const runtime of result.runtimes || []) el.append(node('p', `${runtime.model} · ${runtime.provider} · ${t(runtime.status)}`));
    } else if (job.stage === 'import' && job.status === 'running') el.append(node('p', t('importWaiting')));
  }
  jobActions(el, job);
  const directory = details(t('taskDirectory'), [node('code', job.directory || '—')]); directory.dataset.detail = 'directory'; el.append(directory);
  if (job.status === 'ready' && job.export_path && job.result?.sha256) el.append(node('code', 'SHA-256 ' + job.result.sha256));
  if (sameJob) for (const item of el.querySelectorAll('details[data-detail]')) if (expanded.has(item.dataset.detail)) item.open = expanded.get(item.dataset.detail);
  restoreTaskFocus(el, focused, $('backJobs'));
}
async function refresh(initial = false, signal) {
  if (signal?.aborted) throw new DOMException('Refresh superseded', 'AbortError');
  if (stopped) return;
  if (signal && polling?.signal !== signal) polling?.controller.abort();
  if (polling && !polling.controller.signal.aborted) return polling.task;
  const controller = new AbortController(), abort = () => controller.abort(signal.reason);
  signal?.addEventListener('abort', abort, {once:true});
  if (signal?.aborted) abort();
  const owner = {controller, signal};
  const task = (async () => {
    const started = performance.now();
    jobs = (await api('/api/jobs', 'GET', undefined, controller.signal)).jobs;
    $('latency').textContent = `${Math.round(performance.now() - started)} ms`;
    const sounds = new Set();
    for (const job of jobs) if (job.kind !== 'preparation') {
      const state = job.status;
      const previous = notified.get(job.id);
      notified.set(job.id, state);
      const kind = {ready:'success',error:'error',paused:'attention',stopped:'attention',running:'start'}[state];
      if (!initial && !soundRebaseline && previous && previous !== state && kind) sounds.add(kind);
    }
    // One cue per refresh; important outcomes take precedence over starts.
    const kind = ['error','success','attention','start'].find(value => sounds.has(value));
    if (kind) beep(kind);
    if (!document.hidden && hostVisible) soundRebaseline = false;
    renderJobs();
  })();
  owner.task = task; polling = owner;
  try { await task; }
  catch (error) { if (polling === owner) $('latency').textContent = '— ms'; throw error; }
  finally {
    signal?.removeEventListener('abort', abort);
    if (polling === owner) polling = null;
  }
}
function renderConfirmation() {
  $('confirmationBody').replaceChildren(facts([[t('targetPlatform'), targetLabel(targetValue())],
    [t('backend'), $('backend').value.toUpperCase()],
    [t('targetDirectory'), $('targetDirectory').value], [t('pypi'), $('indexUrl').value],
    [t('hfSource'), $('hfEndpoint').value], [t('torchIndex'), $('torchIndex').value || t('automatic')],
    [t('workDirectory'), $('workDirectory').value],
    [t('connectionMode'), t({direct:'direct',proxy:'explicitProxy',environment:'environmentProxy'}[$('connectionMode').value])],
    ...($('connectionMode').value === 'proxy' ? [[t('proxy'), safeSource($('proxy').value)]] : [])]));
  for (const id of selected) {
    const item = catalog.find(item => item.id === id);
    const device = item?.execution.devices.includes($('backend').value) ? $('backend').value : 'cpu';
    $('confirmationBody').append(node('p', `${item ? modelTitle(item) : id} · ${device.toUpperCase()}`));
  }
  $('confirmTask').disabled = !selected.size || !targetValue();
}
$('review').onclick = () => { if (validateTarget(true)) tab('confirmation'); };
$('confirmTask').onclick = () => perform($('confirmTask'), async () => {
  if ($('includeEnvironments').checked && !hasWheel) throw Error(t('wheelMissing'));
  await unlockAudio();
  const draft = draftSettings();
  const job = await api('/api/jobs', 'POST', {selection:selection(), network:draft.network, export_directory:draft.export_directory, auto_import:embedded});
  notified.set(job.id, job.status);
  activeJobId = job.id; jobs.push(job); renderJobs(); wizardStarted = false; suspendedDraft = null; $('wizardNav').hidden = true; tab('orders');
});
$('quit').onclick = () => perform($('quit'), async () => {
  if (embedded) { parent.document.getElementById('tab-offline').click(); return; }
  if (!confirm(t('quitConfirm'))) return;
  await api('/api/quit', 'POST', {}); stopped = true;
  for (const el of document.querySelectorAll('button,input,select,textarea')) el.disabled = true;
  closeSources(); stopSounds(); pageConnection.close(t('closed'));
  setTimeout(() => window.close(), 2000);
});
for (const id of ['search','category','languageFilter']) $(id).addEventListener(id === 'search' ? 'input' : 'change', renderCatalog);
$('includeEnvironments').onchange = invalidate;
$('backend').onchange = () => {
  const source = $('torchSource').value;
  if (['cpu','cu124','cu128'].includes(source) && (source === 'cpu') !== ($('backend').value === 'cpu')) {
    $('torchSource').value = 'auto'; sourceControls(); settingsState();
  }
  invalidate();
};
for (const id of ['recipes','hfEndpoint','indexUrl','torchIndex','proxy','targetDirectory','workDirectory']) $(id).oninput = () => { networkChanged(); settingsState(); };
for (const id of ['torchSource','connectionMode','targetPlatform']) $(id).onchange = () => {
  if (id === 'torchSource' && !defaultsMode && ['cpu','cu124','cu128'].includes($('torchSource').value))
    $('backend').value = $('torchSource').value === 'cpu' ? 'cpu' : 'cuda';
  networkChanged(); sourceControls(); settingsState();
};
for (const id of ['mirror','hfSource']) $(id).onchange = () => {
  // Preset selection does not change probe destinations or the connection policy.
  // Keep this opening's pending measurement, observations and keyboard focus.
  sourceControls(); settingsState();
};
$('nextModels').onclick = () => { if (!validateTarget(true)) return; renderCatalog(); tab('catalog'); };
$('backJobs').onclick = () => tab('orders');
$('home').onclick = () => { defaultsMode = false; tab('orders'); };
$('jobFilter').onchange = renderJobs;
$('newTask').onclick = () => perform($('newTask'), () => {
  if (!wizardStarted) return openView('new');
  if (suspendedDraft) {
    for (const [id, value] of suspendedDraft) $(id).value = value;
    suspendedDraft = null; networkChanged(); sourceControls(); settingsState();
  }
  defaultsMode = false; $('workDirectory').disabled = true; $('nextModels').hidden = false; tab(wizardStep);
});
$('defaults').onclick = () => perform($('defaults'), () => openView('settings'));
$('resetSettings').onclick = restoreSettings;
$('saveSettings').onclick = () => perform($('saveSettings'), async () => {
  if (!validateTarget(true)) return;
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
  renderSound();
  const selectedLanguage = $('languageFilter').value;
  $('languageFilter').replaceChildren(new Option(t('allLanguages'), ''));
  for (const code of [...new Set(catalog.flatMap(m => m.languages.codes))].sort((a,b) => lang(a).localeCompare(lang(b), locale))) $('languageFilter').append(new Option(lang(code), code));
  $('languageFilter').value = selectedLanguage; renderCatalog(); renderJobs(); settingsState();
  sourceOptions();
}
$('locale').onchange = () => { locale = $('locale').value; try { localStorage.setItem('downloader-language', locale); } catch {} translate(); };
try { locale = localStorage.getItem('downloader-language') || locale; $('colorMode').value = localStorage.getItem('downloader-mode') || (matchMedia('(prefers-color-scheme:dark)').matches ? 'dark' : 'light'); } catch {}
$('colorMode').onchange = () => { document.documentElement.dataset.mode = $('colorMode').value; try { localStorage.setItem('downloader-mode', $('colorMode').value); } catch {} };
$('colorMode').onchange();
let viewRevision = 0;
async function openView(view, id, stage = null, models = []) {
  const revision = ++viewRevision;
  if (view === 'settings') {
    if (wizardStarted && !defaultsMode && !suspendedDraft) suspendedDraft = [...$('network').querySelectorAll('input,select,textarea')]
      .filter(el => el.id).map(el => [el.id, el.value]);
    const settings = await api('/api/settings');
    if (revision !== viewRevision) return;
    savedSettings = settings; defaultsMode = true; restoreSettings();
    $('wizardNav').hidden = true; $('nextModels').hidden = true; tab('network');
  } else if (view === 'new') {
    const settings = await api('/api/settings');
    if (revision !== viewRevision) return;
    savedSettings = settings; defaultsMode = false; restoreSettings();
    notice('', false, $('network'));
    wizardStarted = true; suspendedDraft = null;
    $('backend').value = /\/cpu\/?$/.test(savedSettings.network.torch_index) ? 'cpu' : 'cuda';
    $('includeEnvironments').checked = true;
    selected = new Set(models.filter(id => catalog.some(item => item.id === id)));
    $('wizardNav').hidden = false; $('nextModels').hidden = false; invalidate(); tab('network');
  } else {
    // A visibility refresh can supersede a poll. Navigation to a known job
    // must not depend on that poll finishing before displaying its details.
    const cached = id && jobs.some(job => job.id === id);
    if (!cached) await refresh();
    if (revision !== viewRevision) return;
    activeJobId = id || null; detailStage = Number.isInteger(stage) && stage >= 0 && stage <= 4 ? stage : null;
    renderJobDetail(); tab(id ? 'jobDetail' : 'orders');
    if (cached) await refresh();
  }
}
if (embedded) {
  const reportHeight = () => requestAnimationFrame(() => {
    if (hostVisible) parent.postMessage({type:'localasr-download-height',
      height:Math.ceil(document.body.getBoundingClientRect().height)}, location.origin);
  });
  window.addEventListener('message', event => {
    if (event.source !== parent || event.origin !== location.origin || event.data?.type !== 'localasr-download-view') return;
    const data = event.data;
    if (Number.isFinite(data.viewportHeight))
      document.documentElement.style.setProperty('--workspace-height', Math.max(240, data.viewportHeight) + 'px');
    if (typeof data.visible === 'boolean') {
      hostVisible = data.visible;
      pageConnection.setVisible(hostVisible);
      if (!hostVisible) { embeddedReads.forEach(c => c.abort()); closeSources(); stopSounds(); soundRebaseline = true; }
    }
    if (['en','zh'].includes(data.locale)) locale = data.locale;
    if (['light','dark'].includes(data.mode)) document.documentElement.dataset.mode = data.mode;
    translate();
    sizeInventories();
    reportHeight();
    if (data.view) openView(data.view, data.id, data.stage, data.models)
      .then(reportHeight).catch(error => notice(error.message, true));
  });
  new ResizeObserver(reportHeight).observe(document.body);
}
document.addEventListener('pointerdown', event => { if (event.isTrusted) unlockAudio(); });
document.addEventListener('keydown', event => { if (event.isTrusted) unlockAudio(); });
translate();
let initialized = false;
pageConnection.start(async signal => {
  if (initialized) { await refresh(false, signal); return; }
  const read = path => api(path, 'GET', undefined, signal);
  const data = await read('/api/catalog'); catalog = data.models; reference = data.benchmark_reference;
  sources = await read('/api/sources'); sourceOptions();
  savedSettings = await read('/api/settings'); restoreSettings();
  hasWheel = data.product_wheel_available; $('version').textContent = data.version; $('directory').textContent = data.work_directory;
  translate(); await refresh(true, signal);
  initialized = true;
  if (embedded) parent.localASRDownloadReady?.();
}, null, 1000);
