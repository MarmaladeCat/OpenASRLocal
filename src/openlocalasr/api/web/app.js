/* Credentials stay in memory. Dynamic server text is never inserted as HTML. */
const $ = id => document.getElementById(id);
const english = Object.fromEntries([...document.querySelectorAll('[data-i]')].map(el => [el.dataset.i, el.textContent]));
const chinese = {
  subtitle:'共享推理服务',refresh:'刷新',logout:'断开连接',connect:'连接服务',keyHelp:'使用服务器配置的 API 密钥。密钥仅保留在当前网页内存中。',key:'API 密钥',
  overview:'服务概览',headless:'关闭浏览器不会停止服务。发现 GPU 不代表已经通过推理测试。',deployments:'模型部署',persist:'配置保存到服务器，启动时恢复。更新部署前会等待当前会话结束。',
  editDeployment:'新建 / 编辑部署',name:'对外模型名称',model:'模型制品',runtime:'推理环境',replicas:'副本设备（逗号分隔）',precision:'推理精度',threads:'每副本 CPU 线程数',queue:'等待队列容量',queueTime:'排队超时（秒）',loadTime:'加载超时（秒）',language:'默认识别语言（可选）',hotwords:'默认热词（每行一个，仅限支持的模型）',autoDownload:'自动下载缺失模型',offline:'离线：仅使用本地权重',save:'保存并准备',clear:'新建部署',models:'模型目录',modelHelp:'在此下载权重，或由部署自动准备。离线导入时，将完整制品放入模型目录下以目录 ID 命名的子目录。',environments:'推理环境',environmentHelp:'安装产品自有环境或选择已有环境。CUDA 包可在无 GPU 时准备；设备可用和真实推理分别检查。用户自管解释器路径在本地配置文件中设置。',engine:'引擎',device:'后端',install:'安装环境',integration:'连接 Portal',portalHelp:'在 Portal 选择 LocalASR 实时或文件服务，填写本服务地址、API 密钥和已就绪部署的对外模型名称。所有引擎使用同一套 v1 协议。',
  runtimeOffline:'仅使用此发布包的离线依赖安装',edit:'编辑',remove:'移除部署',default:'设为默认',download:'下载权重',check:'检查环境',ready:'就绪',installed:'已安装',missing:'未安装',saved:'配置已保存，后台准备中。',current:'服务解释器 / 本地配置',disconnected:'已断开连接',deleted:'部署已移除',failed:'请求失败',deviceAvailable:'设备可用',deviceMissing:'设备不可用',unverified:'未验证真实推理',noDeployments:'尚无部署。请先准备环境，再创建部署。'
};
let locale = localStorage.getItem('openlocalasr-language') || (navigator.language.startsWith('zh') ? 'zh' : 'en');
let key = '', snapshot = null, refreshing = false, generation = 0;
const extra = {edit:'Edit',remove:'Remove deployment',default:'Set default',download:'Download weights',check:'Check environment',ready:'Ready',installed:'Installed',missing:'Not installed',saved:'Configuration saved; preparing in the background.',current:'Service interpreter / local configuration',disconnected:'Disconnected',deleted:'Deployment removed',failed:'Request failed',deviceAvailable:'Device available',deviceMissing:'Device unavailable',unverified:'Real inference unverified',noDeployments:'No deployments yet. Prepare an environment, then create a deployment.'};
const t = id => (locale === 'zh' ? chinese[id] : null) || english[id] || extra[id] || id;
function translate(){document.documentElement.lang=locale==='zh'?'zh-CN':'en';$('locale').value=locale;document.querySelectorAll('[data-i]').forEach(el=>el.textContent=t(el.dataset.i));if(snapshot) render(snapshot);}
function notice(text,error=false){$('notice').textContent=text;$('notice').classList.toggle('error',error);}
async function api(path,method='GET',body){const response=await fetch(path,{method,headers:{Authorization:'Bearer '+key,...(body===undefined?{}:{'Content-Type':'application/json'})},body:body===undefined?undefined:JSON.stringify(body)});const data=await response.json();if(!response.ok)throw new Error(data.message||t('failed'));return data;}
function node(tag,text,cls){const el=document.createElement(tag);if(text!==undefined)el.textContent=text;if(cls)el.className=cls;return el;}
function button(label,action){const el=node('button',label);el.type='button';el.onclick=()=>perform(el,action);return el;}
async function perform(el,action){if(el)el.disabled=true;try{await action();await refresh();}catch(error){notice(error.message,true);}finally{if(el)el.disabled=false;}}
function card(title,description){const el=node('article',undefined,'card');el.append(node('h3',title),node('p',description));return el;}
function options(id,values){const select=$(id),value=select.value;const signature=JSON.stringify(values);if(select.dataset.options===signature)return;select.dataset.options=signature;select.replaceChildren(...values.map(([key,label])=>{const item=node('option',label);item.value=key;return item;}));if(values.some(([key])=>key===value))select.value=value;}
function render(data){
  const [models,devices,runtimes,config]=data;
  $('status').textContent=models.status;
  $('devices').textContent=JSON.stringify(devices,null,2);
  options('model',models.models.map(item=>[item.name,item.title+' · '+item.runtime]));
  options('runtime',[['',t('current')],...runtimes.runtimes.map(item=>[item.name,item.name])]);
  $('deploymentList').replaceChildren();
  for(const saved of config.deployments){
    const item=models.deployments.find(item=>item.name===saved.name)||{...saved,status:'standby',waiting:0,replicas:[],capabilities:{}};
    const el=card(item.name+(config.default===item.name?' ★':''),`${item.model} · ${item.devices.join(', ')} · ${item.compute_type}`);
    el.append(node('span',item.status,'badge'),node('p',JSON.stringify(item.capabilities)),node('p',`Queue: ${item.waiting} · Sessions: ${item.replicas.reduce((n,r)=>n+r.sessions,0)}`));
    if(item.error)el.append(node('p',item.error,'error'));
    const actions=node('div',undefined,'actions');
    actions.append(button(t('edit'),()=>edit(config.deployments.find(d=>d.name===item.name)||item)),button(t('default'),()=>api('/v1/models/active','PUT',{model:item.name})),button(t('remove'),async()=>{await api('/v1/deployments/'+encodeURIComponent(item.name),'DELETE');notice(t('deleted'));}));el.append(actions);$('deploymentList').append(el);
  }
  if(!config.deployments.length)$('deploymentList').append(node('p',t('noDeployments')));
  $('modelList').replaceChildren();
  for(const item of models.models){const el=card(item.title,item.name+' · '+item.runtime);el.append(node('span',item.installed?t('installed'):item.download?.state||t('missing'),'badge'));if(item.download){el.append(node('p',`${item.download.received} / ${item.download.total} bytes`));if(item.download.error)el.append(node('p',item.download.error,'error'));}const action=button(t('download'),()=>api('/v1/models/download','POST',{model:item.name}));action.disabled=item.installed;el.append(action);$('modelList').append(el);}
  $('runtimeList').replaceChildren();
  for(const item of runtimes.runtimes){const el=card(item.name,item.check?.device_available?t('deviceAvailable'):t('deviceMissing'));el.append(node('p',t('unverified')),button(t('check'),()=>api('/v1/runtimes/'+encodeURIComponent(item.name)+'/check','POST',{})));$('runtimeList').append(el);}
  $('jobs').replaceChildren();
  for(const item of runtimes.jobs){const details=node('details');details.append(node('summary',`${item.name} · ${item.status} · ${item.step}/${item.steps}`),node('pre',item.log||''));if(item.error)details.append(node('p',item.error,'error'));$('jobs').append(details);}
  $('endpoint').textContent=location.origin;
}
async function refresh(){if(!key||refreshing)return;const current=generation;refreshing=true;try{const data=await Promise.all([api('/v1/models'),api('/v1/devices'),api('/v1/runtimes'),api('/v1/config')]);if(current!==generation)return;snapshot=data;render(data);}finally{refreshing=false;}}
function edit(item){$('name').value=item.name;$('model').value=item.model;$('runtime').value=item.runtime||'';$('replicas').value=item.devices.join(',');$('precision').value=item.compute_type;$('threads').value=item.threads;$('queue').value=item.queue_size;$('queueTime').value=item.queue_timeout;$('loadTime').value=item.load_timeout;$('language').value=item.language||'';$('hotwords').value=(item.hotwords||[]).join('\n');$('offline').checked=item.offline;$('autoDownload').checked=item.auto_download;$('editor').open=true;$('editor').scrollIntoView({block:'start',behavior:'smooth'});}
$('loginForm').onsubmit=async event=>{event.preventDefault();key=$('key').value;const current=++generation;await perform(event.submitter,async()=>{await api('/v1/protocol');if(current!==generation)return;$('key').value='';$('login').hidden=true;$('workspace').hidden=false;$('logout').hidden=false;$('refresh').hidden=false;notice('');});};
$('logout').onclick=()=>{key='';generation++;snapshot=null;$('workspace').hidden=true;$('login').hidden=false;$('logout').hidden=true;$('refresh').hidden=true;notice(t('disconnected'));};
$('refresh').onclick=()=>perform($('refresh'),refresh);
$('locale').onchange=()=>{locale=$('locale').value;localStorage.setItem('openlocalasr-language',locale);translate();};
$('clear').onclick=()=>{$('deploymentForm').reset();};
$('deploymentForm').onsubmit=event=>{event.preventDefault();perform(event.submitter,async()=>{await api('/v1/deployments','POST',{name:$('name').value.trim(),model:$('model').value,runtime:$('runtime').value,devices:$('replicas').value.split(',').map(v=>v.trim()),compute_type:$('precision').value,threads:Number($('threads').value),queue_size:Number($('queue').value),queue_timeout:Number($('queueTime').value),load_timeout:Number($('loadTime').value),language:$('language').value.trim()||null,hotwords:$('hotwords').value.split('\n').map(v=>v.trim()).filter(Boolean),auto_download:$('autoDownload').checked,offline:$('offline').checked});notice(t('saved'));});};
$('runtimeForm').onsubmit=event=>{event.preventDefault();perform(event.submitter,()=>api('/v1/runtimes','POST',{engine:$('engine').value,device:$('device').value,offline:$('runtimeOffline').checked}));};
translate();setInterval(()=>refresh().catch(error=>notice(error.message,true)),5000);
