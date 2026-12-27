/* Browser tools belong to this product, never to its service runtime. */
const {spawnSync} = require('node:child_process');
const path = require('node:path');
const root = path.resolve(__dirname, '..');
const tools = path.join(root, '.cache/test-lab/ui');
const env = {...process.env, PLAYWRIGHT_BROWSERS_PATH:path.join(root, '.cache/test-lab/browsers')};
const fs = require('node:fs');
fs.mkdirSync(tools, {recursive:true});
for (const name of ['package.json','package-lock.json']) {
  fs.copyFileSync(path.join(__dirname,'environments/ui',name),path.join(tools,name));
}
const npmArgs=['ci','--prefix',tools,'--ignore-scripts','--no-audit','--no-fund'];
// Node 22 cannot directly spawn a .cmd file. Execute npm's JS entry without a shell.
const npm=process.platform==='win32'?
  [process.execPath,[path.join(path.dirname(process.execPath),'node_modules/npm/bin/npm-cli.js'),...npmArgs]]:
  ['npm',npmArgs];
for (const [program,args] of [
  npm,
  [process.execPath,[path.join(tools,'node_modules/playwright/cli.js'),'install','chromium','--no-shell']]
]) {const result=spawnSync(program,args,{cwd:root,env,stdio:'inherit'});if(result.error)console.error(result.error);if(result.status!==0)process.exit(result.status||1);}
