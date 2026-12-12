/* Credentials stay in memory. Server text is rendered with textContent, never HTML. */
const $ = id => document.getElementById(id);
const english = Object.fromEntries([...document.querySelectorAll('[data-i]')].map(el => [el.dataset.i, el.textContent]));
Object.assign(english, {
  onlineDownloads:'Downloads', onlineHelp:'Download models and complete environments here, then import directly into this service. Install imported environments in Offline packages and select one before deployment.',
  edit: 'Edit', remove: 'Remove deployment', default: 'Set active', download: 'Download weights',
  installed: 'Weights installed', missing: 'Weights missing', saved: 'Profile saved; active models prepare in the background.',
  current: 'Packaged / local configuration', disconnected: 'Disconnected', deleted: 'Deployment removed',
  failed: 'Request failed', deviceAvailable: 'Device available', deviceMissing: 'Device unavailable',
  unverified: 'Real inference unverified', noDeployments: 'No model profiles yet. Select a model to get started.',
  configure: 'Configure model', noModels: 'No matching models', unconfigured: 'Unconfigured', ready: 'Ready',
  loading: 'Loading', preparing: 'Preparing', draining: 'Draining', error: 'Error', standby: 'Standby',
  single: 'Single active model', shared: 'Shared multi-model service', none: 'None', queued: 'Queued',
  engine: 'Engine', environment: 'Environment', capability: 'Recognition', file: 'File', realtime: 'Realtime',
  native_streaming: 'Native streaming', offline_segments: 'Segmented recognition', unsupported: 'Not supported by this model',
  context_prompt: 'Context keywords', decoder_bias: 'Decoder hotwords', noGPU: 'No NVIDIA GPU discovered',
  cpuCores: 'Logical CPU cores', runtimeMissing: 'Matching managed environment not installed',
  runtimeReady: 'Matching managed environment installed', packaged: 'This model uses its packaged or locally configured runtime.',
  installing: 'Installing', copied: 'Key copied', copyFailed: 'Clipboard unavailable. Select and copy the displayed key.',
  noKeys: 'No recognition keys. Create one for Portal.', enabled: 'Enabled', disabled: 'Disabled', revoked: 'Revoked',
  disable: 'Disable', enable: 'Enable', revoke: 'Revoke', created: 'Created', rename: 'Rename', keySaved: 'Key updated',
  keyCreated: 'Recognition key created. Copy it before leaving this page.', devicePolicy: 'Supported backends',
  runtimeRequested: 'Paired environment installation started.', sessionCount: 'Sessions', profileCount: 'Saved profiles',
  downloadStarted: 'Model download started.', environmentChecked: 'Environment checked. This is not a model inference test.'
});
const chinese = {
  onlineDownloads:'在线下载', onlineHelp:'在此下载模型与完整环境，完成后直接导入本机。在“离线导入包”中安装已导入环境，部署前选择对应环境。',
  settings:'管理设置', subtitle:'本地模型 · 共享推理服务', refresh:'刷新', logout:'断开连接', connect:'连接服务',
  overview:'服务状态', models:'模型选择', deployments:'模型设置', access:'接入与 Key', appearance:'外观',
  headless:'关闭浏览器不会停止识别服务。服务就绪、环境检查与硬件发现分别展示。',
  serviceState:'服务状态', activeModel:'当前活动模型', sessions:'正在识别', activeSettings:'当前模型配置', manageModels:'管理模型',
  hardware:'主机设备', hardwareHelp:'发现 GPU 不代表推理环境可用或模型已通过推理测试。',
  modelHelp:'选择模型后配置。推理引擎、配套环境与支持的设置跟随模型；已下载权重不代表服务已就绪。', searchModels:'查找模型',
  persist:'配置保存到服务器，启动时恢复。更新部署前会等待当前会话结束。', editDeployment:'新建 / 编辑模型配置',
  name:'配置名称 / 对外模型名称', model:'模型制品', replicas:'副本设备（逗号分隔）', precision:'模型推理精度',
  runtime:'模型配套推理环境', runtimeHelp:'引擎由模型确定，CPU/CUDA 由副本设备确定。已安装时使用匹配的托管环境，否则使用发布包或本地配置的解释器。加载失败会明确展示。',
  install:'安装配套环境', check:'检查环境', runtimeOffline:'仅使用此发布包的离线依赖安装',
  threads:'每副本 CPU 线程数', queue:'等待队列容量', queueTime:'排队超时（秒）', loadTime:'加载超时（秒）',
  language:'默认识别语言（可选）', hotwords:'默认热词（每行一个）', autoDownload:'自动下载缺失模型', offline:'离线：仅使用本地权重',
  save:'保存模型配置', clear:'新建配置', accessHelp:'为每个 Portal 或客户端创建独立识别 Key，允许发现服务和 HTTP/WebSocket 识别，无权修改设置。',
  integration:'连接 Portal', portalHelp:'在 Portal 选择 LocalASR 实时或文件接入，填写此服务地址及识别 Key。Portal 会自动发现当前活动模型及其能力。',
  remoteHelp:'远程接入时请使用可访问的服务地址（经反向代理提供 HTTPS/WSS）。', keyName:'客户端 / Key 名称', createKey:'创建识别 Key',
  newKey:'新识别 Key', keyOnce:'请立即复制。服务器仅保存摘要，之后无法再次显示完整 Key。', copy:'复制 Key', dismiss:'隐藏',
  revokeHelp:'停用或撤销后立即拒绝新请求，已接纳的识别会话可以完成。撤销不可恢复。',
  appearanceHelp:'主题与显示偏好适用于当前浏览器，并保存在本地。', theme:'主题', colorMode:'明暗模式', system:'跟随系统', light:'浅色', dark:'深色',
  preview:'预览', previewHelp:'统一的侧边导航、清晰的状态卡片与模型专属设置。',
  edit:'编辑', remove:'移除部署', default:'设为活动模型', download:'下载权重', installed:'权重已安装', missing:'权重未安装',
  saved:'配置已保存，活动模型在后台准备。', current:'发布包 / 本地配置', disconnected:'已断开连接', deleted:'部署已移除', failed:'请求失败',
  deviceAvailable:'设备可用', deviceMissing:'设备不可用', unverified:'未验证真实推理', noDeployments:'尚无模型配置，请先选择模型。',
  configure:'配置模型', noModels:'没有匹配的模型', unconfigured:'未配置', ready:'就绪', loading:'加载中', preparing:'准备中', draining:'等待会话结束',
  error:'错误', standby:'待机', single:'单活动模型', shared:'多模型共享服务', none:'无', queued:'排队', engine:'引擎', environment:'推理环境',
  capability:'识别能力', file:'文件', realtime:'实时', native_streaming:'原生流式', offline_segments:'分段识别', unsupported:'此模型不支持',
  context_prompt:'上下文关键词', decoder_bias:'解码热词', noGPU:'未发现 NVIDIA GPU', cpuCores:'CPU 逻辑核心',
  runtimeMissing:'尚未安装匹配的托管环境', runtimeReady:'已安装匹配的托管环境', packaged:'此模型使用配套发布包或本地配置的推理环境。',
  installing:'安装中', copied:'Key 已复制', copyFailed:'剪贴板不可用，请选中并复制页面中的 Key。',
  noKeys:'尚无识别 Key，可创建后供 Portal 接入。', enabled:'已启用', disabled:'已停用', revoked:'已撤销', disable:'停用', enable:'启用', revoke:'撤销',
  created:'创建时间', rename:'重命名', keySaved:'Key 已更新', keyCreated:'识别 Key 已创建，请在离开此页面前复制。', devicePolicy:'支持的设备',
  runtimeRequested:'已开始安装模型配套环境。', sessionCount:'会话', profileCount:'已保存配置', downloadStarted:'已开始下载模型。',
  environmentChecked:'已检查推理环境，不代表完成模型推理验证。'
};
function preference(name, fallback) { try { return localStorage.getItem(name) || fallback; } catch { return fallback; } }
function remember(name, value) { try { localStorage.setItem(name, value); } catch { /* private browser */ } }
let locale = preference('openlocalasr-language', navigator.language.startsWith('zh') ? 'zh' : 'en');
let key = '', snapshot = null, generation = 0, pendingRefresh = null, editingRuntime = 'auto';
let authStatus = null, referenceCache = null, authStatusCheckedAt = -Infinity;
let commandData = null, uploadRequest = null;
Object.assign(english, {
  offlinePackages:'Offline packages', downloadCommands:'Download commands', refreshModels:'Refresh local models',
  modelDirectoryHelp:'Place complete model files under this server directory / model ID, then refresh. Directory discovery does not verify recognition quality.',
  commandsHelp:'Run all commands for one tool on the machine holding the model directory. The product downloader verifies upstream hashes. Git clone alone may leave LFS pointers. Review the destination when downloading on another machine.',
  commandShell:'Command shell', copyCommands:'Copy commands', commandsCopied:'Commands copied',
  commandsCopyFailed:'Clipboard unavailable. Select and copy the displayed commands.',
  offlineHelp:'Prepare models and dependencies with openlocalasr-downloader on an online machine. Import its ZIP here. Identical content is reused; conflicting models are rejected and custom environments remain isolated. Import only packages from trusted sources: dependency wheels contain executable code.',
  importFile:'Downloader package (.zip, up to 32 GiB)', importPackage:'Import package', importJobs:'Import results',
  importedEnvironments:'Imported dependency environments', importedHelp:"Install an imported wheel set using this service's private Python, entirely offline. After checking, select its named environment in model settings. Different dependency fingerprints never overwrite one another.",
  runtimeSelection:'Select compatible environment', automaticEnvironment:'Automatic paired environment',
  importedSelection:'Imported environments are listed below. Automatic only selects the standard paired environment; select an imported environment explicitly before deploying.',
  noImports:'No packages imported yet.', verifying:'Verifying package', uploadComplete:'Upload complete; verifying and importing in the background.',
  uploading:'Uploading', installImported:'Install offline environment', packageImported:'Package imported',
  imported:'Imported', reused:'Reused', fileTooLarge:'Package exceeds 32 GiB.', uploadFailed:'Upload failed or interrupted.'
});
Object.assign(chinese, {
  offlinePackages:'离线导入包', downloadCommands:'下载命令', refreshModels:'刷新本地模型',
  modelDirectoryHelp:'将完整模型文件放到以下服务端目录 / 模型 ID 下，然后刷新。目录发现不代表已验证识别效果。',
  commandsHelp:'在模型目录所在机器上，执行同一种工具的全部命令。专用下载器校验上游哈希。仅 git clone 可能留下 LFS 指针；在其他机器下载时请修改目标目录。',
  commandShell:'命令终端', copyCommands:'复制命令', commandsCopied:'命令已复制', commandsCopyFailed:'剪贴板不可用，请选中并复制显示的命令。',
  offlineHelp:'在联网机器上使用 openlocalasr-downloader 准备模型和依赖，在此导入其 ZIP 包。相同内容复用，冲突模型拒绝覆盖，定制环境隔离保存。仅导入可信来源的包：依赖 wheel 包含可执行代码。',
  importFile:'下载器导入包（.zip，最大 32 GiB）', importPackage:'导入包', importJobs:'导入结果',
  importedEnvironments:'已导入的依赖环境', importedHelp:'使用服务自带的 Python 全离线安装已导入的 wheel 集合。检查完成后，在模型设置中选择对应环境。不同依赖指纹的环境不会互相覆盖。',
  runtimeSelection:'选择兼容环境', automaticEnvironment:'自动匹配配套环境', noImports:'尚未导入任何包。',
  importedSelection:'下方已有兼容的导入环境。“自动”仅匹配标准配套环境；部署前请明确选择一个已导入的环境。',
  verifying:'正在校验导入包', uploadComplete:'上传完成，正在后台校验并导入。', uploading:'上传中',
  installImported:'离线安装环境', packageImported:'导入完成', imported:'已导入', reused:'已复用', fileTooLarge:'导入包超过 32 GiB。', uploadFailed:'上传失败或中断。'
});
Object.assign(english, {
  key:'Management password', save:'Deploy & activate', setup:'Initialize management',
  setupHelp:'First launch: choose a management password of 12–1024 characters. Only a salted password hash is stored in the private credential database. No key belongs in service configuration.',
  loginHelp:'Sign in with your management password. A 30-minute session stays in page memory and is invalidated on logout; recognition keys cannot log in.',
  saved:'Deployment selected. Loading onto hardware and running a short speed probe.',
  passwordChanged:'Management password changed. Other management sessions have been invalidated.',
  evaluating:'Measuring inference speed', pending:'Not measured', cancelled:'Cancelled', running:'Measuring',
  loadSeconds:'Load time (s)', medianSeconds:'Median inference (s)', speedFactor:'Audio seconds / second',
  currentBenchmark:'Current deployment speed probe', noBenchmark:'Deploy a model to load it and measure inference on this hardware.',
  noReference:'No measured result for this exact model ID; scores from a similarly named adapter do not apply.',
  modelReference:'FLEURS results for this model', historicalBenchmark:'FLEURS model comparison',
  referenceHelp:'The same 100 Mandarin and 100 US English recordings; 60 quiet-English recordings are a subset. CER/WER include failed requests and empty transcripts; lower is better.',
  referenceTiming:'Local RTF measures whole-file HTTP time, excluding loading. Online RTF includes connection and paced upload and is not directly comparable. Local first-text/finalization times are separate single-recording paced WebSocket observations, not corpus percentiles. Qwen toolkit and Transformers model IDs are distinct.',
  referenceShort:'Recorded corpus measurements, separate from the current deployment speed probe.',
  localModels:'Local models', onlineModels:'Online profiles · historical',
  testDate:'Test date', testHardware:'Test hardware', unknownHardware:'Not recorded',
  historicalOnline:'Historical online results; these profiles were not rerun with the local models.',
  manifestHash:'Sample manifest SHA-256',
  successCount:'Successful / tested', emptyCount:'Empty', firstText:'First text (s)', finalization:'Finalization (s)',
  benchmarkOpen:'View evaluation results', measuredAt:'Measured at', samples:'Timed runs', duration:'Audio duration (s)'
});
Object.assign(chinese, {
  key:'管理密码', save:'部署并启用', setup:'初始化管理', confirmPassword:'确认密码',
  setupHelp:'首次启动：设置 12–1024 字符的管理密码。私有凭据数据库仅保存加盐密码哈希，服务配置不存放 Key。',
  loginHelp:'使用管理密码登录。30 分钟管理会话只保留在页面内存中，退出立即失效；识别 Key 不能登录管理。',
  saved:'已选中部署，正在加载到硬件并执行短时推理测速。', changePassword:'修改管理密码', currentPassword:'当前密码',
  newPassword:'新密码（12–1024 字符）', passwordChanged:'管理密码已修改，其他管理会话已失效。',
  benchmarks:'评估结果', modelReference:'此模型的 FLEURS 实测结果',
  benchmarkHelp:'每个部署副本加载到所选设备后，使用固定 3 秒合成信号预热 1 次、计时推理 3 次。结果仅反映短时合成负载，不代表语音准确率或持续吞吐量；完成后才标记就绪。',
  currentBenchmark:'当前部署推理测速', historicalBenchmark:'FLEURS 模型效果对比',
  referenceHelp:'同一批 100 条普通话和 100 条美国英语录音，60 条低音量英语是其子集。CER/WER 计入失败请求和空转写，越低越好。',
  referenceTiming:'本地 RTF 是整文件 HTTP 耗时，不含加载；在线 RTF 包含连接与等速上传，两者不能直接排名。本地首字/收尾延迟来自另行等速发送的单条 WebSocket 录音，不是语料集分位数。Qwen 工具包与 Transformers 模型 ID 不可混用。',
  referenceGroup:'参考分组', localModels:'本地模型', onlineModels:'在线档案 · 历史',
  evaluating:'推理测速中', pending:'尚未测速', cancelled:'已取消', running:'测速中', loadSeconds:'加载耗时（秒）',
  medianSeconds:'推理中位耗时（秒）', speedFactor:'每秒处理音频秒数', noBenchmark:'部署模型后，在当前硬件实际加载并测速。',
  noReference:'此模型 ID 暂无实测结果，不套用其他同名适配器的分数。',
  referenceShort:'语料集实测结果，与当前部署的短时测速分别展示。',
  testDate:'测试日期', testHardware:'测试硬件', unknownHardware:'未记录',
  historicalOnline:'历史在线结果；本次本地模型复测未重新测试这些在线档案。',
  manifestHash:'样本清单 SHA-256',
  successCount:'成功 / 测试', emptyCount:'空结果', firstText:'首字（秒）', finalization:'收尾（秒）',
  benchmarkOpen:'查看评估结果', measuredAt:'测量时间', samples:'计时轮次', duration:'音频长度（秒）'
});
const t = id => (locale === 'zh' ? chinese[id] : null) || english[id] || id;
Object.assign(english, {models:'Available models', deployments:'Model deployment', access:'Downstream management',
  availableModels:'Local available models', downstreamCount:'Enabled downstream keys', modelBytes:'Model files',
  downloadSelected:'Download selected models & environments', localModelsGroup:'Local models', queued:'Queued',
  downloading:'Downloading', importing:'Importing', stopped:'Stopped', paused:'Paused', unknown:'Unknown',
  languages:'Main languages', engine:'Inference engine', realtime:'Realtime', yes:'Yes', no:'No',
  replicaHelp:'Additional replicas must use discovered devices.', retry:'Retry', stop:'Stop',
  importFile:'Downloader package (.tar.bz2 / .zip, up to 32 GiB)',
  modelHelp:'Select uninstalled models to create a queued task. Green edges mark local models; each task shows its actual stage and result.',
  offlineHelp:'Import a downloader tar.bz2 or legacy ZIP. Models and environments are verified together; identical content is reused and conflicting content is rejected.'});
