// The review page and agent decisions: a person's bulk actions never turn an agent's decision into theirs.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {spawnSync} = require('node:child_process');
const http = require('node:http');
const {chromium} = require('playwright');
const root = path.resolve(__dirname, '..');
const folder = fs.mkdtempSync(path.join(os.tmpdir(), 'ctm-agent-review-'));
function python(code, args=[]) {
  const run=spawnSync(process.env.QUARTO_PYTHON || 'python3', ['-c', code, ...args], {cwd:root, encoding:'utf8'});
  assert.equal(run.status,0,run.stderr);return run.stdout;
}
const fixture = `
import sys,json
from pathlib import Path
sys.path.insert(0,'authoring')
from ctm_variants import history
from ctm_variants.model import candidate,snapshot
from ctm_variants.review import request,document
folder=Path(sys.argv[1])
def item(id,math,answer):
 return candidate(id,snapshot([math],{'Answer':answer},{},{'x':math}),note='Note '+id,data={'options':{'question':'Q '+math,'solution':'S '+math}},tests={'passed':True})
old=[item('by-agent','1','2'),item('by-person','3','4'),item('agent-new','5','6')]
value=history.empty('agent-q')
for row in old:value=history.append_proposals(value,[{'record':row,'tape':[]}])
value=history.decision(value,old,'by-agent','approved',agent='Test agent',reason='fits',date='2026-12-16')
value=history.decision(value,old,'by-person','approved',by='ac')
value=history.decision(value,old,'agent-new','approved',agent='Test agent',reason='fits too',date='2026-12-16')
history.write(folder/'q.yml',value,base_hash=None)
def render(name,records,approval):
 response=request({'version':1,'projectRoot':str(folder),'manifest':'q.yml','label':'agent-q','records':records})
 (folder/name).write_text(document(response,approval=approval))
 return response['baseHash']
# current: all three decided, two by the agent
render('current.html',old,'required')
render('current-agent-level.html',old,'agent')
# changed: the wording of two decided variants changed, their answers did not
changed=[item('by-agent','1 reworded','2'),item('by-person','3 reworded','4'),old[2]]
for row in changed:value=history.append_proposals(value,[{'record':row,'tape':[]}]) if row['id']!='agent-new' else value
history.write(folder/'q.yml',value,base_hash=history.load(folder/'q.yml','agent-q')[1])
print(render('changed.html',changed,'required'))
`;
(async()=>{
 let browser,server;
 try {
  const token=python(fixture,[folder]).trim();
  server=http.createServer((request,response)=>{response.setHeader('Content-Type','text/html; charset=utf-8');response.end(fs.readFileSync(path.join(folder,request.url.slice(1))));});
  await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
  browser=await chromium.launch({headless:true,executablePath:process.env.CHROMIUM_EXECUTABLE || undefined});
  const open=async name=>{const page=await browser.newPage();page.on('pageerror',error=>errors.push(String(error)));await page.goto('http://127.0.0.1:'+server.address().port+'/'+name);return page;};
  const errors=[];
  // At required an agent's decisions still need a person: shown by default, marked, and filterable.
  let page=await open('current.html');
  assert.equal(await page.locator('tr[data-by="agent"]').count(),2);
  assert.equal(await page.locator('tr[data-by="agent"]:visible').count(),2,'agent decisions are shown by default at required');
  assert.equal(await page.locator('tr[data-by="person"]:visible').count(),0);
  assert.match(await page.locator('#overview').textContent(),/2 decided by an agent/);
  // The bulk action leaves them out, with a note.
  await page.locator('#bulk').click();
  assert.equal(await page.locator('.pending').filter({hasText:'staged'}).count(),1,'only the person approval is staged');
  assert.match(await page.locator('#status').textContent(),/2 variant\(s\) decided earlier by an agent were left out/);
  await page.locator('#undo').click();
  // A person approves one on purpose: the decision is staged and downloaded without an agent key.
  await page.locator('button[data-index="0"][data-status="approved"]').click();
  await page.locator('#root').fill(folder);await page.locator('#path').fill('q.yml');
  const download=page.waitForEvent('download');await page.locator('#download').click();
  const file=path.join(folder,'one.json');await (await download).saveAs(file);
  const one=JSON.parse(fs.readFileSync(file,'utf8'));
  assert.deepEqual(one.decisions.map(item=>item.id),['by-agent']);assert.equal('agent' in one.decisions[0],false);
  // At the agent level the decided rows need nothing from a person.
  page=await open('current-agent-level.html');
  assert.equal(await page.locator('tr[data-by="agent"]:visible').count(),0);
  await page.locator('#agents').check();
  assert.equal(await page.locator('tr[data-by="agent"]:visible').count(),2);
  // Changed variants: "Approve again" stages the person's own approval only.
  page=await open('changed.html');
  assert.match(await page.locator('#overview').textContent(),/2 changed/);
  assert.equal(await page.locator('tr[data-by="agent"]').count(),2,'stale agent decisions are marked too');
  assert.ok(await page.locator('#agents').count()===1);
  await page.locator('#again').click();
  assert.equal(await page.locator('.pending').filter({hasText:'staged'}).count(),1);
  assert.match(await page.locator('#status').textContent(),/1 changed variant\(s\) approved earlier by an agent were left for individual review/);
  assert.match(await page.locator('tr[data-by="person"] .pending').textContent(),/staged/);
  await page.locator('#bulk').click();
  assert.match(await page.locator('#status').textContent(),/left out/);
  const items=await page.evaluate(()=>base.items.map(item=>[item.id,item.previousBy,item.decidedBy]));
  assert.deepEqual(items,[['by-agent','agent',null],['by-person','person',null],['agent-new','agent','agent']]);
  assert.deepEqual(errors,[]);
  console.log('PASS: agent marks, shown by default at required, bulk and approve-again keep an agent decision out of a person bulk');
 } finally {if(browser)await browser.close();if(server)await new Promise(resolve=>server.close(resolve));fs.rmSync(folder,{recursive:true,force:true});}
})().catch(error=>{console.error(error);process.exitCode=1;});
