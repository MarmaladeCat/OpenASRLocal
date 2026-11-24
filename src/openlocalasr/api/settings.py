"""Static management client. Model state and changes use the authenticated v1 API."""

from aiohttp import web

PAGE = """<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>OpenLocalASR · 模型设置 / Model settings</title>
<style>
:root{color-scheme:light dark;font:1rem system-ui}main{max-width:42rem;margin:3rem auto;padding:0 1rem}
label{display:block;margin:1.2rem 0 .4rem}input,select,button{font:inherit;padding:.45rem}
button{margin:.5rem 0}pre{white-space:pre-wrap;overflow-wrap:anywhere}
</style><main><h1>OpenLocalASR</h1><h2>活动模型 / Active model</h2>
<label for="key">API Key</label><input id="key" type="password" autocomplete="off">
<button id="refresh">读取状态 / Refresh</button>
<label for="models">已安装识别模型 / Installed ASR models</label><select id="models"></select>
<button id="activate" disabled>切换 / Activate</button>
<pre id="state" aria-live="polite"></pre></main>
<script>
const el=id=>document.getElementById(id);
async function api(path,options={}) {
  const r=await fetch(path,{...options,headers:{Authorization:'Bearer '+el('key').value,
    'Content-Type':'application/json'},cache:'no-store'});
  const body=await r.json(); if(!r.ok) throw Error(body.message||r.status); return body;
}
async function refresh() {
  const s=await api('/v1/models'), select=el('models'), previous=select.value;
  select.replaceChildren(...s.models.filter(m=>m.task==='asr'&&m.installed)
    .map(m=>new Option(m.title+' · '+(m.streamingMode==='native'?'原生流式 / Streaming':'分段识别 / Segmented')+' · '+m.name,m.name)));
  if([...select.options].some(o=>o.value===previous)) select.value=previous;
  else if(s.active) select.value=s.active;
  el('activate').disabled=!select.value||['loading','preparing','draining'].includes(s.status)||!!s.sessions;
  el('state').textContent=JSON.stringify({active:s.active,status:s.status,error:s.error,
    sessions:s.sessions,replicas:s.replicas},null,2);
  return s.status;
}
function failure(e){el('state').textContent=e.message;el('activate').disabled=true}
el('refresh').onclick=()=>refresh().catch(failure);
el('activate').onclick=async()=>{el('activate').disabled=true;try {
  await api('/v1/models/active',{method:'PUT',body:JSON.stringify({model:el('models').value})});
  while(['preparing','loading','draining'].includes(await refresh())) await new Promise(r=>setTimeout(r,1000));
} catch(e){failure(e)}};
el('key').oninput=()=>{el('activate').disabled=true;el('state').textContent=''};
</script></html>"""


async def settings(request):
    return web.Response(text=PAGE, content_type="text/html", headers={"Cache-Control": "no-store"})