Object.assign(chinese, {models:'可用模型', deployments:'模型部署', access:'下游管理',
  availableModels:'本地可用模型', downstreamCount:'启用的下游 Key 数', modelBytes:'模型文件',
  downloadSelected:'下载所选模型与环境', localModelsGroup:'本地已有模型', queued:'排队中',
  downloading:'下载中', importing:'导入中', stopped:'已停止', paused:'已暂停', unknown:'未知',
  languages:'主要语言', engine:'推理引擎', realtime:'Realtime', yes:'是', no:'否',
  replicaHelp:'额外副本只能使用实际探测到的设备。', retry:'重试', stop:'停止',
  importFile:'下载器导入包（.tar.bz2 / .zip，最大 32 GiB）',
  modelHelp:'多选未安装模型后提交队列任务。绿色边线标记本地模型；每项任务显示实际阶段与结果。',
  offlineHelp:'导入下载器 tar.bz2 或旧版 ZIP。批量核实模型与环境，复用相同内容并拒绝冲突覆盖。'});
let downloadCatalog = null, downloadSettings = null, downloadJobs = [];
Object.assign(english, {singleDevice:'Device', advancedDevices:'Advanced replicas', enableReplicas:'Enable multiple replicas',
  deviceUnavailable:'Device not discovered; reconnect it or explicitly choose another device',
  environment:'Runtime environment', languages:'Supported languages', modelBytes:'Complete model files', realtimeBadge:'Realtime · Native streaming', segmentedBadge:'Non-Realtime · WS segments', auxiliaryBadge:'Non-Realtime · Punctuation'});
