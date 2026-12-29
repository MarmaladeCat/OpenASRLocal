/* Shared connection gate. Read transactions include JSON bodies; writes are never replayed. */
(() => {
  const shell = document.getElementById('connection');
  const message = document.getElementById('connectionMessage');
  const retry = document.getElementById('connectionRetry');
  let ready = false, closed = false, visible = true, timer, active = null, attempts = 0;
  let probe, auth, interval = 5000, revision = 0, session = 0, barrier = null;
  const requests = new Map();
  const text = (en, zh) => document.documentElement.lang.startsWith('zh') ? zh : en;
  const cancelled = () => new DOMException('Request superseded', 'AbortError');
  function show(value) { shell.hidden = false; message.textContent = value; }
  function lock(state) {
    ready = false;
    document.documentElement.dataset.connection = state;
    document.querySelectorAll('[data-connection-root]').forEach(el => el.inert = true);
  }
  function invalidate(all = false) {
    revision++; clearTimeout(timer);
    const previous = active; active = null;
    previous?.controller.abort();
    for (const [controller, method] of requests) if (all || method === 'GET') controller.abort();
  }
  function schedule() {
    clearTimeout(timer);
    if (closed || barrier || !visible || document.hidden || !probe || (!ready && attempts >= 6)) return;
    timer = setTimeout(run, ready ? interval : Math.min(30000, 1000 * 2 ** attempts));
  }
  function fail(error) {
    if (closed || barrier || error?.name === 'AbortError') return;
    attempts++; invalidate(); lock('offline');
    show(text('Connection unavailable. Displayed tasks are last known, not live; background work may still be running. Drafts are retained. Check task results before resubmitting an uncertain operation.',
      '连接不可用。任务显示最后已知状态，并非实时；后台任务可能仍在运行。草稿已保留；操作结果不确定时，请先查看任务结果再决定是否重交。'));
    schedule();
  }
  function status(code) {
    if (code === 401 || code === 403) {
      barrier = code === 401 ? 'login' : 'permission';
      attempts = 6; invalidate(); lock('auth');
      show(code === 401
        ? text('Sign in again; standalone downloads require the startup keyed URL.', '请重新登录；独立下载器请使用启动时的带密钥地址。')
        : text('Permission denied. Automatic recovery is stopped. Check permissions, then retry manually.', '权限被拒绝，已停止自动恢复。请核实权限后手动重试。'));
      if (code === 401) auth?.(code);
    } else if (code >= 500) fail();
  }
  async function run() {
    if (active || closed || barrier || !visible || document.hidden || !probe) return;
    const operation = {controller:new AbortController(), revision};
    active = operation;
    try {
      await probe(operation.controller.signal);
      if (active === operation && operation.revision === revision && !barrier && !closed && visible && !document.hidden) {
        ready = true; attempts = 0; shell.hidden = true;
        document.documentElement.dataset.connection = 'ready';
        document.querySelectorAll('[data-connection-root]').forEach(el => el.inert = false);
      }
    } catch (error) {
      if (active === operation) fail(error);
    } finally {
      // A cancelled older transaction never clears or schedules over its replacement.
      if (active === operation) { active = null; schedule(); }
    }
  }
  async function request(url, options = {}) {
    const method = options.method || 'GET', epoch = session, version = revision;
    const current = () => epoch === session && version === revision && !closed && (!options.isCurrent || options.isCurrent());
    if (!current()) throw cancelled();
    if (method !== 'GET' && !ready && !options.authentication)
      throw Error(text('Reconnect and check current task results before submitting.', '请先恢复连接并核实任务结果，再提交操作。'));
    const controller = new AbortController(), external = options.signal;
    const abort = () => controller.abort(external.reason);
    external?.addEventListener('abort', abort, {once:true});
    requests.set(controller, method);
    let rejectAbort;
    const aborted = new Promise((_, reject) => { rejectAbort = reject; });
    const onAbort = () => rejectAbort(controller.signal.reason || cancelled());
    controller.signal.addEventListener('abort', onAbort, {once:true});
    if (external?.aborted) abort();
    const timeout = setTimeout(() => controller.abort(new DOMException('Request timed out', 'TimeoutError')),
      method === 'GET' ? 12000 : options.longOperation ? 3600000 : 30000);
    let response;
    try {
      // The deadline and abort race remain active through every asynchronous body read.
      const result = await Promise.race([aborted, (async () => {
        response = await fetch(url, {...options, signal:controller.signal});
        const data = await response.json();
        return {status:response.status, ok:response.ok, headers:response.headers, json:async () => data};
      })()]);
      if (!current() || controller.signal.aborted) throw cancelled();
      if (!options.authentication) status(result.status);
      else if (result.status >= 500) fail();
      return result;
    } catch (error) {
      if (!current()) throw cancelled();
      if (!external?.aborted && error?.name !== 'AbortError') {
        if (!options.authentication && [401,403].includes(response?.status)) status(response.status);
        else fail(error);
      }
      throw error;
    } finally {
      clearTimeout(timeout); requests.delete(controller);
      external?.removeEventListener('abort', abort);
      controller.signal.removeEventListener('abort', onAbort);
    }
  }
  function manualRetry() {
    if (closed) return;
    barrier = null; attempts = 0; invalidate(); lock('connecting'); run();
  }
  function automaticResume() {
    if (closed || barrier) return;
    attempts = 0; run();
  }
  retry.addEventListener('click', event => {
    if (!probe) return; // The link reloads the HTML if app.js never started.
    event.preventDefault(); manualRetry();
  });
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) invalidate();
    else automaticResume();
  });
  window.addEventListener('online', automaticResume);
  window.addEventListener('offline', () => fail());
  window.pageConnection = {
    request, fail, status, get ready() { return ready; },
    start(callback, onAuth, pollInterval = 5000) {
      invalidate(); probe = callback; auth = onAuth; interval = pollInterval; run();
    },
    setVisible(value) { visible = value; if (!value) invalidate(); else automaticResume(); },
    retry:manualRetry,
    changeSession(reason = null) {
      session++; barrier = reason; attempts = 0; invalidate(true); lock(reason ? 'auth' : 'connecting');
    },
    close(value) { closed = true; invalidate(true); lock('closed'); show(value); retry.hidden = true; },
  };
  timer = setTimeout(() => show(text('The interface did not finish loading. Retry to reload.',
    '界面未能完成加载，请重试重新加载。')), 12000);
})();

// Both the management page and the standalone downloader load this script.
(() => {
  const hint = document.createElement('small');
  hint.className = 'wide';
  hint.setAttribute('role', 'status');
  let locked = false;
  function update(event) {
    if (event.getModifierState) locked = event.getModifierState('CapsLock');
    const field = event.target;
    if (!locked || !field.matches?.('input[type=password]')) return hint.remove();
    const action = field.form?.querySelector('#loginButton, .actions');
    if (action) action.before(hint);
    else field.after(hint);
    hint.textContent = document.documentElement.lang.startsWith('zh')
      ? '大写锁定已开启' : 'Caps Lock is on';
  }
  for (const name of ['keydown', 'keyup', 'click', 'focusin'])
    document.addEventListener(name, update, true);
  document.addEventListener('focusout', () => hint.remove());
  window.addEventListener('blur', () => { locked = false; hint.remove(); });
})();
