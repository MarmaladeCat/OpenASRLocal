/* Offline rendered envelopes plus real browser controls. No desktop audio device.
 * Task responses below are labelled fixtures, not transfers or inference. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
module.exports = async (page, job, output) => {
  await page.bringToFront();
  const rendered=await page.evaluate(async()=>{
    stopSounds();
    const results={};
    for(const kind of ['success','error','attention','start']) {
      const context=new OfflineAudioContext(1,48000*3,48000);
      scheduleSound(context,kind);
      const samples=(await context.startRendering()).getChannelData(0);
      let peak=0,last=0,energy=0;
      for(let i=0;i<samples.length;i++) {
        peak=Math.max(peak,Math.abs(samples[i]));energy+=samples[i]*samples[i];
        if(Math.abs(samples[i])>0.00001)last=i;
      }
      results[kind]={duration:(last+1)/48000,peak,energy,
        notes:soundPatterns[kind].map(note=>[...note])};
    }
    return results;
  });
  for(const [kind,duration] of Object.entries({success:1.7,error:2,attention:1.3,start:1})) {
    assert(Math.abs(rendered[kind].duration-duration)<.02,kind);
    assert(rendered[kind].peak>0.02 && rendered[kind].peak<0.1,kind+' moderate amplitude');
    assert(rendered[kind].energy>0);
  }
  assert.equal(new Set(Object.values(rendered).map(value=>JSON.stringify(value.notes))).size,4);
  const originalNotice=await page.locator('.operation-message').allTextContents();
  await page.locator('#sound').click();
  assert.equal(await page.locator('#sound').getAttribute('aria-pressed'),'false');
  assert.equal(await page.locator('#sound').textContent(),'Enable notification sound');
  assert.equal(await page.evaluate(()=>sounding.size),0);
  assert.deepEqual(await page.locator('.operation-message').allTextContents(),originalNotice,'no redundant sound notice');
  await page.locator('#sound').click();
  assert.equal(await page.locator('#sound').textContent(),'Disable notification sound');
  await page.waitForFunction(()=>audio?.state==='running');
  let state={...job,status:'queued'};
  await page.route('**/api/jobs',route=>route.request().method()==='GET'?route.fulfill({json:{jobs:[state]}}):route.continue());
  await page.evaluate(async()=>{
    // The fixture drives each refresh explicitly. Suspend the periodic probe
    // so it cannot supersede an in-flight read between two sound transitions.
    pageConnection.setVisible(false);
    while(polling)await new Promise(resolve=>setTimeout(resolve,20));
    await refresh(true);
    window.soundCalls=[];
    window.originalBeep=beep;
    beep=kind=>{const played=window.originalBeep(kind);if(played)window.soundCalls.push(kind);return played;};
  });
  const refresh=async()=>page.evaluate(async()=>{
    while(polling)await new Promise(resolve=>setTimeout(resolve,20));
    await refresh();
  });
  for(const status of ['running','paused','queued','running','error','queued','running','ready','stopped']) {
    state={...state,status};await refresh();
  }
  assert.deepEqual(await page.evaluate(()=>window.soundCalls),
    ['start','attention','start','error','start','success','attention']);
  const count=await page.evaluate(()=>window.soundCalls.length);
  state={...state,stage:'package',state:'retrying'};await refresh();await refresh();
  assert.equal(await page.evaluate(()=>window.soundCalls.length),count,'no phase/retry/progress cues');
  assert((await page.evaluate(()=>sounding.size))>0);
  await page.locator('#sound').click();
  assert.equal(await page.evaluate(()=>sounding.size),0,'disable stops active and future notes immediately');
  state={...state,status:'error'};await refresh();
  assert.equal(await page.evaluate(()=>window.soundCalls.length),count);
  await page.locator('#sound').click();await refresh();
  assert.equal(await page.evaluate(()=>window.soundCalls.length),count,'enable does not replay missed events');
  // Controlled visibility fixture: automation's newPage can open a separate
  // window rather than hide this tab. AudioContext suspension below is real.
  await page.evaluate(()=>{
    Object.defineProperty(document,'hidden',{configurable:true,value:true});
    document.dispatchEvent(new Event('visibilitychange'));
  });
  state={...state,status:'ready'};await refresh();
  await page.evaluate(()=>{
    delete document.hidden;
    document.dispatchEvent(new Event('visibilitychange'));
  });
  await refresh();
  assert.equal(await page.evaluate(()=>window.soundCalls.length),count,'background results do not replay');
  await page.evaluate(()=>audio.suspend());
  state={...state,status:'running'};await refresh();
  assert.equal(await page.evaluate(()=>window.soundCalls.length),count,'polling never resumes a blocked context');
  await page.locator('#sound').click();await page.locator('#sound').click();
  await page.waitForFunction(()=>audio.state==='running');
  await refresh();
  assert.equal(await page.evaluate(()=>window.soundCalls.length),count,'gesture recovery has no backlog');
  await page.evaluate(()=>{beep=window.originalBeep;stopSounds();});
  await page.unroute('**/api/jobs');await refresh();
  await page.evaluate(()=>pageConnection.setVisible(true));
  fs.writeFileSync(output,JSON.stringify({rendered,toggle:true,immediateStop:true,noProgressReplay:true,
    noPhaseCues:true,backgroundNoBacklog:true,gestureRecovery:true,
    scope:'OfflineAudioContext, controlled visibility fixture and isolated browser controls; no physical speaker acceptance'},null,2));
};
