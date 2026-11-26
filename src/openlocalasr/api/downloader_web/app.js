/* No credentials in localStorage, no remote assets. Auth is an HttpOnly startup session. */
const $=id=>document.getElementById(id);
const zh=Object.fromEntries([...document.querySelectorAll('[data-i]')].map(el=>[el.dataset.i,el.textContent]));
Object.assign(zh,{add:'加入清单',remove:'移除',empty:'尚未选择模型',cached:'本地已缓存',automatic:'自动配套环境',specialized:'需专用原生环境',unknown:'大小待解析',known:'已知权重大小',unknownCount:'个模型大小待解析',envCount:'个独立环境',modelsCount:'个模型',planHelp:'包含权重、配置、词表和配套依赖。依赖的精确文件与大小在解析后确定。',shared:'同一 wheel 在包中只保留一份。',noJobs:'还没有下载任务',queued:'排队中',running:'执行中',ready:'已完成',error:'失败',cancelled:'已取消',starting:'准备中',models:'模型下载',dependencies:'环境依赖解析 / 下载 / 构建',packaging:'校验并生成导入包',complete:'完成',cancel:'取消任务',download:'保存导入包',preparing:'准备中',files:'条依赖进展',steps:'阶段',submitted:'已提交下载，可在下载任务中查看进度。',quitConfirm:'退出会取消未完成的任务，并关闭下载器服务。确定退出？',closed:'下载器已关闭，可以关闭此页面。',connection:'连接中断；请检查下载器终端。',audioBlocked:'浏览器未允许声音。请点击“试听提示音”后再提交。',soundPlayed:'已播放提示音。下载完成会再次响一声。',finished:'下载完成，导入包已准备好。',wheelMissing:'未找到产品 wheel。请使用原生包，或启动时提供 --product-wheel；也可只下载权重。',changed:'选择已改变，请重新计算下载内容。',testSound:'试听提示音'});
const en={title:'Offline resource downloader',sound:'Test notification sound',quit:'Quit downloader',catalog:'Model shop',orders:'Downloads',network:'Download settings',choose:'Choose your models',chooseHelp:'Add models to the cart, then calculate their environments together. Compatible environments are grouped; shared wheels are stored once.',search:'Search models',cart:'Download cart',backend:'Target backend',includeEnvironments:'Prepare matching environments',targetHelp:'Dependencies target this downloader’s OS / architecture. CPU-only models keep a CPU environment. Weights are portable.',review:'Calculate download contents',summary:'Download summary',submit:'Submit download',ordersHelp:'You can close this tab and reopen the keyed URL. Quit downloader stops the service and cancels unfinished jobs.',pypi:'Python package mirror',official:'Official PyPI',tsinghua:'Tsinghua mirror',custom:'Custom',torchIndex:'PyTorch index (blank: automatic CPU/cu128)',proxy:'HTTP(S) proxy (blank: startup environment variables)',recipes:'Optional dependency recipe JSON: requirements / constraints by engine',networkHelp:'Settings apply when submitting a job. Proxy addresses are not saved in packages or job history. Environments are merged only when their recipes are compatible.',directory:'Downloader work directory',footer:'Prepare model weights, configuration and dependencies · Import the result in LocalASR settings',add:'Add to cart',remove:'Remove',empty:'No models selected',cached:'Cached locally',automatic:'Automatic environment',specialized:'Requires specialized native runtime',unknown:'Size to be resolved',known:'Known weights',unknownCount:'models with unresolved size',envCount:'isolated environments',modelsCount:'models',planHelp:'Includes weights, configuration, vocabulary and matching dependencies. Exact dependency files and sizes are determined during resolution.',shared:'Each shared wheel is stored only once in the package.',noJobs:'No download jobs yet',queued:'Queued',running:'Running',ready:'Completed',error:'Failed',cancelled:'Cancelled',starting:'Preparing',models:'Model downloads',dependencies:'Dependency resolution / download / build',packaging:'Verify and package',complete:'Complete',cancel:'Cancel job',download:'Save import package',preparing:'Preparing',files:'dependency updates',steps:'stages',submitted:'Download submitted. Track it in Downloads.',quitConfirm:'Quit cancels unfinished jobs and shuts down the downloader. Continue?',closed:'Downloader closed. You can close this page.',connection:'Disconnected; check the downloader terminal.',audioBlocked:'Browser audio is blocked. Click Test notification sound before submitting.',soundPlayed:'Notification sound played. It will play again when a download completes.',finished:'Download complete. Your import package is ready.',wheelMissing:'No product wheel found. Use a native release or start with --product-wheel; weights-only downloads are also available.',changed:'Selection changed; recalculate download contents.',testSound:'Test notification sound'};
let locale=navigator.language.startsWith('zh')?'zh':'en',catalog=[],selected=new Set(),plan=null,jobs=[],audio=null,stopped=false,polling=false,hasWheel=false;
const notified=new Set(),t=id=>(locale==='zh'?zh:en)[id]||en[id]||id;
function node(tag,text,cls){const el=document.createElement(tag);if(text!==undefined)el.textContent=text;if(cls)el.className=cls;return el;}
function notice(text,error=false){$('notice').textContent=text;$('notice').className=error?'error':'';}
function size(bytes){if(!Number.isFinite(bytes))return t('unknown');return bytes>=1024**3?(bytes/1024**3).toFixed(2)+' GiB':(bytes/1024**2).toFixed(1)+' MiB';}
function action(text,fn,cls){const el=node('button',text,cls);el.type='button';el.onclick=()=>perform(el,fn);return el;}
async function perform(el,fn){el.disabled=true;try{await fn();}catch(e){notice(e.message,true);}finally{el.disabled=false;}}
async function api(path,method='GET',body){const response=await fetch(path,{method,cache:'no-store',headers:body===undefined?{}:{'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body)});let data;try{data=await response.json();}catch{throw Error(t('connection'));}if(!response.ok)throw Error(data.error||t('connection'));return data;}
function tab(name){for(const button of document.querySelectorAll('[data-tab]')){const active=button.dataset.tab===name;button.setAttribute('aria-pressed',String(active));$(button.dataset.tab).hidden=!active;}}
for(const button of document.querySelectorAll('[data-tab]'))button.onclick=()=>tab(button.dataset.tab);
function invalidate(){plan=null;$('plan').hidden=true;}
function selection(){let recipes;try{recipes=JSON.parse($('recipes').value);}catch{throw Error('Invalid recipe JSON');}return {models:[...selected],device:$('backend').value,include_environments:$('includeEnvironments').checked,recipes};}
function renderCatalog(){
  const query=$('search').value.toLowerCase();$('products').replaceChildren();
  for(const item of catalog.filter(m=>`${m.title} ${m.id} ${m.runtime}`.toLowerCase().includes(query))){
    const chosen=selected.has(item.id),el=node('article',undefined,'card'+(chosen?' selected':''));
    el.dataset.model=item.id;el.append(node('span',item.runtime,'tag'),node('h3',item.title),node('p',item.id,'model-id'),node('p',item.description,'small'),node('p',size(item.known_weight_bytes),'small'),node('p',t(item.execution.engine?'automatic':'specialized'),'small'));
    if(item.cached)el.append(node('span',t('cached'),'tag'));
    const button=action(t(chosen?'remove':'add'),()=>{if(chosen)selected.delete(item.id);else selected.add(item.id);invalidate();renderCatalog();},chosen?'':'primary');button.setAttribute('aria-pressed',String(chosen));el.append(button);$('products').append(el);
  }
  $('cartCount').textContent=selected.size;$('cart').replaceChildren();
  for(const id of selected){const row=node('div',undefined,'cart-item');row.append(node('span',catalog.find(m=>m.id===id)?.title||id),action('×',()=>{selected.delete(id);invalidate();renderCatalog();}));row.lastChild.setAttribute('aria-label',t('remove')+' '+id);$('cart').append(row);}
  if(!selected.size)$('cart').append(node('p',t('empty')));
  $('review').disabled=!selected.size;
}
function renderPlan(){
  $('plan').hidden=!plan;if(!plan)return;
  const el=$('planBody');el.replaceChildren(node('p',`${plan.models.length} ${t('modelsCount')} · ${plan.environments.length} ${t('envCount')}`),node('p',`${t('known')}: ${size(plan.known_weight_bytes)}${plan.unknown_weight_sizes?' + '+plan.unknown_weight_sizes+' '+t('unknownCount'):''}`),node('p',`${plan.target.os} / ${plan.target.arch} · Python ${plan.target.python}`));
  for(const group of plan.environments)el.append(node('p',`${group.recipe.engine} · ${group.recipe.device} — ${group.models.join(', ')}`,'small'));
  for(const model of plan.models)el.append(node('p',`${model.id} · ${model.device} · ${model.precisions.join('/')} · ${model.revision}`,'small'));
  el.append(node('p',t('planHelp'),'small'),node('p',t('shared'),'small'));
  $('submit').disabled=!!plan.environments.length&&!hasWheel;
  if($('submit').disabled)el.append(node('p',t('wheelMissing'),'error'));
}
async function unlockAudio(){try{audio=audio||new (window.AudioContext||window.webkitAudioContext)();await audio.resume();return audio.state==='running';}catch{return false;}}
function beep(){if(!audio||audio.state!=='running')return false;const oscillator=audio.createOscillator(),gain=audio.createGain();oscillator.frequency.value=880;gain.gain.setValueAtTime(.0001,audio.currentTime);gain.gain.exponentialRampToValueAtTime(.18,audio.currentTime+.02);gain.gain.exponentialRampToValueAtTime(.0001,audio.currentTime+.35);oscillator.connect(gain);gain.connect(audio.destination);oscillator.start();oscillator.stop(audio.currentTime+.36);return true;}
$('sound').onclick=async()=>{const ok=await unlockAudio();if(ok)beep();notice(t(ok?'soundPlayed':'audioBlocked'),!ok);};
function renderJobs(){
  $('orderCount').textContent=jobs.length;$('jobs').replaceChildren();
  for(const job of [...jobs].reverse()){
    const el=node('article',undefined,'job');el.dataset.job=job.id;el.dataset.status=job.status;
    const head=node('div',undefined,'job-head');head.append(node('h3',job.plan.models.map(m=>m.title).join(' · ')),node('span',t(job.status),job.status==='ready'?'success':job.status==='error'?'error':'tag'));el.append(head,node('p',t(job.phase)+(job.item?' · '+job.item:''),'model-list'));
    const progress=node('progress');progress.max=100;progress.setAttribute('aria-label',t(job.phase));
    if(job.status==='ready')progress.value=100;
    else if(job.total>0)progress.value=Math.min(100,job.received/job.total*100);
    else if(job.status!=='running')progress.value=0;
    el.append(progress,node('p',`${job.completed}/${job.steps} ${t('steps')}`+(job.total>0?` · ${size(job.received)} / ${size(job.total)}`:job.received>0?` · ${size(job.received)}`:job.files?` · ${job.files} ${t('files')}`:'')));
    if(job.state==='cached')el.append(node('p',t('cached'),'small'));
    if(job.error)el.append(node('p',job.error,'error'));
    if(job.status==='ready'){
      const link=node('a',t('download'),'button');link.href='/api/jobs/'+job.id+'/export';link.download='';el.append(link,node('p',`${job.result.environments} ${t('envCount')} · ${job.result.unique_wheels} wheels · ${size(job.result.bytes)}`),node('code','SHA-256 '+job.result.sha256));
    }else if(['queued','running'].includes(job.status))el.append(action(t('cancel'),async()=>{await api('/api/jobs/'+job.id+'/cancel','POST',{});await refresh();}));
    $('jobs').append(el);
  }
  if(!jobs.length)$('jobs').append(node('p',t('noJobs')));
}
async function refresh(initial=false){if(polling||stopped)return;polling=true;try{jobs=(await api('/api/jobs')).jobs;for(const job of jobs){if(job.status==='ready'&&!notified.has(job.id)){notified.add(job.id);if(!initial){beep();notice(t('finished'));}}}renderJobs();}finally{polling=false;}}
$('review').onclick=()=>perform($('review'),async()=>{plan=await api('/api/plan','POST',selection());renderPlan();});
$('submit').onclick=async()=>{await unlockAudio();perform($('submit'),async()=>{await api('/api/jobs','POST',{selection:selection(),network:{hf_endpoint:$('hfEndpoint').value,index_url:$('indexUrl').value,torch_index:$('torchIndex').value,proxy:$('proxy').value}});notice(t('submitted'));tab('orders');await refresh();});};
$('quit').onclick=()=>perform($('quit'),async()=>{if(!confirm(t('quitConfirm')))return;await api('/api/quit','POST',{});stopped=true;for(const el of document.querySelectorAll('button,input,select,textarea'))el.disabled=true;notice(t('closed'));});
$('search').oninput=renderCatalog;
for(const id of ['backend','includeEnvironments','recipes'])$(id).onchange=invalidate;
$('mirror').onchange=()=>{if($('mirror').value!=='custom')$('indexUrl').value=$('mirror').value==='tsinghua'?'https://pypi.tuna.tsinghua.edu.cn/simple':'https://pypi.org/simple';};
function translate(){document.documentElement.lang=locale==='zh'?'zh-CN':'en';$('locale').value=locale;for(const el of document.querySelectorAll('[data-i]'))el.textContent=t(el.dataset.i);renderCatalog();renderPlan();renderJobs();}
$('locale').onchange=()=>{locale=$('locale').value;translate();};
translate();
(async()=>{try{const data=await api('/api/catalog');catalog=data.models;hasWheel=data.product_wheel_available;$('version').textContent=data.version;$('directory').textContent=data.work_directory;renderCatalog();await refresh(true);}catch(e){notice(e.message,true);}})();
setInterval(()=>refresh().catch(e=>notice(e.message,true)),1000);
