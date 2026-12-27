/* Credentials stay in memory. Server text is rendered with textContent, never HTML. */
const $ = id => document.getElementById(id);
const english = Object.fromEntries([...document.querySelectorAll('[data-i]'),
  ...$('deploymentForm').content.querySelectorAll('[data-i]')].map(el => [el.dataset.i, el.textContent]));
Object.assign(english, {
  onlineDownloads:'Downloads',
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
  context_prompt: 'Context keywords', decoder_bias: 'Decoder hotwords', noGPU: 'No visible NVIDIA GPU. Check the driver, CUDA_VISIBLE_DEVICES and container GPU access (--gpus).',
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
  onlineDownloads:'在线下载',
  settings:'管理设置', subtitle:'本地模型 · 共享推理服务', refresh:'刷新', logout:'断开连接', connect:'连接服务',
  overview:'服务状态', models:'模型选择', deployments:'模型设置', access:'接入与 Key', appearance:'外观',
  headless:'关闭浏览器不会停止识别服务。服务就绪、环境检查与硬件发现分别展示。',
  serviceState:'服务状态', activeModel:'当前活动模型', sessions:'正在识别', activeSettings:'当前模型配置', manageModels:'管理模型',
  hardware:'主机设备', hardwareHelp:'发现 GPU 不代表推理环境可用或模型已通过推理测试。',
  modelHelp:'选择模型后配置。推理引擎、配套环境与支持的设置跟随模型；已下载权重不代表服务已就绪。', searchModels:'查找模型',
  persist:'配置保存到服务器，启动时恢复。更新部署前会等待当前会话结束。', editDeployment:'新建 / 编辑模型配置',
  name:'配置名称 / 对外模型名称', model:'模型制品', replicas:'副本设备（逗号分隔）', precision:'模型推理精度',
  runtime:'模型配套推理环境', runtimeHelp:'自动匹配本模型已检查的推理环境。CUDA 环境也可用于 CPU；CPU 环境不能用于 GPU。若仅有权重，请下载含完整环境的包。',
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
  context_prompt:'上下文关键词', decoder_bias:'解码热词', noGPU:'未发现可见 NVIDIA GPU，请检查驱动、CUDA_VISIBLE_DEVICES 和容器 GPU 透传（--gpus）。', cpuCores:'CPU 逻辑核心',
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
let key = '', snapshot = null, generation = 0, pendingRefresh = null;
let authStatus = null, referenceCache = null, authStatusCheckedAt = -Infinity;
let uploadRequest = null;
Object.assign(english, {
  offlinePackages:'Offline packages', refreshModels:'Refresh local models',
  modelDirectoryHelp:'Place complete model files under this server directory / model ID, then refresh. Directory discovery does not verify recognition quality.',
  offlineHelp:'Prepare models and dependencies with openlocalasr-downloader on an online machine. Import its ZIP here. Identical content is reused; conflicting models are rejected and custom environments remain isolated. Import only packages from trusted sources: dependency wheels contain executable code.',
  importFile:'Downloader package (.zip, up to 32 GiB)', importPackage:'Import package', importJobs:'Import results',
  runtimeSelection:'Select compatible environment', automaticEnvironment:'Automatic paired environment',
  importedSelection:'For an unbound wheel collection, select the checked environment explicitly.',
  noImports:'No packages imported yet.', verifying:'Verifying package', uploadComplete:'Upload complete; verifying and importing in the background.',
  uploading:'Uploading', installImported:'Install offline environment', packageImported:'Package imported',
  imported:'Imported', reused:'Reused', fileTooLarge:'Package exceeds 32 GiB.', uploadFailed:'Upload failed or interrupted.'
});
Object.assign(chinese, {
  offlinePackages:'离线导入包', refreshModels:'刷新本地模型',
  modelDirectoryHelp:'将完整模型文件放到以下服务端目录 / 模型 ID 下，然后刷新。目录发现不代表已验证识别效果。',
  offlineHelp:'在联网机器上使用 openlocalasr-downloader 准备模型和依赖，在此导入其 ZIP 包。相同内容复用，冲突模型拒绝覆盖，定制环境隔离保存。仅导入可信来源的包：依赖 wheel 包含可执行代码。',
  importFile:'下载器导入包（.zip，最大 32 GiB）', importPackage:'导入包', importJobs:'导入结果',
  runtimeSelection:'选择兼容环境', automaticEnvironment:'自动匹配配套环境', noImports:'尚未导入任何包。',
  importedSelection:'未绑定模型的依赖包需手动选择已检查的环境。',
  verifying:'正在校验导入包', uploadComplete:'上传完成，正在后台校验并导入。', uploading:'上传中',
  installImported:'离线安装环境', packageImported:'导入完成', imported:'已导入', reused:'已复用', fileTooLarge:'导入包超过 32 GiB。', uploadFailed:'上传失败或中断。'
});
Object.assign(english, {
  key:'Management password', save:'Deploy & activate', setup:'Create management password',
  createAndSignIn:'Create password and sign in', signIn:'Sign in', loginTitle:'Administrator sign-in',
  mismatch:'Passwords do not match. Enter the same password twice.',
  setupComplete:'A management password has already been set. Sign in to continue.',
  setupHelp:'Choose your own password (12–1024 characters) and enter it twice. Use it to sign in on future visits, including after a restart.',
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
  key:'管理密码', save:'部署并启用', setup:'创建管理密码', confirmPassword:'确认密码',
  createAndSignIn:'创建密码并登录', signIn:'登录', loginTitle:'管理员登录',
  mismatch:'两次输入的密码不一致，请重新确认。', setupComplete:'管理密码已设置，请使用已设置的密码登录。',
  setupHelp:'首次使用，请自行设置 12–1024 个字符的密码，并再次输入确认。以后访问管理页面（包括服务重启后）请用此密码登录。',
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
  availableModels:'Models with local files', downstreamCount:'Enabled downstream keys', modelBytes:'Model files',
  directory:'Model directory', queued:'Queued',
  downloading:'Downloading', importing:'Importing', stopped:'Stopped', paused:'Paused', unknown:'Unknown',
  languages:'Main languages', engine:'Inference engine', realtime:'Realtime', yes:'Yes', no:'No',
  replicaHelp:'Select multiple GPUs for one full replica per GPU, not model sharding. Only ready deployments can recognize audio.', retry:'Retry', stop:'Stop',
  importFile:'Downloader package (.tar.bz2 / .zip, up to 32 GiB)',
  modelHelp:'Select one or more cards, then review download settings. A download does not activate the model.',
  offlineHelp:'Import a downloader tar.bz2 or legacy ZIP. Models and environments are verified together; identical content is reused and conflicting content is rejected.'});
Object.assign(chinese, {models:'可用模型', deployments:'模型部署', access:'下游管理',
  availableModels:'本机已有权重', downstreamCount:'启用的下游 Key 数', modelBytes:'模型文件',
  directory:'模型目录', localModelsGroup:'本机可用', downloadableGroup:'可下载', queued:'排队中',
  localHelp:'本机已发现模型文件。环境安装与推理就绪是不同状态，请在模型部署页确认。', taskGroup:'下载与导入任务',
  downloading:'下载中', importing:'导入中', stopped:'已停止', paused:'已暂停', unknown:'未知',
  languages:'主要语言', engine:'推理引擎', realtime:'Realtime', yes:'是', no:'否',
  replicaHelp:'可多选 GPU，每张卡运行一个完整副本，不切分模型。仅已就绪的部署可识别。', retry:'重试', stop:'停止',
  importFile:'下载器导入包（.tar.bz2 / .zip，最大 32 GiB）',
  modelHelp:'可多选模型卡，再确认下载设置。下载不会自动启用模型。',
  offlineHelp:'导入下载器 tar.bz2 或旧版 ZIP。批量核实模型与环境，复用相同内容并拒绝冲突覆盖。'});
let downloadCatalog = null, downloadSettings = null, downloadJobs = [];
Object.assign(english, {singleDevice:'Device', advanced:'Advanced settings', savedDevices:'Saved devices', unsaved:'Unsaved edits',
  newModel:'Not deployed', duplicateName:'This profile name is already in use. Choose a different name in Advanced settings.',
  placement:'Worker placement', jumpDownloads:'Browse downloads', noDeployments:'Download or import a model to create your first deployment.',
  jumpLocal:'Back to local models', modelDetails:'Model details', selectDownload:'Select for download', selectedDownload:'✓ Selected',
  availableEnvironment:'Environment available',
  singleHelp:'Only the active profile loads. Switching waits for idle workers. Saved profiles return on restart.',
  sharedHelp:'All saved profiles load together. The active model is the default for recognition.',
  bound:'Paired environment', unbound:'No paired environment', fileReady:'Files present', weightsOnly:'Weights only',
  installHint:'Install from Advanced settings or import a complete package.', incompatible:'Select a compatible environment in Advanced settings.',
  notLocal:'Local files missing', savedProfile:'Profile saved', useSaved:'Activate saved profile', checkResult:'Last check',
  exportComplete:'Package exported', cached:'Cached', building:'Packaging', finishedFiles:'Files downloaded', taskRunning:'In progress',
  prepared:'Prepared', partial:'Partial availability', deviceHint:'Select at least one device (up to 32 replicas).',
  deviceUnavailable:'Device not discovered; reconnect it or explicitly choose another device',
  environment:'Runtime environment', languages:'Supported languages', modelBytes:'Complete model files', realtimeBadge:'Realtime · Native streaming', segmentedBadge:'Non-Realtime · WS segments', auxiliaryBadge:'Non-Realtime · Punctuation'});
Object.assign(chinese, {singleDevice:'部署设备', advanced:'高级设置', reset:'放弃修改', saveOnly:'保存但不切换', savedDevices:'已保存设备', unsaved:'尚未保存',
  newModel:'未部署', duplicateName:'配置名称已占用，请在高级设置中更换名称。',
  placement:'工作进程实际设备', jumpDownloads:'查看可下载模型', noDeployments:'请先下载或导入模型，再创建部署。',
  jumpLocal:'返回本机模型', modelDetails:'模型详情', selectDownload:'选择下载', selectedDownload:'✓ 已选择',
  availableEnvironment:'可下载配套环境',
  singleHelp:'仅加载活动模型，空闲时可切换。已保存的配置会在重启后恢复。',
  sharedHelp:'所有已保存配置同时加载，活动模型是默认识别模型。',
  bound:'配套环境', unbound:'未绑定配套环境', fileReady:'已有模型文件', weightsOnly:'仅权重',
  installHint:'可在高级设置中安装，或导入完整模型包。', incompatible:'请在高级设置中选择兼容环境。',
  notLocal:'本机缺少模型文件', savedProfile:'配置已保存', useSaved:'启用已保存配置', checkResult:'上次检查',
  exportComplete:'导出完成', cached:'已缓存', building:'打包中', finishedFiles:'文件已下载', taskRunning:'进行中',
  prepared:'已准备', partial:'部分副本可用', deviceHint:'请至少选择一个设备，最多 32 个副本。',
  deviceUnavailable:'未探测到设备；请重新连接或明确选择其他设备',
  environment:'运行环境', languages:'支持语言', modelBytes:'模型全部文件', realtimeBadge:'Realtime · 原生实时', segmentedBadge:'非 Realtime · WS 分段预览', auxiliaryBadge:'非 Realtime · 标点'});
const downloadSelection = new Set();
const expandedModels = new Set();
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
    ...(path.startsWith('/v1/admin/auth/') ? window.settingsAccess?.headers : {}),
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
      operations.delete(el); if (el) el.disabled = false;
    }
  }
}
function card(title, description) { const el = node('article', undefined, 'card'); el.append(node('h3', title), node('p', description)); return el; }
function badge(state, label = t(state)) { const el = node('span', label, 'badge'); el.dataset.state = state; return el; }
function options(select, values) {
  const value = select.value, signature = JSON.stringify(values);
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
function modelReference(root, model) {
  root.replaceChildren();
  const reference = referenceCache?.asr.find(row => row[0] === model.name);
  if (reference) {
    root.append(node('p', t('referenceShort')), detailList([
      [t('testDate'), referenceCache.date], [t('testHardware'), referenceHardware()],
      ['CER · 中文', metric(reference[1], 2, true)], ['WER · English', metric(reference[2], 2, true)],
      ['RTF', metric(reference[4], 3)], [t('successCount'), reference[8] + ' / ' + reference[7]]
    ]));
  } else root.append(node('p', t('noReference')));
  root.append(button(t('benchmarkOpen'), () => page('benchmarks', true)));
}
const deploymentCards = new Map();
const extraDrafts = new Set();
const numericFields = ['threads', 'queue_size', 'queue_timeout', 'load_timeout'];
function modelGPUs(model) {
  return model.execution.devices.includes('cuda') ? [...snapshot[1].gpus].sort((a,b) => a.index - b.index) : [];
}
function binding(gpu) { return 'cuda:' + gpu.index; }
function deviceList(field) { return field.value ? field.value.split(',').map(value => value.trim()) : []; }

// A card owns its controls. Polls only reconcile server state; inputs, open
// sections, text selection and focus survive updates to other profiles.
class DeploymentCard {
  constructor(model, saved) {
    this.form = $('deploymentForm').content.firstElementChild.cloneNode(true);
    this.form.dataset.model = model.name;
    this.fields = this.form.elements;
    this.find = selector => this.form.querySelector(selector);
    this.action = id => this.find(`[data-action="${id}"]`);
    this.model = model;
    this.saved = saved;
    this.reset();
    this.form.oninput = event => {
      if (event.target.closest('.device-options')) return;
      this.edited();
      this.draw();
    };
    this.form.addEventListener('invalid', () => { this.find('.advanced').open = true; }, true);
    this.form.onsubmit = event => {
      event.preventDefault();
      const activate = event.submitter !== this.action('saveOnly');
      const fields = this.fields;
      const data = {name:fields.namedItem('name').value, model:model.name, activate,
        devices:deviceList(fields.devices), compute_type:fields.compute_type.value, runtime:fields.runtime.value,
        language:fields.language.disabled ? null : fields.language.value.trim() || null,
        hotwords:fields.hotwords.disabled ? [] : fields.hotwords.value.split('\n').map(value => value.trim()).filter(Boolean),
        auto_download:fields.auto_download.checked, offline:fields.offline.checked};
      for (const key of numericFields) data[key] = Number(fields[key].value);
      const pendingName = [...deploymentCards.values()].some(card => card !== this && card.saving === data.name);
      if (!this.saved && (pendingName || snapshot[3].deployments.some(item => item.name === data.name))) {
        this.find('.advanced').open = true;
        fields.namedItem('name').focus();
        this.feedback(t('duplicateName'), true);
        return;
      }
      const current = generation, revision = this.revision;
      this.run(async () => {
        this.saving = data.name;
        await api('/v1/deployments', 'POST', data);
        if (generation !== current) return;
        this.submitted = data.name;
        if (revision === this.revision) this.dirty = false;
      }, 'savedProfile');
    };
    this.action('activate').onclick = () => this.run(() => api('/v1/models/active', 'PUT', {model:this.saved.name}));
    this.action('remove').onclick = () => this.run(() => api('/v1/deployments/' + encodeURIComponent(this.saved.name), 'DELETE'));
    this.action('install').onclick = () => this.run(() => api('/v1/models/' + encodeURIComponent(model.name) + '/runtime',
      'POST', {device:this.backend, offline:this.fields.runtimeOffline.checked}), 'runtimeRequested');
    this.action('check').onclick = () => this.run(() => api('/v1/runtimes/' + encodeURIComponent(this.runtime.name) + '/check', 'POST', {}), 'environmentChecked');
    this.action('reset').onclick = () => {
      if (!this.saved && extraDrafts.delete(model.name)) renderDeployments();
      else { this.reset(); this.find('.primary').focus(); }
    };
    this.action('add').onclick = () => {
      extraDrafts.add(model.name); renderDeployments();
      const draft = deploymentCards.get(model.name + ':');
      draft.find('.advanced').open = true; draft.fields.namedItem('name').focus();
    };
  }
  feedback(text, error = false) {
    const el = this.find('.feedback');
    el.textContent = text; el.classList.toggle('error', error);
  }
  edited() {
    this.dirty = true; this.revision++;
    this.feedback('');
  }
  async run(operation, message) {
    if (this.busy) return;
    const current = generation;
    this.busy = true; this.form.setAttribute('aria-busy', 'true');
    this.feedback('');
    try {
      await operation();
      if (generation !== current) return;
      if (message) this.feedback(t(message));
      // An already-running poll may predate this mutation.
      if (pendingRefresh) await pendingRefresh.task;
      if (generation === current) await refresh();
    } catch (error) {
      if (generation === current && error.name !== 'AbortError') this.feedback(error.message, true);
    } finally {
      this.saving = null; this.busy = false; this.form.removeAttribute('aria-busy');
    }
  }
  reset() {
    const fields = this.fields, saved = this.saved, gpus = modelGPUs(this.model);
    this.form.reset(); this.dirty = false; this.revision = 0; this.feedback('');
    fields.namedItem('name').value = saved?.name ?? (extraDrafts.has(this.model.name) ? '' : this.model.name);
    fields.devices.value = saved ? saved.devices.join(',') : gpus.length ? binding(gpus[0]) : 'cpu';
    if (saved) {
      for (const key of numericFields) fields[key].value = saved[key];
      fields.language.value = saved.language || '';
      fields.hotwords.value = saved.hotwords.join('\n');
      fields.offline.checked = saved.offline; fields.auto_download.checked = saved.auto_download;
    }
    this.draw(saved?.runtime ?? 'auto', saved?.compute_type ?? 'default');
  }
  devices(values) {
    const gpus = modelGPUs(this.model), root = this.find('.device-options');
    // Controls survive polls even when identical GPUs exchange indices.
    const inventory = this.inventory = new Map([['cpu','cpu']]);
    for (const gpu of gpus) {
      inventory.set(binding(gpu), binding(gpu));
      if (gpu.uuid) inventory.set('cuda:' + gpu.uuid, binding(gpu));
    }
    const choices = [['cpu','CPU'], ...gpus.map(gpu => [binding(gpu), `${binding(gpu)} · ${gpu.name}`])];
    const signature = JSON.stringify(choices);
    if (root.dataset.signature !== signature) {
      const focused = root.contains(document.activeElement) && document.activeElement.value;
      root.dataset.signature = signature; root.replaceChildren();
      for (const [value, label] of choices) {
        const control = node('input'), wrapper = node('label');
        control.type = 'checkbox'; control.value = value;
        control.onchange = () => {
          const current = deviceList(this.fields.devices);
          const next = current.filter(device => this.inventory.has(device) && this.inventory.get(device) !== value &&
            (!control.checked || (value !== 'cpu' && device !== 'cpu')));
          if (control.checked) next.push(value);
          this.fields.devices.value = next.join(','); this.edited(); this.draw();
        };
        wrapper.append(control, node('span', label)); root.append(wrapper);
        if (focused === value) control.focus({preventScroll:true});
      }
    }
    for (const control of root.querySelectorAll('input')) control.checked = values.some(device => inventory.get(device) === control.value);
    this.find('.bindings').textContent = gpus.filter(gpu => gpu.uuid).map(gpu => `${binding(gpu)} = cuda:${gpu.uuid}`).join(' · ');
    const missing = values.filter(device => !inventory.has(device));
    this.savedDeviceMissing = this.saved?.devices.some(device => !inventory.has(device));
    const error = !values.length || values.length > 32 ? t('deviceHint') :
      missing.length ? `${missing.join(', ')} · ${t('deviceUnavailable')}` : '';
    this.fields.devices.setCustomValidity(error);
    this.find('.device-error').textContent = error;
    return !error;
  }
  environment(selected, valid) {
    const {model, backend, fields} = this, engine = model.execution.engine;
    const belongs = item => item.engine === engine && (!item.model || item.model === model.name);
    const compatible = snapshot[2].runtimes.filter(item => belongs(item) && item.status === 'ready' &&
      (backend !== 'cuda' || item.device === 'cuda'));
    const choices = [['auto', t('automaticEnvironment')], ['', t('current')], ...compatible.map(item => [item.name, item.name])];
    if (!choices.some(([key]) => key === selected)) choices.push([selected, `${selected} · ${t('runtimeMissing')}`]);
    options(fields.runtime, choices); fields.runtime.value = selected;
    const preferred = compatible.find(item => item.preferred && item.device === backend) || compatible.find(item => item.preferred);
    const cpuOnly = backend === 'cuda' && !preferred && snapshot[2].runtimes.some(item =>
      item.model === model.name && item.preferred && item.device === 'cpu');
    const name = selected === 'auto' ? preferred?.name || `${engine}-${backend}` : selected;
    const runtime = this.runtime = selected === 'auto' && cpuOnly ? null : compatible.find(item => item.name === name);
    const incompatible = selected && selected !== 'auto' && !runtime;
    fields.runtime.setCustomValidity(incompatible ? t('incompatible') : '');
    const jobs = snapshot[2].jobs.filter(item => belongs(item) && item.device === backend &&
      (item.model || item.name === name || this.bundleName === item.name));
    const installing = jobs.some(item => item.status === 'installing' && (item.model || item.name === name));
    const status = incompatible ? t('incompatible') : installing ? t('installing') :
      !selected || !engine ? t('current') : runtime ? t('runtimeReady') :
      `${t('runtimeMissing')} · ${t('installHint')}`;
    this.find('.environment').textContent = `${backend.toUpperCase()} · ${status}`;
    this.find('.runtime-summary').textContent = [model.execution.adapter, engine && name,
      runtime?.check && `${t('checkResult')}: ${t(backend === 'cpu' || runtime.check.device_available ? 'deviceAvailable' : 'deviceMissing')}`,
      selected === 'auto' && !runtime && compatible.length > 0 && t('importedSelection')].filter(Boolean).join(' · ');
    this.action('install').disabled = !engine || !valid || installing || runtime?.device === backend;
    this.action('check').disabled = !runtime;
    const bundles = this.find('.bundles');
    const entries = snapshot[5].environments.filter(item => belongs(item) && item.device === backend &&
      !compatible.some(runtime => runtime.name === item.name));
    const signature = JSON.stringify([locale, entries.map(item => item.name), jobs.map(job => job.status)]);
    if (signature !== bundles.dataset.signature) {
      bundles.replaceChildren(); bundles.dataset.signature = signature;
      for (const entry of entries) {
        const install = node('button', `${t('installImported')} · ${entry.name}`);
        install.type = 'button'; install.disabled = jobs.some(job => job.name === entry.name && job.status === 'installing');
        install.onclick = () => this.run(() => {
          this.bundleName = entry.name;
          return api('/v1/offline/environments/' + encodeURIComponent(entry.name) + '/install', 'POST', {});
        }, 'runtimeRequested');
        bundles.append(install);
      }
    }
    const logs = this.find('.jobs');
    for (const el of [...logs.children]) if (!jobs.some(job => job.name === el.dataset.job)) el.remove();
    for (const job of jobs) {
      let log = logs.querySelector(`[data-job="${CSS.escape(job.name)}"]`);
      if (!log) {
        log = node('details'); log.dataset.job = job.name;
        log.append(node('summary'), node('pre'), node('p', '', 'error')); logs.append(log);
      }
      log.firstChild.textContent = `${job.name} · ${t(job.status)} · ${job.step}/${job.steps}`;
      log.querySelector('pre').textContent = job.log || '';
      log.lastChild.textContent = job.error || '';
    }
  }
  draw(runtime = this.fields.runtime.value, precision = this.fields.compute_type.value) {
    const {model, saved, fields, find, action} = this;
    const values = deviceList(fields.devices), valid = this.devices(values);
    this.backend = values.some(device => device.startsWith('cuda:')) ? 'cuda' : 'cpu';
    if (this.locale !== locale) {
      this.locale = locale;
      this.form.querySelectorAll('[data-i]').forEach(el => el.textContent = t(el.dataset.i));
      modelReference(find('.reference'), model);
    }
    const profile = model.execution;
    const precisions = (profile.precisions[this.backend] || ['default']).filter(value =>
      !values.includes('cpu') || profile.precisions.cpu.includes(value));
    options(fields.compute_type, precisions.map(value => [value, value === 'default' ? t('defaultPrecision') : value]));
    if (precisions.includes(precision)) fields.compute_type.value = precision;
    fields.language.disabled = !model.capabilities.language;
    fields.hotwords.disabled = model.capabilities.hotwords === 'none';
    fields.language.closest('label').hidden = fields.language.disabled;
    fields.hotwords.closest('label').hidden = fields.hotwords.disabled;
    find('.hotwords-hint').textContent = fields.hotwords.disabled ? '' : t(model.capabilities.hotwords);
    this.environment(runtime, valid);
    const live = saved && snapshot[0].deployments.find(item => item.name === saved.name && item.model === model.name);
    const active = saved && snapshot[3].default === saved.name;
    const status = live?.status || (saved ? 'standby' : 'newModel');
    const partial = status === 'ready' && live.replicas.some(replica => replica.status !== 'ready');
    this.form.dataset.profile = saved?.name || '';
    fields.namedItem('name').readOnly = !!saved;
    find('h3').textContent = model.title;
    find('.identity').textContent = [model.name, saved && saved.name !== model.name && saved.name].filter(Boolean).join(' · ');
    const states = find('.states');
    const labels = [active && 'activeModel', partial ? 'partial' : status, !model.installed && 'notLocal', this.dirty && 'unsaved'].filter(Boolean);
    const signature = JSON.stringify([locale, labels]);
    if (states.dataset.signature !== signature) {
      states.replaceChildren(...labels.map(label => badge(label))); states.dataset.signature = signature;
    }
    const line = find('.live');
    line.hidden = !saved;
    if (saved) {
      line.replaceChildren(node('span', `${t('savedDevices')}: ${saved.devices.join(', ')}`));
      if (live) {
        line.append(node('span', `${t('sessionCount')}: ${live.replicas.reduce((n, r) => n + r.sessions, 0)} · ${t('queued')}: ${live.waiting}`));
        for (const replica of live.replicas) line.append(badge(replica.status, `${replica.device} · ${t(replica.status)}`));
      }
    }
    find('.failure').textContent = live?.error || '';
    const placement = find('.placement');
    const workers = live?.replicas.filter(replica => replica.placement?.uuid) || [];
    placement.hidden = !workers.length;
    placement.querySelector('div').replaceChildren(...workers.map(replica =>
      node('p', `${replica.device} · ${replica.placement.name} · ${replica.placement.uuid}`)));
    find('.primary').disabled = !valid || !fields.runtime.validity.valid;
    action('activate').hidden = !saved || active;
    action('activate').textContent = t(this.dirty ? 'useSaved' : 'default');
    action('activate').disabled = !!this.savedDeviceMissing;
    action('saveOnly').hidden = !snapshot[3].default || !!active;
    action('saveOnly').disabled = find('.primary').disabled;
    action('saveOnly').title = t(snapshot[0].servingMode + 'Help');
    action('reset').hidden = !this.dirty && (saved || !extraDrafts.has(model.name));
    action('remove').hidden = !saved;
    action('add').hidden = !saved || !model.installed || extraDrafts.has(model.name);
  }
}
function renderDeployments() {
  const [models,,, config] = snapshot, root = $('deploymentList'), keep = new Set();
  $('deploymentMode').textContent = `${t(models.servingMode)} · ${t(models.servingMode + 'Help')}`;
  for (const model of models.models) {
    const profiles = config.deployments.filter(item => item.model === model.name);
    const draftKey = model.name + ':', draft = deploymentCards.get(draftKey);
    if (draft?.submitted && profiles.some(item => item.name === draft.submitted)) {
      deploymentCards.delete(draftKey); extraDrafts.delete(model.name);
      deploymentCards.set(draftKey + draft.submitted, draft);
    }
    if (model.installed && (!profiles.length || extraDrafts.has(model.name))) profiles.push(null);
    for (const saved of profiles) {
      const key = draftKey + (saved?.name || '');
      keep.add(key);
      let card = deploymentCards.get(key);
      if (!card) {
        card = new DeploymentCard(model, saved); deploymentCards.set(key, card); root.append(card.form);
      } else {
        const changed = JSON.stringify(saved) !== JSON.stringify(card.saved);
        card.model = model; card.saved = saved;
        if (changed && !card.dirty) card.reset();
        else card.draw();
      }
    }
  }
  for (const [key, card] of deploymentCards) if (!keep.has(key)) {
    const focused = card.form.contains(document.activeElement);
    card.form.remove(); deploymentCards.delete(key);
    if (focused) (root.querySelector('button.primary:not(:disabled)') || $('findModels')).focus({preventScroll:true});
  }
  root.querySelector('.empty')?.remove();
  if (!keep.size) root.append(node('p', t('noDeployments'), 'empty'));
}
english.defaultPrecision = 'Model default'; chinese.defaultPrecision = '模型默认';
english.retrying = 'Source rate limited; waiting to retry'; chinese.retrying = '下载源限流，等待重试';
function renderModels() {
  const focusRoot = ['modelList','modelBatches','localModels'].find(id => $(id).contains(document.activeElement));
  const focused = focusRoot && document.activeElement.closest('[data-model]')?.dataset.model;
  const focusedJob = focusRoot && document.activeElement.closest('[data-job]')?.dataset.job;
  const focusedAction = document.activeElement?.dataset.action;
  for (const details of $('page-models').querySelectorAll('details[data-model-key]')) {
    if (details.open) expandedModels.add(details.dataset.modelKey);
    else expandedModels.delete(details.dataset.modelKey);
  }
  const query = $('modelSearch').value.trim().toLowerCase();
  $('modelList').replaceChildren(); $('modelBatches').replaceChildren(); $('localModels').replaceChildren();
  const all = snapshot[0].models;
  const visible = item => `${item.title} ${item.name} ${item.runtime}`.toLowerCase().includes(query);
  const active = downloadJobs.filter(job => job.kind !== 'preparation').slice().reverse();
  const busy = new Set(active.filter(job => ['queued','running','paused'].includes(job.status)).flatMap(job => job.plan.models.map(item => item.id)));
  const imports = snapshot[5].jobs.filter(job => ['verifying','importing'].includes(job.status));
  for (const job of imports) for (const name of job.models || []) busy.add(name);
  const offered = new Set(downloadCatalog.models.map(model => model.id));
  for (const item of all) {
    if (item.download && !['error','ready','cancelled','stopped'].includes(item.download.state)) {
      busy.add(item.name);
      if (visible(item)) $('modelBatches').append(card(item.title, t('downloading')));
    }
    if (item.installed || busy.has(item.name) || !offered.has(item.name)) downloadSelection.delete(item.name);
    if (!item.installed || !visible(item)) continue;
    const runtimes = snapshot[2].runtimes.filter(runtime => runtime.model === item.name && runtime.preferred && runtime.status === 'ready');
    const environment = runtimes.length ?
      `${t('bound')}: ${runtimes.map(runtime => runtime.device.toUpperCase()).join(' / ')}` : t('unbound');
    const el = modelCard(item, 'local', () => {
      page('deployments');
      const form = $('deploymentList').querySelector(`[data-model="${CSS.escape(item.name)}"]`);
      form?.scrollIntoView({block:'start'}); form?.querySelector('input[type=checkbox]')?.focus({preventScroll:true});
    }, environment);
    if (busy.has(item.name)) el.querySelector('.states').append(badge('running',t('taskRunning')));
    $('localModels').append(el);
  }
  for (const job of active) {
    if (query && !job.plan.models.some(model => visible({title:model.title,name:model.id,runtime:model.runtime}))) continue;
    const batch = card(job.plan.models.map(model => model.title).join(' · '), '');
    batch.classList.add('download-batch'); batch.dataset.job = job.id; batch.dataset.status = job.status;
    batch.append(node('code', job.id), badge(job.status, t(job.status === 'ready' ?
      job.import_result ? 'taskComplete' : 'exportComplete' : job.status === 'running' ? 'taskRunning' : job.status)));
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
        const state = component?.state || 'queued';
        line.append(node('strong', item.title), badge(state, t(state === 'ready' ? 'finishedFiles' : state === 'running' ? 'taskRunning' : state)));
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
      batch.append(node('p', `${group.models.join(', ')} · ${group.title || group.recipe.engine} · ${parts.filter(item => ['ready','cached'].includes(item.state)).length} / ${parts.length || '—'}`, 'task-summary'));
    }
    const controls = node('div', undefined, 'actions');
    const detail = button(t('taskDetails'), () => openDownloadView('task',job.id)); detail.dataset.action='details'; controls.append(detail);
    if (['error','stopped','cancelled','paused'].includes(job.status)) { const retry = button(t(job.status === 'paused' ? 'resume' : 'retry'), () => api('/admin/downloads/api/jobs/' + job.id + (job.status === 'paused' ? '/resume' : '/retry'), 'POST', {})); retry.dataset.action = 'retry'; controls.append(retry); }
    if (['running','queued'].includes(job.status)) { const stop = button(t('stop'), () => api('/admin/downloads/api/jobs/' + job.id + '/stop', 'POST', {})); stop.dataset.action = 'stop'; controls.append(stop); }
    if (job.status === 'ready' && job.export_path && !job.import_result) { const start = button(t('importPackage'), () => api('/admin/downloads/api/jobs/' + job.id + '/import', 'POST', {})); start.dataset.action = 'import'; controls.append(start); }
    batch.append(controls); $('modelBatches').append(batch);
  }
  for (const job of imports) {
    const batch = card(job.id, t(job.status)); batch.classList.add('download-batch');
    for (const name of job.models || []) {
      const item = all.find(item => item.name === name);
      if (item) batch.append(modelCard(item, 'busy', null, null, job.id));
    }
    $('modelBatches').append(batch);
  }
  $('taskGroup').hidden = !$('modelBatches').children.length;
  for (const item of all.filter(item => !item.installed && item.downloadable && offered.has(item.name) && !busy.has(item.name) && visible(item))) {
    $('modelList').append(modelCard(item, 'missing', () => {
      if (downloadSelection.has(item.name)) downloadSelection.delete(item.name);
      else downloadSelection.add(item.name);
      renderModels();
    }));
  }
  $('downloadSelected').disabled = !downloadSelection.size;
  $('downloadSelected').textContent = t('downloadSelected') + (downloadSelection.size ? ` (${downloadSelection.size})` : '');
  for (const id of ['localModels','modelList']) if (!$(id).children.length) $(id).append(node('p', t('noModels')));
  if (focused && focusedAction) $(focusRoot).querySelector(`[data-model="${CSS.escape(focused)}"] [data-action="${CSS.escape(focusedAction)}"]`)?.focus({preventScroll:true});
  else if (focusedJob && focusedAction) $(focusRoot).querySelector(`[data-job="${CSS.escape(focusedJob)}"] [data-action="${CSS.escape(focusedAction)}"]`)?.focus({preventScroll:true});
}
const languageNames = new Map();
function languageName(code) {
  const key = locale + ':' + code;
  if (!languageNames.has(key)) {
    try { languageNames.set(key, new Intl.DisplayNames([locale], {type:'language'}).of(code)); }
    catch { languageNames.set(key, code); }
  }
  return languageNames.get(key);
}
function modelCard(item, state, action, environment, owner = state) {
  const info = downloadCatalog?.models.find(model => model.id === item.name);
  const el = node('article', undefined, `card model-card ${state}`);
  el.dataset.model = item.name;
  const bytes = info?.inventory?.download_bytes, codes = info?.languages.codes || [];
  const size = !Number.isFinite(bytes) ? '—' : bytes > 0 && bytes < 1000 ? '< 0.000001 GB' : `${(bytes/1e9).toFixed(bytes < 1e7 ? 6 : 3)} GB`;
  const languages = codes.map(languageName);
  const short = languages.slice(0,2).join(' / ') + (codes.length > 2 ? ` +${codes.length - 2}` : '');
  const states = node('div', undefined, 'states');
  states.append(badge(state, t(state === 'local' ? 'fileReady' : state === 'busy' ? 'importing' : 'downloadableGroup')));
  el.append(node('h3', item.title), states, node('p', [short,size].filter(Boolean).join(' · ')));
  if (state === 'missing') environment = t(info.environment.supported ? 'availableEnvironment' : 'weightsOnly');
  if (environment) el.append(node('p', environment));
  if (action) {
    const selected = downloadSelection.has(item.name);
    const control = node('button', t(state === 'local' ? 'deployments' : selected ? 'selectedDownload' : 'selectDownload'));
    control.dataset.action = 'model';
    control.setAttribute('aria-label', `${control.textContent} · ${item.title}`);
    control.onclick = action;
    if (state === 'missing') {
      control.setAttribute('aria-pressed', String(selected));
      el.classList.toggle('selected', selected);
      el.onclick = event => {
        if (event.target.closest('details,button')) return;
        control.focus({preventScroll:true}); control.click();
      };
    }
    el.append(control);
  }
  const details = node('details'), summary = node('summary', t('modelDetails'));
  details.dataset.modelKey = owner + ':' + item.name;
  details.open = expandedModels.has(details.dataset.modelKey);
  summary.dataset.action = 'model-details';
  details.append(summary, node('span', t((info?.category || 'segmented') + 'Badge'), 'badge'),
    detailList([[t('environment'), info?.environment.title || item.runtime], [t('modelBytes'), size]]));
  if (info?.benchmark) details.append(detailList([['CER · 中文', metric(info.benchmark.CER, 2, true)], ['WER · English', metric(info.benchmark.WER, 2, true)], ['RTF', metric(info.benchmark.RTF, 3)]]));
  else details.append(detailList([['CER / WER / RTF', t('unknown')]]));
  const list = detailList([[t('languages'), languages.join(' / ') || '—']]);
  list.className = 'languages'; details.append(list);
  if (info?.languages.note?.[locale]) details.append(node('p', info.languages.note[locale]));
  el.append(details);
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
  renderDeployments(); renderModels(); renderKeys(keys.keys); renderBenchmarks();
  $('endpoint').textContent = window.settingsAccess?.serviceOrigin || location.origin;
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
  if (!authStatus) return;
  const setup = !authStatus.initialized;
  $('authTitle').textContent = t(setup ? 'setup' : 'loginTitle');
  $('passwordLabel').textContent = t(setup ? 'newPassword' : 'key');
  $('confirmLabel').hidden = !setup; $('confirmPassword').required = setup;
  $('key').minLength = setup ? authStatus.passwordMinLength : 1;
  $('key').autocomplete = setup ? 'new-password' : 'current-password';
  $('loginButton').textContent = t(setup ? 'createAndSignIn' : 'signIn');
  $('authHelp').textContent = t(setup ? 'setupHelp' : 'loginHelp');
}
async function loadAuthStatus(signal) {
  const current = generation, status = await api('/v1/admin/auth/status', 'GET', undefined, signal);
  if (current !== generation || signal?.aborted) throw new DOMException('Session changed', 'AbortError');
  if (typeof status.initialized !== 'boolean' || (!status.initialized && !status.setupChallenge))
    throw Error(t('failed'));
  if (authStatus && authStatus.initialized !== status.initialized) {
    // Another setup page won the race. Never submit its loser's draft as a login.
    $('loginForm').reset();
    notice(status.initialized ? t('setupComplete') : '', false, $('loginForm'));
  }
  authStatus = status; authStatusCheckedAt = performance.now();
  renderAuth(); $('login').hidden = false;
  $('key').disabled = false; $('confirmPassword').disabled = status.initialized; $('loginButton').disabled = false;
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
  event.preventDefault();
  if (!authStatus || $('loginButton').disabled) return;
  if (!authStatus.initialized && $('key').value !== $('confirmPassword').value) {
    notice(t('mismatch'), true, $('loginForm')); $('confirmPassword').focus(); return;
  }
  notice('', false, $('loginForm'));
  changeAuthEpoch('login'); $('login').inert = false;
  const current = generation; $('loginButton').disabled = true;
  try {
    const setup = !authStatus.initialized;
    const credentials = await api('/v1/admin/auth/' + (setup ? 'setup' : 'login'), 'POST', {
      password: $('key').value, ...(setup ? {confirmPassword:$('confirmPassword').value, setupChallenge:authStatus.setupChallenge} : {})
    });
    if (current !== generation) return;
    $('loginForm').reset();
    key = credentials.token; authStatus = {initialized:true};
    await refresh();
    if (current !== generation) return;
    $('login').hidden = true; $('workspace').hidden = false;
    $('logout').hidden = false; $('refresh').hidden = false; if (!reauthenticating) page('overview'); reauthenticating = false; notice(''); pageConnection.retry();
  } catch (error) {
    if (current !== generation) return;
    key = ''; snapshot = null; notice(error.message, true, $('loginForm'));
    await loadAuthStatus().catch(() => { if (current === generation) pageConnection.retry(); });
  }
};
function clearSession() {
  $('downloadFrame').removeAttribute('src');
  changeAuthEpoch();
  deploymentCards.clear(); extraDrafts.clear(); downloadSelection.clear(); expandedModels.clear();
  $('importForm').reset(); $('uploadProgress').hidden = true; $('uploadStatus').textContent = '';
  key = ''; snapshot = null; hideIssuedKey();
  $('loginForm').reset(); $('keyForm').reset(); $('passwordForm').reset();
  for (const id of ['keyList', 'deploymentList', 'localModels', 'modelBatches', 'modelList', 'devices', 'activeDetails', 'benchmarkList', 'importJobs']) $(id).replaceChildren();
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
$('findModels').onclick = () => page('models', true);
$('jumpDownloads').onclick = () => { $('downloadHeading').focus(); $('downloadHeading').scrollIntoView({block:'start'}); };
$('jumpLocal').onclick = () => { $('modelSearch').focus(); $('page-models').scrollIntoView({block:'start'}); };
$('manageModels').onclick = () => page('deployments');
$('home').onclick = () => { if (key) page('overview',true); else $('key').focus(); };
$('modelSearch').oninput = renderModels;
$('importModels').onclick = () => page('offline');
$('downloadSettings').onclick = () => openDownloadView('settings');
$('viewDownloads').onclick = () => openDownloadView('tasks');
$('downloadSelected').onclick = () => perform($('downloadSelected'), async () => {
  if (!downloadCatalog.host_target) throw new Error(t('deviceMissing'));
  requestedDownloadView = {view:'new', models:[...downloadSelection]};
  page('downloads'); syncDownloadView(requestedDownloadView);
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
function renderImports(data) {
  $('importJobs').replaceChildren();
  for (const job of data.jobs) {
    const el = card(job.id, t(job.status === 'ready' ? 'packageImported' : job.status));
    if (job.error) el.append(node('p', job.error, 'error'));
    const models = job.result?.models || (job.models || []).map(id => ({id, status:job.status}));
    for (const model of models) {
      const row = node('div', undefined, 'import-model'); row.dataset.model = model.id;
      row.append(node('strong', model.id), badge(model.status));
      const runtimes = (job.result?.runtimes || []).filter(runtime => runtime.model === model.id);
      for (const runtime of runtimes) {
        const line = node('p', `${runtime.name} · ${runtime.device.toUpperCase()} · ${t('runtimeReady')}`);
        line.dataset.runtime = runtime.name; row.append(line);
      }
      if (job.status === 'ready' && !runtimes.length) row.append(node('p', t('weightsOnly')));
      el.append(row);
    }
    for (const entry of job.result?.environments || []) if (!entry.model) {
      el.append(node('p', `${entry.name} · ${t('importedSelection')}`));
    }
    $('importJobs').append(el);
  }
  if (!data.jobs.length) $('importJobs').append(node('p', t('noImports')));
}
$('refreshModels').onclick = () => perform($('refreshModels'), () => api('/v1/models/refresh', 'POST', {}));
$('importForm').onsubmit = event => {
  event.preventDefault();
  perform(event.submitter, async () => {
    const file = $('importFile').files[0], current = generation;
    if (!pageConnection.ready) throw new Error(t('disconnected'));
    notice('', false, event.submitter);
    $('uploadStatus').textContent = ''; $('uploadProgress').hidden = true;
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
    }).catch(error => {
      if (current === generation) {
        $('uploadProgress').hidden = true;
        $('uploadStatus').textContent = '';
      }
      throw error;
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