Object.assign(chinese, {singleDevice:'设备', advancedDevices:'高级副本设置', enableReplicas:'启用多个副本',
  deviceUnavailable:'未探测到设备；请重新连接或明确选择其他设备',
  environment:'运行环境', languages:'支持语言', modelBytes:'模型全部文件', realtimeBadge:'Realtime · 原生实时', segmentedBadge:'非 Realtime · WS 分段预览', auxiliaryBadge:'非 Realtime · 标点'});
const downloadSelection = new Set();
let requestedDownloadView = null;
Object.assign(english, {backendRtt:'Backend RTT', downloadSelected:'Review download settings'});
Object.assign(chinese, {backendRtt:'后端 RTT', downloadSelected:'确认下载设置'});
Object.assign(english, {downloadWorkspace:'Download workspace', downloadSettings:'Network & storage settings', viewDownloads:'All tasks & progress',
  taskDetails:'Task details', taskVerify:'Verify', taskTransfer:'Download', taskPackage:'Package', taskImport:'Import locally',
  taskComplete:'Imported locally', taskProgress:'Completed components', taskUnknown:'Waiting for verified inventory',
  taskSources:'New task sources', taskConnection:'Connection', directConnection:'Direct', proxyConnection:'Explicit proxy', environmentConnection:'Process proxy',
  networkScope:'These settings apply to download tasks; environment installation and model activation are separate.',
  resume:'Resume', imported:'Imported', reused:'Reused'});
Object.assign(chinese, {downloadWorkspace:'下载工作区', downloadSettings:'网络与存储设置', viewDownloads:'全部任务与进度',
  taskDetails:'任务详情', taskVerify:'核实', taskTransfer:'下载', taskPackage:'打包', taskImport:'导入本机',
  taskComplete:'已导入本机', taskProgress:'已完成组件', taskUnknown:'等待核实文件清单',
  taskSources:'新任务来源', taskConnection:'连接方式', directConnection:'直连', proxyConnection:'指定代理', environmentConnection:'启动环境代理',
  networkScope:'这些设置用于下载任务；安装环境和激活模型是独立操作。',
  resume:'恢复', imported:'已导入', reused:'已复用'});
function syncDownloadView(view = null) {
  $('downloadFrame').contentWindow?.postMessage({type:'localasr-download-view', locale,
    theme:$('theme').value, mode:document.documentElement.dataset.mode, visible:!$('page-downloads').hidden,
    viewportHeight:Math.max(240, innerHeight - $('downloadFrame').getBoundingClientRect().top), ...view}, location.origin);
}
window.addEventListener('resize', () => syncDownloadView());
function openDownloadView(view, id = null, stage = null) {
  requestedDownloadView = {view, id, stage}; page('downloads'); syncDownloadView(requestedDownloadView);
}
window.localASRDownloadReady = () => syncDownloadView(requestedDownloadView);
window.addEventListener('message', event => {
  if (event.origin !== location.origin || event.source !== $('downloadFrame').contentWindow) return;
  if (event.data?.type === 'localasr-download-height' && Number.isFinite(event.data.height)
      && event.data.height > 0 && !$('page-downloads').hidden)
    $('downloadFrame').style.height = Math.max(320, Math.min(100000, event.data.height + 4)) + 'px';
});
const systemDark = matchMedia('(prefers-color-scheme: dark)');
function appearance() {
  const theme = $('theme').value, mode = $('colorMode').value;
  document.documentElement.dataset.theme = theme;
  document.documentElement.dataset.mode = mode === 'system' ? (systemDark.matches ? 'dark' : 'light') : mode;
  remember('openlocalasr-theme', theme); remember('openlocalasr-color-mode', mode);
  syncDownloadView();
}
$('theme').value = preference('openlocalasr-theme', 'material');
if (!$('theme').value) $('theme').value = 'material';
$('colorMode').value = preference('openlocalasr-color-mode', 'system');
if (!$('colorMode').value) $('colorMode').value = 'system';
$('theme').onchange = $('colorMode').onchange = appearance;
systemDark.addEventListener('change', appearance);
appearance();

