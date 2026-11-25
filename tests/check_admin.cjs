/* Real browser + real isolated service. Empty-model errors are not inference acceptance. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const net = require('node:net');
const {spawn} = require('node:child_process');
const root=path.resolve(__dirname,'..');
process.env.PLAYWRIGHT_BROWSERS_PATH=path.join(root,'.cache/test-lab/browsers');
const {chromium}=require(path.join(root,'.cache/test-lab/ui/node_modules/playwright'));
async function main(){
  fs.mkdirSync(path.join(root,'test-results'),{recursive:true});
  const data=fs.mkdtempSync(path.join(root,'test-results/admin-browser-'));
  const reservation=net.createServer();await new Promise(resolve=>reservation.listen(0,'127.0.0.1',resolve));
  const port=reservation.address().port;await new Promise(resolve=>reservation.close(resolve));
  const address=process.env.OPENLOCALASR_TEST_URL||`http://127.0.0.1:${port}`;
  const key=process.env.OPENLOCALASR_TEST_KEY||'browser-fixture-key';
  const logfile=fs.openSync(path.join(data,'service.log'),'w');
  const child=process.env.OPENLOCALASR_TEST_URL?null:spawn(process.argv[2],['-m','openlocalasr','--port',String(port)],{cwd:root,
    env:{...process.env,PYTHONPATH:path.join(root,'src'),OPENLOCALASR_DATA:data,OPENLOCALASR_API_KEY:key,OPENLOCALASR_MODEL:''},stdio:['ignore',logfile,logfile]});
  let browser;
  try {
    for(let n=0;;n++){try{if((await fetch(address+'/health')).ok)break;}catch{}if(n>100||(child&&child.exitCode!==null))throw Error('service startup failed');await new Promise(resolve=>setTimeout(resolve,100));}
    browser=await chromium.launch({headless:true,channel:'chromium'});
    const page=await browser.newPage({viewport:{width:1280,height:900}}),errors=[];
    page.on('pageerror',error=>errors.push(error.message));
    await page.goto(address+'/admin');
    await page.locator('#locale').selectOption('en');
    await page.locator('#key').fill('wrong');await page.locator('#loginForm button').click();
    await page.waitForFunction(()=>document.querySelector('#notice').textContent.includes('invalid'));
    await page.locator('#key').fill(key);await page.locator('#key').press('Enter');
    await page.locator('#workspace').waitFor({state:'visible'});
    await page.locator('#model option[value="qwen3_asr_06b"]').waitFor({state:'attached'});
    await page.locator('#editor summary').click();
    await page.locator('#name').fill('browser-qwen');
    await page.locator('#model').selectOption('qwen3_asr_06b');
    await page.locator('#hotwords').fill('OpenLocalASR');
    await page.locator('#offline').check();
    await page.locator('#autoDownload').uncheck();
    await page.locator('#locale').selectOption('zh');
    assert.equal(await page.locator('#name').inputValue(),'browser-qwen');
    await page.locator('#deploymentForm button.primary').click();
    await page.locator('#deploymentList .card h3').filter({hasText:'browser-qwen'}).waitFor();
    await page.waitForFunction(()=>document.querySelector('#deploymentList').textContent.includes('model missing'));
    const configuration=await (await fetch(address+'/v1/config',{headers:{Authorization:'Bearer '+key}})).json();
    assert.equal(configuration.deployments[0].hotwords[0],'OpenLocalASR');
    await page.locator('#editor summary').click();
    await page.screenshot({path:path.join(data,'desktop.png'),fullPage:true});
    await page.setViewportSize({width:360,height:780});
    assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    await page.screenshot({path:path.join(data,'mobile.png'),fullPage:true});
    await page.locator('#locale').selectOption('en');
    await page.locator('#deploymentList button').filter({hasText:'Remove deployment'}).click();
    await page.waitForFunction(()=>!document.querySelector('#deploymentList').textContent.includes('browser-qwen'));
    await page.locator('#logout').click();
    assert.equal(await page.locator('#workspace').isVisible(),false);
    assert.equal(await page.evaluate(key=>Object.values(localStorage).some(v=>v.includes(key)),key),false);
    assert.deepEqual(errors,[]);
    console.log('PASS browser login, bilingual draft retention, Qwen deployment persistence, deletion, responsive layout, logout:',data);
  } finally {
    if(browser)await browser.close();
    if(child){
      if(process.platform==='win32'&&child.exitCode===null){
        const killer=spawn('taskkill',['/PID',String(child.pid),'/T','/F']);
        await new Promise(resolve=>killer.once('exit',resolve));
      }else child.kill();
      await new Promise(resolve=>child.exitCode!==null?resolve():child.once('exit',resolve));
    }
    fs.closeSync(logfile);
  }
}
main().catch(error=>{console.error(error);process.exitCode=1;});
