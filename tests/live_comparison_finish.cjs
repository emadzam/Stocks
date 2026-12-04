// Resume an already saved real comparison to check refresh/New chat without
// repeating the first three paid model calls. Uses no mocked responses.
const fs=require('node:fs'),assert=require('node:assert/strict');
const {chromium}=require(process.env.DASH_PLAYWRIGHT||'playwright');
if(process.env.RUN_LIVE_PART3!=='1')throw Error('Explicit opt-in required.');
(async()=>{
 const saved=JSON.parse(fs.readFileSync('data/comparison-live.json'));
 const browser=await chromium.launch({headless:true,executablePath:process.env.DASH_EDGE||undefined});
 try{
  const page=await browser.newPage({viewport:{width:1440,height:1080}});page.setDefaultTimeout(120000);
  await page.goto('http://127.0.0.1:8000/');
  await page.evaluate(id=>localStorage.setItem('stocks.conversation',id),saved.conversation_id);
  await page.reload();await page.getByLabel('Conversation history').locator('article').nth(2).waitFor();
  assert.equal(await page.getByLabel('Conversation history').locator('article').count(),3);
  await page.getByLabel('Conversation history').screenshot({path:'docs/evidence/comparison-live-refresh.png'});
  await page.getByRole('button',{name:'New chat',exact:true}).click();
  await page.getByText('New conversation started.',{exact:true}).waitFor();
  assert.equal(await page.getByLabel('Conversation history').locator('article').count(),0);
  assert.notEqual(await page.evaluate(()=>localStorage.getItem('stocks.conversation')),saved.conversation_id);
  await page.getByRole('button',{name:'Replay',exact:true}).click();
  await page.getByLabel('From (UTC)').fill('2026-11-12T22:25');
  await page.getByLabel('To (UTC)').fill('2026-11-12T22:34');
  await page.getByRole('button',{name:'Play range',exact:true}).click();
  await page.getByRole('status').getByText('Replay finished',{exact:true}).waitFor();
  await page.getByLabel('Message',{exact:true}).fill('Run a new decision for this chart and compare it with the earlier assessment.');
  const [r]=await Promise.all([page.waitForResponse(r=>r.url().endsWith('/messages')),page.getByRole('button',{name:'Send',exact:true}).click()]);
  const isolated=await r.json();assert.equal(isolated.ok,true);assert.equal(isolated.previous_assessment,null);
  await page.getByText('No earlier assessment for this ticker and data mode in this conversation.',{exact:true}).waitFor();
  await page.getByLabel('Conversation history').screenshot({path:'docs/evidence/comparison-live-new-chat.png'});
  fs.writeFileSync('data/comparison-live.json',JSON.stringify({...saved,isolated},null,2));
  console.log('PASS: restored real three-turn conversation and real assessment in New chat has no earlier result.');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exit(1)});