function translate() {
  document.documentElement.lang = locale === 'zh' ? 'zh-CN' : 'en'; $('locale').value = locale;
  document.querySelectorAll('[data-i]').forEach(el => el.textContent = t(el.dataset.i));
  renderAuth();
  if (snapshot) render(snapshot);
  if (commandData) renderCommands();
  syncDownloadView();
}
function notice(text, error = false, anchor = document.activeElement) {
  const scope = anchor?.closest('form,section') || (!$('login').hidden ? $('login') :
    document.querySelector('main > section:not([hidden])'));
  if (!scope) return;
  let message = scope.querySelector(':scope > .operation-message');
  if (!message) { message = node('p', '', 'operation-message'); message.setAttribute('role','status'); scope.append(message); }
  message.textContent = text; message.classList.toggle('error', error); message.hidden = !text;
}
async function api(path, method = 'GET', body, signal) {
  const current = generation;
  const started = performance.now();
  const response = await pageConnection.request(path, {method, signal, isCurrent:() => current === generation,
    authentication:path.startsWith('/v1/admin/auth/'),
    longOperation:path === '/v1/offline/packages/path', cache: 'no-store', headers: {Authorization: 'Bearer ' + key,
    ...(body === undefined ? {} : {'Content-Type': 'application/json'})}, body: body === undefined ? undefined : JSON.stringify(body)});
  const data = await response.json();
  if (current !== generation || signal?.aborted) throw new DOMException('Session changed', 'AbortError');
  if (method === 'GET' && path === '/admin/downloads/api/jobs') $('backendLatency').textContent = `${Math.round(performance.now() - started)} ms`;
  if (!response.ok) {
    const error = new Error(data.message || data.error || t('failed')); error.status = response.status;
    error.retryAfter = Number(response.headers.get('Retry-After'));
    throw error;
  }
  return data;
}
function node(tag, text, cls) { const el = document.createElement(tag); if (text !== undefined) el.textContent = text; if (cls) el.className = cls; return el; }
function button(label, action, cls) { const el = node('button', label, cls); el.type = 'button'; el.onclick = () => perform(el, action); return el; }
const operations = new Map();
async function perform(el, action) {
  const current = generation, owner = {};
  if (el) operations.set(el, owner);
  if (el) el.disabled = true;
  try { await action(); if (current === generation) await refresh(); }
  catch (error) { if (current === generation && error.name !== 'AbortError') notice(error.message, true, el); }
  finally {
    if (current === generation && operations.get(el) === owner) {
      operations.delete(el); if (el) el.disabled = false; if (snapshot) modelControls();
    }
  }
}
function card(title, description) { const el = node('article', undefined, 'card'); el.append(node('h3', title), node('p', description)); return el; }
function badge(state, label = t(state)) { const el = node('span', label, 'badge'); el.dataset.state = state; return el; }
function options(id, values) {
  const select = $(id), value = select.value, signature = JSON.stringify(values);
  if (select.dataset.options === signature) return;
  select.dataset.options = signature;
  select.replaceChildren(...values.map(([key, label]) => { const item = node('option', label); item.value = key; return item; }));
  if (values.some(([key]) => key === value)) select.value = value;
}
function detailList(values) { const el = node('dl'); for (const [label, value] of values) el.append(node('dt', label), node('dd', value)); return el; }
function referenceHardware() {
  const hardware = referenceCache?.hardware;
  return typeof hardware === 'string' ? hardware : hardware?.[locale] || hardware?.en || t('unknownHardware');
}
function metric(value, digits, percent = false) {
  return Number.isFinite(value) ? (value * (percent ? 100 : 1)).toFixed(digits) + (percent ? '%' : '') : t('unknown');
}
function page(name, focus = false) {
  if (name === 'downloads' && !$('downloadFrame').getAttribute('src')) $('downloadFrame').src = '/admin/downloads/';
  const changed = $('tab-' + name).getAttribute('aria-selected') !== 'true';
  if (name !== 'access') hideIssuedKey();
  for (const tab of document.querySelectorAll('[data-page]')) {
    const selected = tab.dataset.page === name;
    tab.setAttribute('aria-selected', String(selected)); tab.tabIndex = selected ? 0 : -1;
    $('page-' + tab.dataset.page).hidden = !selected;
    if (selected && focus) tab.focus();
  }
  if (changed) document.querySelector('main').scrollTop = 0;
  syncDownloadView();
}
const tabs = [...document.querySelectorAll('[data-page]')];
for (const tab of tabs) {
  tab.onclick = () => page(tab.dataset.page);
  tab.onkeydown = event => {
    let index = tabs.indexOf(tab);
    if (['ArrowDown', 'ArrowRight'].includes(event.key)) index = (index + 1) % tabs.length;
    else if (['ArrowUp', 'ArrowLeft'].includes(event.key)) index = (index + tabs.length - 1) % tabs.length;
    else if (event.key === 'Home') index = 0;
    else if (event.key === 'End') index = tabs.length - 1;
    else return;
    event.preventDefault(); page(tabs[index].dataset.page, true);
  };
}
function selectedModel() { return snapshot?.[0].models.find(item => item.name === $('model').value); }
function discoveredDeviceOptions() {
  return [['cpu', 'CPU'], ...snapshot[1].gpus.flatMap(gpu => [
    ['cuda:' + gpu.index, `CUDA:${gpu.index} · ${gpu.name}`],
    ...(gpu.uuid ? [['cuda:' + gpu.uuid, `${gpu.uuid} · CUDA:${gpu.index} · ${gpu.name}`]] : [])
  ])];
}
function deviceChoices(value = $('deviceChoice').value || 'cpu') {
  const choices = discoveredDeviceOptions();
  // Keep the exact binding, including unavailable devices; never substitute CPU
  // or the current occupant of a UUID's former index during editing/polling.
  if (!choices.some(([key]) => key === value)) choices.push([value, `${value} · ${t('deviceUnavailable')}`]);
  options('deviceChoice', choices); $('deviceChoice').value = value;
}
function selectedDevices() { return $('multiDevice').checked ? $('replicas').value.split(',').map(value => value.trim()) : [$('deviceChoice').value]; }
function selectedBackend() { return selectedDevices().some(value => value.startsWith('cuda:')) ? 'cuda' : 'cpu'; }
function pairedRuntime(model) { return model?.execution.engine ? model.execution.engine + '-' + selectedBackend() : ''; }
function modelControls() {
  const model = selectedModel(); $('selectedCommands').disabled = !model; if (!model) return;
  const backend = selectedBackend(), profile = model.execution;
  const devices = selectedDevices();
  const discovered = new Set(discoveredDeviceOptions().map(([value]) => value));
  const validDevices = devices.length <= 32 && devices.every(value => discovered.has(value));
  const supported = validDevices && (backend !== 'cuda' || profile.devices.includes('cuda'));
  $('replicas').disabled = !$('multiDevice').checked;
  $('deviceChoice').disabled = $('multiDevice').checked;
  const deviceError = !validDevices ? t('deviceUnavailable') : !supported ? t('devicePolicy') + ': ' + profile.devices.join(', ') : '';
  $('replicas').setCustomValidity($('multiDevice').checked ? deviceError : '');
  $('deviceChoice').setCustomValidity(!$('multiDevice').checked ? deviceError : '');
  const precisions = (profile.precisions[backend] || ['default']).filter(value => !devices.includes('cpu') || profile.precisions.cpu.includes(value));
  options('precision', precisions.map(value => [value, value === 'default' ? t('defaultPrecision') : value]));
  $('language').disabled = !model.capabilities.language;
  $('hotwords').disabled = model.capabilities.hotwords === 'none';
  $('languageHint').textContent = $('language').disabled ? t('unsupported') : '';
  $('hotwordsHint').textContent = $('hotwords').disabled ? t('unsupported') : t(model.capabilities.hotwords);
  const name = editingRuntime && editingRuntime !== 'auto' ? editingRuntime : pairedRuntime(model);
  const compatible = snapshot[2].runtimes.filter(item => item.engine === profile.engine &&
    (backend !== 'cuda' || item.device === 'cuda') && item.status === 'ready');
  const choices = [['auto', t('automaticEnvironment')], ['', t('current')], ...compatible.map(item => [item.name, item.name])];
  if (!choices.some(([value]) => value === editingRuntime)) choices.push([editingRuntime, editingRuntime + ' · ' + t('runtimeMissing')]);
  options('runtimeSelection', choices); $('runtimeSelection').value = editingRuntime;
  const runtime = snapshot[2].runtimes.find(item => item.name === name);
  const job = snapshot[2].jobs.find(item => item.name === name && item.status === 'installing');
  $('runtimeSummary').textContent = `${profile.adapter} · ${backend.toUpperCase()} · ` +
    (editingRuntime === '' ? t('current') : runtime ? `${name} · ${t('runtimeReady')}` : profile.engine ? `${name} · ${t('runtimeMissing')}` : t('packaged'));
  if (runtime?.check) $('runtimeSummary').textContent += ' · ' + t(runtime.check.device_available ? 'deviceAvailable' : 'deviceMissing');
  if (editingRuntime === 'auto' && !runtime && compatible.length) $('runtimeSummary').textContent += ' · ' + t('importedSelection');
  $('runtimeInstall').disabled = !profile.engine || !supported || !!runtime || !!job;
  $('runtimeCheck').disabled = !runtime;
  $('runtimeCheck').dataset.runtime = runtime?.name || '';
  $('jobs').replaceChildren();
  for (const job of snapshot[2].jobs.filter(item => item.engine === profile.engine && item.device === backend)) {
    const el = node('details'); el.append(node('summary', `${job.name} · ${t(job.status)} · ${job.step}/${job.steps}`), node('pre', job.log || ''));
    if (job.error) el.append(node('p', job.error, 'error')); $('jobs').append(el);
  }
  $('modelReference').replaceChildren();
  const reference = referenceCache?.asr.find(row => row[0] === model.name);
  if (reference) {
    $('modelReference').append(node('p', t('referenceShort')), detailList([
      [t('testDate'), referenceCache.date], [t('testHardware'), referenceHardware()],
      ['CER · 中文', metric(reference[1], 2, true)], ['WER · English', metric(reference[2], 2, true)],
      ['RTF', metric(reference[4], 3)], [t('successCount'), reference[8] + ' / ' + reference[7]]
    ]));
  } else $('modelReference').append(node('p', t('noReference')));
  $('modelReference').append(button(t('benchmarkOpen'), () => page('benchmarks')));
}
english.defaultPrecision = 'Model default'; chinese.defaultPrecision = '模型默认';
english.retrying = 'Source rate limited; waiting to retry'; chinese.retrying = '下载源限流，等待重试';
function renderModels() {
   const focusRoot = ['modelList','modelBatches','deploymentModels'].find(id => $(id).contains(document.activeElement));
   const focused = focusRoot && document.activeElement.closest('[data-model]')?.dataset.model;
   const focusedJob = focusRoot && document.activeElement.closest('[data-job]')?.dataset.job;
   const focusedAction = document.activeElement?.dataset.action;
  const query = $('modelSearch').value.trim().toLowerCase();
  $('modelList').replaceChildren(); $('modelBatches').replaceChildren(); $('deploymentModels').replaceChildren();
  const all = snapshot[0].models;
  const visible = item => `${item.title} ${item.name} ${item.runtime}`.toLowerCase().includes(query);
  const active = downloadJobs.filter(job => job.kind !== 'preparation').slice().reverse();
  const busy = new Set(active.filter(job => ['queued','running','paused'].includes(job.status)).flatMap(job => job.plan.models.map(item => item.id)));
  const imports = snapshot[5].jobs.filter(job => ['verifying','importing'].includes(job.status));
  for (const job of imports) for (const name of job.models || []) busy.add(name);
  for (const item of all.filter(item => item.installed)) {
    downloadSelection.delete(item.name);
    if (visible(item)) $('modelBatches').append(modelCard(item, 'local'));
    const el = modelCard(item, 'local', () => { $('model').value = item.name; $('name').value = item.name; editingRuntime = 'auto'; modelControls(); renderModels(); });
    el.setAttribute('role', 'radio'); el.setAttribute('aria-checked', String($('model').value === item.name));
    el.removeAttribute('aria-pressed'); el.classList.toggle('selected', $('model').value === item.name);
    $('deploymentModels').append(el);
  }
  for (const job of active) {
    const batch = card(job.plan.models.map(model => model.title).join(' · '), '');
    batch.classList.add('download-batch'); batch.dataset.job = job.id; batch.dataset.status = job.status;
    batch.append(node('code', job.id), badge(job.status, t(job.import_result ? 'taskComplete' : job.status)));
    const stages = ['taskDetails','taskVerify','taskTransfer','taskPackage', ...(job.auto_import ? ['taskImport'] : [])];
    const current = {verification:1,download:2,packaging:3,import:4,complete:stages.length}[job.stage] ?? 1;
    const track = node('ol', undefined, 'batch-stages');
    stages.forEach((label,index) => {
      const step = node('li', undefined, index < current ? 'done' : index === current ? 'current' : '');
      const control = button(`${index < current ? '✓' : index + 1} · ${t(label)}`, () => openDownloadView('task',job.id,index));
      control.dataset.action = 'stage-' + index;
      if (index === current) step.setAttribute('aria-current','step');
      step.append(control); track.append(step);
    });
    batch.append(track);
    const components = Object.values(job.components || {});
    batch.append(node('p', `${t('taskProgress')} · ${components.filter(item => ['ready','cached'].includes(item.state)).length} / ${components.length || '—'}`, 'task-summary'));
    if (job.status === 'running') batch.append(node('p', `${t(stages[current] || 'taskTransfer')}${job.item ? ' · ' + job.item : ''}`, 'task-summary'));
    if (job.error) batch.append(node('p', job.error, 'error'));
    for (const model of job.plan.models) {
      const item = all.find(item => item.name === model.id);
      if (item && visible(item)) {
        const component = job.components?.['models:' + model.id];
        const line = node('div', undefined, 'task-resource');
        line.append(node('strong', item.title), badge(component?.state || 'queued'));
        if (component?.total > 0) {
          const progress = node('progress'); progress.max = component.total;
          progress.value = ['ready','cached'].includes(component.state) ? component.total : component.received || 0;
          progress.setAttribute('aria-label', item.title); line.append(progress);
        }
        batch.append(line);
      }
    }
    for (const group of job.plan.environments) {
      const parts = components.filter(item => item.group === group.id);
      batch.append(node('p', `${group.title || group.recipe.engine} · ${parts.filter(item => ['ready','cached'].includes(item.state)).length} / ${parts.length || '—'}`, 'task-summary'));
    }
    const controls = node('div', undefined, 'actions');
    const detail = button(t('taskDetails'), () => openDownloadView('task',job.id)); detail.dataset.action='details'; controls.append(detail);
    if (['error','stopped','cancelled','paused'].includes(job.status)) { const retry = button(t(job.status === 'paused' ? 'resume' : 'retry'), () => api('/admin/downloads/api/jobs/' + job.id + (job.status === 'paused' ? '/resume' : '/retry'), 'POST', {})); retry.dataset.action = 'retry'; controls.append(retry); }
    if (['running','queued'].includes(job.status)) { const stop = button(t('stop'), () => api('/admin/downloads/api/jobs/' + job.id + '/stop', 'POST', {})); stop.dataset.action = 'stop'; controls.append(stop); }
    if (job.status === 'ready' && !job.import_result) { const start = button(t('importPackage'), () => api('/admin/downloads/api/jobs/' + job.id + '/import', 'POST', {})); start.dataset.action = 'import'; controls.append(start); }
    batch.append(controls); $('modelBatches').append(batch);
  }
  for (const job of imports) {
    const batch = card(job.id, t('importing')); batch.classList.add('download-batch');
    for (const name of job.models || []) {
      const item = all.find(item => item.name === name);
      if (item) batch.append(modelCard(item, 'busy'));
    }
    $('modelBatches').append(batch);
  }
  for (const item of all.filter(item => !item.installed && !busy.has(item.name) && visible(item))) {
    $('modelList').append(modelCard(item, 'missing', () => {
      if (downloadSelection.has(item.name)) downloadSelection.delete(item.name);
      else downloadSelection.add(item.name);
      renderModels();
    }));
  }
  $('downloadSelected').disabled = !downloadSelection.size;
  options('commandChoice', all.map(item => [item.name, item.title]));
  if (focused) $(focusRoot).querySelector(`[data-model="${CSS.escape(focused)}"]`)?.focus({preventScroll:true});
  else if (focusedJob && focusedAction) $(focusRoot).querySelector(`[data-job="${CSS.escape(focusedJob)}"] [data-action="${CSS.escape(focusedAction)}"]`)?.focus({preventScroll:true});
}
function modelCard(item, state, select) {
  const info = downloadCatalog?.models.find(model => model.id === item.name);
  const el = card(item.title, '');
  el.classList.add('model-card', state);
  el.dataset.model = item.name;
   const language = code => { try { return new Intl.DisplayNames([locale], {type:'language'}).of(code); } catch { return code; } };
   const bytes = info?.inventory?.download_bytes, codes = info?.languages.codes || [];
   const size = !Number.isFinite(bytes) ? '—' : bytes > 0 && bytes < 1000 ? '< 0.000001 GB' : `${(bytes/1e9).toFixed(bytes < 1e7 ? 6 : 3)} GB`;
   el.append(node('span', t((info?.category || 'segmented') + 'Badge'), 'badge'));
   el.append(detailList([[t('environment'), info?.environment.title || item.runtime],
    [t('languages'), codes.slice(0,5).map(language).join(' / ') + (codes.length > 5 ? ` · ${codes.length}` : '')],
    [t('modelBytes'), size]]));
   if (info?.benchmark) el.append(detailList([['CER · 中文', metric(info.benchmark.CER, 2, true)], ['WER · English', metric(info.benchmark.WER, 2, true)], ['RTF', metric(info.benchmark.RTF, 3)]]));
   else el.append(detailList([['CER / WER / RTF', t('unknown')]]));
  if (select) {
    el.tabIndex = 0; el.setAttribute('role','button');
    el.setAttribute('aria-pressed', String(downloadSelection.has(item.name)));
    el.classList.toggle('selected', downloadSelection.has(item.name)); el.onclick = select;
    el.onkeydown = event => { if (['Enter',' '].includes(event.key)) { event.preventDefault(); select(); } };
  }
  return el;
}
function renderKeys(records) {
  // Keep a name being edited intact across polling and language changes.
  const drafts = new Map([...$('keyList').querySelectorAll('input')].map(el => [el.dataset.id, el.value]));
  const focused = document.activeElement?.dataset.id;
  if (focused) return;
  $('keyList').replaceChildren();
  for (const item of records) {
    const el = card(item.name, `${t('created')}: ${new Date(item.created_at).toLocaleString(locale === 'zh' ? 'zh-CN' : 'en')}`);
    el.append(badge(item.revoked_at ? 'revoked' : item.enabled ? 'enabled' : 'disabled'));
    if (!item.revoked_at) {
      const label = node('label'), input = node('input'); input.value = drafts.get(item.id) ?? item.name;
      input.maxLength = 100; input.dataset.id = item.id; input.setAttribute('aria-label', t('keyName'));
      label.append(node('span', t('keyName')), input); el.append(label);
      const actions = node('div', undefined, 'actions');
      actions.append(button(t('rename'), async () => { await api('/v1/keys/' + item.id, 'PATCH', {name: input.value}); notice(t('keySaved')); }),
        button(t(item.enabled ? 'disable' : 'enable'), () => api('/v1/keys/' + item.id, 'PATCH', {enabled: !item.enabled})),
        button(t('revoke'), () => api('/v1/keys/' + item.id, 'DELETE'), 'danger'));
      el.append(actions);
    }
    $('keyList').append(el);
  }
  if (!records.length) $('keyList').append(node('p', t('noKeys')));
}
function render(data) {
  const [models, devices, runtimes, config, keys] = data;
  $('status').textContent = t(models.status); $('servingMode').textContent = t(models.servingMode);
  $('activeModel').textContent = models.active || t('none'); $('sessions').textContent = models.sessions;
  const active = models.deployments.find(item => item.name === models.active);
  $('activeArtifact').textContent = active?.model || '';
  $('availableCount').textContent = models.models.filter(item => item.installed).length;
  $('downstreamCount').textContent = keys.keys.filter(item => item.enabled && !item.revoked_at).length;
  $('queueStatus').textContent = `${t('queued')}: ${models.deployments.reduce((n, item) => n + item.waiting, 0)}`;
  $('activeDetails').replaceChildren(detailList([
    [t('profileCount'), config.deployments.length], [t('replicas'), active?.devices.join(', ') || t('none')],
    [t('precision'), active?.compute_type || t('none')], [t('capability'), active ? t(active.capabilities.inference) : t('none')]
  ]));
  $('serviceError').textContent = models.error || '';
  $('devices').replaceChildren(card('CPU', `${t('cpuCores')}: ${devices.cpu.logical_cores ?? '?'}`));
  for (const gpu of devices.gpus) $('devices').append(card(gpu.name, `GPU ${gpu.index} · ${gpu.memory_mib} MiB · ${gpu.uuid}`));
  if (!devices.gpus.length) $('devices').append(card('GPU', t('noGPU')));
  options('model', models.models.filter(item => item.installed).map(item => [item.name, item.title + ' · ' + item.runtime]));
  deviceChoices();
  $('deploymentList').replaceChildren();
  for (const saved of config.deployments) {
    const item = models.deployments.find(item => item.name === saved.name) || {...saved, status: 'standby', waiting: 0, replicas: [], capabilities: {}};
    const el = card(item.name + (config.default === item.name ? ' · ' + t('activeModel') : ''), `${item.model} · ${item.devices.join(', ')} · ${item.compute_type}`);
    el.append(badge(item.status), node('p', `${t('queued')}: ${item.waiting} · ${t('sessionCount')}: ${item.replicas.reduce((n, r) => n + r.sessions, 0)}`));
    if (item.error) el.append(node('p', item.error, 'error'));
    const actions = node('div', undefined, 'actions');
    const activate = button(t('default'), () => api('/v1/models/active', 'PUT', {model: item.name}));
    activate.disabled = config.default === item.name && item.status !== 'error';
    actions.append(button(t('edit'), () => edit(saved)), activate,
      button(t('remove'), async () => { await api('/v1/deployments/' + encodeURIComponent(item.name), 'DELETE'); notice(t('deleted')); }, 'danger'));
    el.append(actions); $('deploymentList').append(el);
  }
  if (!config.deployments.length) $('deploymentList').append(node('p', t('noDeployments')));
  modelControls(); renderModels(); renderKeys(keys.keys); renderBenchmarks();
  $('endpoint').textContent = location.origin;
  $('modelsDirectory').textContent = models.models_directory;
  renderImports(data[5]);
}
async function refresh(signal) {
  if (signal?.aborted) throw new DOMException('Refresh superseded', 'AbortError');
  if (!key) return;
  if (signal && pendingRefresh?.signal !== signal) pendingRefresh?.controller.abort();
  if (pendingRefresh && !pendingRefresh.controller.signal.aborted) return pendingRefresh.task;
  const current = generation;
  const controller = new AbortController(), abort = () => controller.abort(signal.reason);
  signal?.addEventListener('abort', abort, {once:true});
  if (signal?.aborted) abort();
  const owner = {controller, signal};
  const read = path => api(path, 'GET', undefined, controller.signal);
  const task = (async () => {
    const reference = referenceCache || await read('/v1/benchmarks/reference');
    const catalog = downloadCatalog || await read('/admin/downloads/api/catalog');
    const settings = await read('/admin/downloads/api/settings');
    const jobs = (await read('/admin/downloads/api/jobs')).jobs;
    const data = await Promise.all(['/v1/models', '/v1/devices', '/v1/runtimes', '/v1/config', '/v1/keys', '/v1/offline/packages'].map(read));
    if (current !== generation || controller.signal.aborted) throw new DOMException('Refresh superseded', 'AbortError');
    referenceCache = reference; downloadCatalog = catalog; downloadSettings = settings; downloadJobs = jobs;
    const origin = value => { try { return new URL(value).origin; } catch { return '—'; } };
    $('downloadNetworkSummary').textContent = `${t('taskSources')} · PyPI ${origin(downloadSettings.network.index_url)} · HF ${origin(downloadSettings.network.hf_endpoint)} · ${t({proxy:'proxyConnection',environment:'environmentConnection'}[downloadSettings.network.connection] || 'directConnection')}`;
    snapshot = data; render(data);
  })();
  owner.task = task; pendingRefresh = owner;
  try { await task; } catch (error) {
    if (current === generation && pendingRefresh === owner) $('backendLatency').textContent = '— ms';
    throw error;
  } finally {
    signal?.removeEventListener('abort', abort);
    if (pendingRefresh === owner) pendingRefresh = null;
  }
}
const referenceSort = {column:null, direction:1};
function renderBenchmarks() {
  $('benchmarkList').replaceChildren();
  for (const deployment of snapshot[0].deployments) {
    if (!deployment.replicas.length) $('benchmarkList').append(card(deployment.name, t(deployment.status)));
    for (const replica of deployment.replicas) {
      const result = replica.benchmark || {status:'pending'};
      const el = card(deployment.name + ' · ' + replica.device, deployment.model + ' · ' + deployment.compute_type);
      el.append(badge(result.status), detailList([
        [t('loadSeconds'), replica.load_seconds?.toFixed(3) ?? '—'],
        [t('medianSeconds'), result.median_seconds?.toFixed(3) ?? '—'],
        ['RTF', result.rtf?.toFixed(3) ?? '—'], [t('speedFactor'), result.speed_factor?.toFixed(2) ?? '—'],
        [t('samples'), `${result.completed_runs ?? t('unknown')} / ${result.runs ?? t('unknown')}`],
        [t('duration'), result.audio_seconds ?? t('unknown')], [t('measuredAt'), result.measured_at ? new Date(result.measured_at).toLocaleString() : t('unknown')]
      ]));
      if (result.error) el.append(node('p', result.error, 'error'));
      $('benchmarkList').append(el);
    }
  }
  if (!$('benchmarkList').children.length) $('benchmarkList').append(node('p', t('noBenchmark')));
  if (!referenceCache) return;
  const group = $('referenceGroup').value;
  for (const option of $('referenceGroup').options) {
    option.textContent = `${t(option.value === 'asr' ? 'localModels' : 'onlineModels')} (${referenceCache[option.value].length})`;
  }
  $('referenceMeta').replaceChildren(detailList([
    [t('testDate'), group === 'asr' ? referenceCache.date : referenceCache.online_date || referenceCache.date],
    [t('testHardware'), group === 'asr' ? referenceHardware() : t('unknownHardware')],
    [t('manifestHash'), referenceCache.manifest_sha256]
  ]), node('p', t(group === 'asr' ? 'referenceShort' : 'historicalOnline')));
  const table = node('table'), head = node('thead'), headings = node('tr'), body = node('tbody');
  const focusedSort = $('referenceTable').contains(document.activeElement) ? document.activeElement.dataset.sort : null;
  for (const [column,label] of [t('model'), 'CER · 中文', 'WER · EN', 'WER · Quiet EN', 'RTF', t('firstText'), t('finalization'), t('successCount'), t('emptyCount')].entries()) {
    const th = node('th'); th.scope = 'col';
    th.setAttribute('aria-sort', referenceSort.column === column ? (referenceSort.direction === 1 ? 'ascending' : 'descending') : 'none');
    const control = node('button', label + (referenceSort.column === column ? (referenceSort.direction === 1 ? ' ↑' : ' ↓') : ' ↕'));
    control.type = 'button'; control.dataset.sort = String(column);
    control.onclick = () => {
      referenceSort.direction = referenceSort.column === column ? -referenceSort.direction : 1;
      referenceSort.column = column; renderBenchmarks();
    };
    th.append(control); headings.append(th);
  }
  head.append(headings);
  const sortValue = row => referenceSort.column === 7 ? (Number.isFinite(row[8]) && Number.isFinite(row[7]) && row[7] > 0 ? row[8] / row[7] : null) :
    row[referenceSort.column === 8 ? 9 : referenceSort.column];
  const rows = referenceCache[group].map((row,index) => ({row,index}));
  if (referenceSort.column !== null) rows.sort((a,b) => {
    const av = sortValue(a.row), bv = sortValue(b.row);
    if (referenceSort.column === 0) return referenceSort.direction * String(av).localeCompare(String(bv),locale) || a.index-b.index;
    const validA = Number.isFinite(av), validB = Number.isFinite(bv);
    if (validA !== validB) return validA ? -1 : 1;
    return (validA ? referenceSort.direction * (av-bv) : 0) || a.index-b.index;
  });
  for (const {row} of rows) {
    const tr = node('tr');
    for (const value of [row[0], ...row.slice(1, 4).map(value => metric(value, 2, true)), metric(row[4], 3), metric(row[5], 2), metric(row[6], 2), `${row[8]} / ${row[7]}`, row[9]]) tr.append(node('td', value));
    body.append(tr);
  }
  table.append(head, body); $('referenceTable').replaceChildren(table);
  if (focusedSort !== null) $('referenceTable').querySelector(`[data-sort="${focusedSort}"]`)?.focus({preventScroll:true});
}
function renderAuth() {
  const setup = authStatus && !authStatus.initialized;
  $('confirmLabel').hidden = !setup; $('confirmPassword').required = !!setup;
  $('key').autocomplete = setup ? 'new-password' : 'current-password';
  $('loginButton').textContent = t(setup ? 'setup' : 'connect');
  $('authHelp').textContent = t(setup ? 'setupHelp' : 'loginHelp');
}
async function loadAuthStatus(signal) {
  const current = generation, status = await api('/v1/admin/auth/status', 'GET', undefined, signal);
  if (current !== generation || signal?.aborted) throw new DOMException('Session changed', 'AbortError');
  authStatus = status; authStatusCheckedAt = performance.now();
  renderAuth(); $('key').disabled = false; $('confirmPassword').disabled = false; $('loginButton').disabled = false;
}
function edit(item) {
  $('name').value = item.name; $('model').value = item.model; editingRuntime = item.runtime || '';
  $('multiDevice').checked = item.devices.length > 1; $('advancedDevices').open = item.devices.length > 1;
  $('replicas').value = item.devices.join(','); deviceChoices(item.devices[0]); modelControls(); $('precision').value = item.compute_type;
  for (const [id, field] of [['threads', 'threads'], ['queue', 'queue_size'], ['queueTime', 'queue_timeout'], ['loadTime', 'load_timeout']]) $(id).value = item[field];
  $('language').value = item.language || ''; $('hotwords').value = (item.hotwords || []).join('\n');
  $('offline').checked = item.offline; $('autoDownload').checked = item.auto_download;
  page('deployments'); $('editor').open = true; $('editor').scrollIntoView({block: 'start'});
}
function newProfile(model) {
  $('deploymentForm').reset(); editingRuntime = 'auto';
  if (model) { $('model').value = model; $('name').value = model; }
  modelControls(); page('deployments'); $('editor').open = true; $('name').focus();
}
function hideIssuedKey() { $('keyValue').textContent = ''; $('issuedKey').hidden = true; }
function changeAuthEpoch(reason = null) {
  generation++;
  pendingRefresh?.controller.abort(); pendingRefresh = null;
  const upload = uploadRequest; uploadRequest = null; upload?.abort();
  for (const el of operations.keys()) el.disabled = false;
  operations.clear();
  pageConnection.changeSession(reason);
}
$('loginForm').onsubmit = async event => {
  event.preventDefault(); changeAuthEpoch('login'); $('login').inert = false;
  const current = generation; event.submitter.disabled = true;
  try {
    const setup = !authStatus.initialized;
    const credentials = await api('/v1/admin/auth/' + (setup ? 'setup' : 'login'), 'POST', {
      password: $('key').value, ...(setup ? {confirmPassword:$('confirmPassword').value, setupChallenge:authStatus.setupChallenge} : {})
    });
    if (current !== generation) return;
    key = credentials.token; authStatus = {initialized:true};
    await refresh();
    if (current !== generation) return;
    $('key').value = ''; $('confirmPassword').value = ''; $('login').hidden = true; $('workspace').hidden = false;
    $('logout').hidden = false; $('refresh').hidden = false; if (!reauthenticating) page('overview'); reauthenticating = false; notice(''); pageConnection.retry();
  } catch (error) { if (current === generation) { key = ''; snapshot = null; notice(error.message, true); await loadAuthStatus().catch(() => {}); } }
  finally { if (current === generation) event.submitter.disabled = false; }
};
function clearSession() {
  $('downloadFrame').removeAttribute('src');
  changeAuthEpoch();
  commandData = null; $('commandList').replaceChildren(); $('downloadInstructions').hidden = true;
  $('importForm').reset(); $('uploadProgress').hidden = true; $('uploadStatus').textContent = '';
  key = ''; snapshot = null; hideIssuedKey();
  $('loginForm').reset(); $('keyForm').reset(); $('passwordForm').reset(); $('deploymentForm').reset(); editingRuntime = 'auto';
  for (const id of ['keyList', 'deploymentList', 'modelList', 'devices', 'jobs', 'activeDetails', 'benchmarkList', 'importJobs', 'importedEnvironments']) $(id).replaceChildren();
  $('workspace').hidden = true; $('login').hidden = false; $('logout').hidden = true; $('refresh').hidden = true;
  authStatus = null; $('key').disabled = true; $('confirmPassword').disabled = true; $('loginButton').disabled = true;
}
$('logout').onclick = async () => {
  const current = generation;
  try { await api('/v1/admin/auth/logout', 'POST', {}); } catch { /* local logout also clears expired sessions */ }
  if (current !== generation) return;
  clearSession();
  notice(t('disconnected'));
  // Only the required-data probe enables login; no enabled-looking inert button
  // between a separate status fetch and a subsequent connection restart.
  pageConnection.retry();
};
$('refresh').onclick = () => perform($('refresh'), refresh);
// Same-origin embedded downloads use the live, memory-only management session.
window.localASRDownloads = (path, method = 'GET', body, signal) => {
  if (!key || !path.startsWith('/api/')) return Promise.reject(new Error(t('disconnected')));
  return api('/admin/downloads' + path, method, body, signal);
};
$('locale').onchange = () => { locale = $('locale').value; remember('openlocalasr-language', locale); translate(); };
$('clear').onclick = () => newProfile();
$('manageModels').onclick = () => page('deployments');
$('home').onclick = () => { if (key) page('overview',true); else $('key').focus(); };
$('modelSearch').oninput = renderModels;
$('importModels').onclick = () => page('offline');
$('downloadSettings').onclick = () => openDownloadView('settings');
$('viewDownloads').onclick = () => openDownloadView('tasks');
$('selectedCommands').onclick = () => perform($('selectedCommands'), async () => {
  commandData = await api('/v1/models/' + encodeURIComponent($('model').value) + '/download-commands');
  renderCommands(); $('downloadInstructions').hidden = false; $('downloadInstructions').open = true; page('models');
});
$('deviceChoice').onchange = () => { $('replicas').value = $('deviceChoice').value; editingRuntime = 'auto'; modelControls(); };
$('multiDevice').onchange = () => { if (!$('multiDevice').checked) $('deviceChoice').value = 'cpu'; modelControls(); };
$('availableCommands').onclick = () => perform($('availableCommands'), async () => {
  commandData = await api('/v1/models/' + encodeURIComponent($('commandChoice').value) + '/download-commands');
  renderCommands(); $('downloadInstructions').hidden = false; $('downloadInstructions').open = true;
});
$('downloadSelected').onclick = () => perform($('downloadSelected'), async () => {
  if (!downloadCatalog.host_target) throw new Error(t('deviceMissing'));
  requestedDownloadView = {view:'new', models:[...downloadSelection]};
  page('downloads'); syncDownloadView(requestedDownloadView);
});
$('model').onchange = () => { editingRuntime = 'auto'; modelControls(); };
$('runtimeSelection').onchange = () => { editingRuntime = $('runtimeSelection').value; modelControls(); };
$('replicas').oninput = () => {
  const runtime = snapshot?.[2].runtimes.find(item => item.name === editingRuntime);
  if (runtime && (runtime.engine !== selectedModel()?.execution.engine ||
      (selectedBackend() === 'cuda' && runtime.device !== 'cuda'))) editingRuntime = 'auto';
  modelControls();
};
$('deploymentForm').onsubmit = event => {
  event.preventDefault(); perform(event.submitter, async () => {
    await api('/v1/deployments', 'POST', {name: $('name').value.trim(), model: $('model').value, runtime: editingRuntime, activate:true,
      devices: selectedDevices(), compute_type: $('precision').value,
      threads: Number($('threads').value), queue_size: Number($('queue').value), queue_timeout: Number($('queueTime').value), load_timeout: Number($('loadTime').value),
      language: $('language').disabled ? null : $('language').value.trim() || null,
      hotwords: $('hotwords').disabled ? [] : $('hotwords').value.split('\n').map(value => value.trim()).filter(Boolean),
      auto_download: $('autoDownload').checked, offline: $('offline').checked}); notice(t('saved'));
  });
};
$('runtimeInstall').onclick = () => perform($('runtimeInstall'), async () => {
  await api('/v1/models/' + encodeURIComponent($('model').value) + '/runtime', 'POST', {device: selectedBackend(), offline: $('runtimeOffline').checked});
  editingRuntime = 'auto'; notice(t('runtimeRequested'));
});
$('runtimeCheck').onclick = () => perform($('runtimeCheck'), async () => {
  await api('/v1/runtimes/' + encodeURIComponent($('runtimeCheck').dataset.runtime) + '/check', 'POST', {}); notice(t('environmentChecked'));
});
$('keyForm').onsubmit = event => {
  event.preventDefault(); perform(event.submitter, async () => {
    const data = await api('/v1/keys', 'POST', {name: $('keyName').value});
    $('keyValue').textContent = data.key; $('issuedKey').hidden = false; $('keyForm').reset(); notice(t('keyCreated'));
  });
};
$('hideKey').onclick = hideIssuedKey;
$('referenceGroup').onchange = renderBenchmarks;
$('passwordForm').onsubmit = event => {
  event.preventDefault(); perform(event.submitter, async () => {
    const result = await api('/v1/admin/auth/password', 'POST', {currentPassword:$('currentPassword').value,
      password:$('newPassword').value, confirmPassword:$('newPasswordConfirm').value});
    changeAuthEpoch(); key = result.token; $('passwordForm').reset(); notice(t('passwordChanged')); pageConnection.retry();
  });
};
function selectText(element) {
  const selection = window.getSelection(), range = document.createRange();
  range.selectNodeContents(element); selection.removeAllRanges(); selection.addRange(range);
}
async function copyText(text, source) {
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text);
      return true;
    }
  } catch { /* HTTP origins and denied permissions need the user-gesture fallback. */ }
  const active = document.activeElement, selection = window.getSelection();
  const ranges = Array.from({length: selection.rangeCount}, (_, index) => selection.getRangeAt(index).cloneRange());
  const field = document.createElement('textarea');
  field.value = text; field.readOnly = true; field.tabIndex = -1;
  field.style.cssText = 'position:fixed;top:0;left:0;width:1px;height:1px;opacity:0';
  document.body.append(field);
  let copied = false;
  try {
    field.focus({preventScroll:true}); field.select(); field.setSelectionRange(0, text.length);
    copied = document.execCommand('copy');
  } catch { /* Leave the displayed text selected for manual copying. */ }
  finally {
    field.value = ''; field.remove();
    active?.focus({preventScroll:true});
    selection.removeAllRanges(); ranges.forEach(range => selection.addRange(range));
  }
  if (!copied && source) selectText(source);
  return copied;
}
$('copyKey').onclick = async () => {
  const copied = await copyText($('keyValue').textContent, $('keyValue'));
  notice(t(copied ? 'copied' : 'copyFailed'), !copied);
};
function renderCommands() {
  $('commandModel').textContent = commandData.model + ' · ' + commandData.directory;
  $('commandList').replaceChildren();
  const grouped = new Map();
  for (const command of commandData.commands) {
    const list = grouped.get(command.tool) || []; list.push(command[$('commandShell').value]); grouped.set(command.tool, list);
  }
  for (const [tool, commands] of grouped) {
    const el = node('details'), text = commands.join('\n'), pre = node('pre', text);
    el.append(node('summary', tool), pre, button(t('copyCommands'), async () => {
      const copied = await copyText(text, pre);
      notice(t(copied ? 'commandsCopied' : 'commandsCopyFailed'), !copied);
    }));
    $('commandList').append(el);
  }
}
function renderImports(data) {
  $('importJobs').replaceChildren();
  for (const job of data.jobs) {
    const el = card(job.id, t(job.status));
    if (job.error) el.append(node('p', job.error, 'error'));
    for (const model of job.result?.models || []) el.append(node('p', model.id + ' · ' + t(model.status)));
    for (const environment of job.result?.environments || (job.result?.environment ? [job.result.environment] : [])) el.append(node('p', environment.name));
    $('importJobs').append(el);
  }
  if (!data.jobs.length) $('importJobs').append(node('p', t('noImports')));
  $('importedEnvironments').replaceChildren();
  for (const entry of data.environments) {
    const installed = snapshot[2].runtimes.find(item => item.name === entry.name);
    const job = snapshot[2].jobs.find(item => item.name === entry.name);
    const el = card(entry.name, `${entry.engine} · ${entry.device} · ${entry.target.os}/${entry.target.arch} · Python ${entry.target.python}`);
    el.append(node('p', entry.fingerprint));
    if (entry.requirements.length || entry.constraints.length) el.append(node('pre', [...entry.requirements, ...entry.constraints].join('\n')));
    const install = button(t('installImported'), async () => {
      await api('/v1/offline/environments/' + encodeURIComponent(entry.name) + '/install', 'POST', {});
      notice(t('runtimeRequested'));
    });
    install.disabled = !!installed || job?.status === 'installing';
    el.append(install);
    if (installed || job) el.append(badge(installed?.status || job.status));
    if (job?.error) el.append(node('p', job.error, 'error'));
    if (job?.log) { const log = node('details'); log.append(node('summary', t('install')), node('pre', job.log)); el.append(log); }
    $('importedEnvironments').append(el);
  }
  if (!data.environments.length) $('importedEnvironments').append(node('p', t('noImports')));
}
$('commandShell').onchange = () => { if (commandData) renderCommands(); };
$('refreshModels').onclick = () => perform($('refreshModels'), () => api('/v1/models/refresh', 'POST', {}));
$('importForm').onsubmit = event => {
  event.preventDefault();
  perform(event.submitter, async () => {
    const file = $('importFile').files[0], current = generation;
    if (!pageConnection.ready) throw new Error(t('disconnected'));
    if (!file || file.size > 32 * 1024 ** 3) throw new Error(t('fileTooLarge'));
    $('uploadProgress').hidden = false; $('uploadProgress').value = 0;
    await new Promise((resolve, reject) => {
      const request = new XMLHttpRequest(); uploadRequest = request;
      request.open('POST', '/v1/offline/packages'); request.timeout = 3600000;
       request.setRequestHeader('Authorization', 'Bearer ' + key); request.setRequestHeader('Content-Type', file.name.endsWith('.zip') ? 'application/zip' : 'application/x-bzip2');
      request.upload.onprogress = e => {
        if (current !== generation) return;
        $('uploadProgress').value = e.lengthComputable ? e.loaded / e.total * 100 : 0;
        $('uploadStatus').textContent = `${t('uploading')}: ${Math.round(e.loaded / file.size * 100)}%`;
      };
      request.onerror = request.ontimeout = () => {
        if (current !== generation) return reject(new DOMException('Session changed', 'AbortError'));
        pageConnection.fail(); reject(new Error(t('uploadFailed')));
      };
      request.onabort = () => reject(new DOMException('Upload cancelled', 'AbortError'));
      request.onload = () => {
        if (current !== generation) return reject(new DOMException('Session changed', 'AbortError'));
        pageConnection.status(request.status);
        if (current !== generation) return reject(new DOMException('Session changed', 'AbortError'));
        let result; try { result = JSON.parse(request.responseText); } catch {
          if (request.status < 400) pageConnection.fail();
          return reject(new Error(t('uploadFailed')));
        }
        if (request.status >= 400) return reject(new Error(result.message || t('failed')));
        $('uploadStatus').textContent = t('uploadComplete'); $('importForm').reset(); resolve();
      };
      request.onloadend = () => { if (current === generation && uploadRequest === request) uploadRequest = null; };
      request.send(file);
    });
  });
};
Object.assign(english, {backendPackage:'Complete backend package file path', importPath:'Import from backend path',
  backendPackageHelp:"Path on the service machine, not your browser's machine. In a container use the mounted path inside that container. Only readable regular .tar.bz2 / .zip files without symbolic links are accepted."});
