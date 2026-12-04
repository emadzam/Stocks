// Manual opt-in smoke test: makes real paid OpenAI calls. No mocked provider.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const {chromium}=require(process.env.DASH_PLAYWRIGHT || 'playwright');
if(process.env.RUN_LIVE_PART3!=='1') throw Error('Set RUN_LIVE_PART3=1 to authorize real model calls.');
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.DASH_EDGE || undefined});
 try {
  const page=await browser.newPage({viewport:{width:1440,height:1080}});
  page.setDefaultTimeout(120000);
  await page.goto('http://127.0.0.1:8000/');
  await page.getByRole('button',{name:'Capture and assess chart',exact:true}).click();
  const response=await page.waitForResponse(r=>r.url().endsWith('/api/chart-review'));
  const result=await response.json();
  fs.writeFileSync('data/part3-live-review.json',JSON.stringify(result,null,2));
  assert.equal(result.ok,true,JSON.stringify(result.error));
  assert.ok(result.current_assessment?.decision);
  console.log('Real chart review:',result.current_assessment.decision.action);
  await page.getByRole('heading',{name:'Read-only chart reviewer'}).count();
  await page.getByRole('button',{name:'Capture and assess chart',exact:true}).scrollIntoViewIfNeeded();
  await page.screenshot({path:'docs/evidence/part3-live-vision.png'});
  const paper=page.getByRole('region',{name:'AI paper trading'});
  await paper.getByRole('button',{name:'Assess and run one cycle',exact:true}).click();
  const cycle=await page.waitForResponse(r=>r.url().endsWith('/api/paper-cycle'));
  const account=await cycle.json();
  fs.writeFileSync('data/part3-live-paper.json',JSON.stringify(account,null,2));
  assert.equal(account.ok,true,JSON.stringify(account.result?.error));
  console.log('Real paper cycle:',account.result?.decision?.action || 'duplicate',account.account.equity);
  await paper.screenshot({path:'docs/evidence/part3-live-paper.png'});
 } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exit(1)});