Object.assign(chinese, {backendPackage:'后端导入包完整文件路径', importPath:'从后端路径导入',
  backendPackageHelp:'这是服务所在机器的路径，不是浏览器所在机器的路径。容器部署请填写容器内已挂载的路径。仅接受进程可读的普通 .tar.bz2 / .zip 文件，路径不能包含符号链接。'});
$('pathImportForm').onsubmit = event => {
  event.preventDefault();
  perform(event.submitter, async () => {
    $('pathImportError').textContent = ''; $('backendPackage').removeAttribute('aria-invalid');
    try {
      await api('/v1/offline/packages/path', 'POST', {path:$('backendPackage').value});
      $('pathImportForm').reset();
    } catch (error) {
      if (error.name === 'AbortError') throw error;
      $('pathImportError').textContent = error.message; $('backendPackage').setAttribute('aria-invalid','true');
      $('backendPackage').focus();
    }
  });
};
let reauthenticating = false;
function requireLogin() {
  reauthenticating = !!snapshot;
  changeAuthEpoch('login'); key = ''; authStatus = null;
  $('workspace').hidden = true; $('login').hidden = false; $('login').inert = false;
  $('loginButton').disabled = true; $('logout').hidden = true; $('refresh').hidden = true;
  loadAuthStatus().catch(() => {});
}
translate();
pageConnection.start(async signal => {
  const health = await api('/health', 'GET', undefined, signal);
  if (health.service !== 'OpenLocalASR') throw Error('Unexpected service');
  if (key) await refresh(signal);
  // Before setup, each status request allocates a ten-minute one-use challenge.
  // Keep healthy-page polling from exhausting the shared multi-window quota.
  // A disconnected page must still revalidate auth before opening operations.
  else if (!pageConnection.ready || !authStatus || performance.now() - authStatusCheckedAt >= 60000)
    await loadAuthStatus(signal);
}, requireLogin);
