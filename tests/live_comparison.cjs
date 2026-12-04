// Real SDK/model comparison with recorded AAPL replay. No trading calls.
const assert=require('node:assert/strict'),fs=require('node:fs');
const {chromium}=require(process.env.DASH_PLAYWRIGHT||'playwright');
if(process.env.RUN_LIVE_PART3!=='1')throw Error('Explicit live-call opt-in required.');
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.DASH_EDGE||undefined});
 try{
  const page=await browser.newPage({viewport:{width:1440,height:1080}});page.setDefaultTimeout(120000);
  await page.goto('http://127.0.0.1:8000/');
  await page.getByRole('button',{name:'Replay',exact:true}).click();
  await page.getByRole('status').getByText('Replay finished',{exact:true}).waitFor();
  async function range(end){
   await page.getByLabel('From (UTC)').fill('2026-11-12T22:25');
   await page.getByLabel('To (UTC)').fill(end);
   await page.getByRole('button',{name:'Play range',exact:true}).click();
   await page.getByRole('status').getByText('Replay finished',{exact:true}).waitFor();
  }
  await range('2026-11-12T22:32');
  const id=await page.evaluate(()=>localStorage.getItem('stocks.conversation'));
  const questions=['What does WAIT mean in this app?',"Run the decision on the chart I'm looking at. What do you recommend?",'Run a new decision for this chart and compare it with the earlier assessment.'];
  const results=[];
  for(let i=0;i<3;i++){
   if(i===2)await range('2026-11-12T22:34');
   await page.getByLabel('Message',{exact:true}).fill(questions[i]);
   const [r]=await Promise.all([page.waitForResponse(r=>r.url().endsWith('/messages')),page.getByRole('button',{name:'Send',exact:true}).click()]);
   const result=await r.json();results.push(result);assert.equal(result.ok,true,JSON.stringify(result.error));
   assert.equal(await page.evaluate(()=>localStorage.getItem('stocks.conversation')),id);
   await page.getByLabel('Conversation history').locator('article').last().screenshot({path:`docs/evidence/comparison-live-${i+1}.png`});
  }
  assert.equal(results[0].current_assessment,null);
  assert.equal(results[1].previous_assessment,null);
  assert.deepEqual(results[2].previous_assessment,results[1].current_assessment);
  const a=results[2].current_assessment,b=results[2].previous_assessment;
  assert.ok(a.chart_time>b.chart_time);assert.notEqual(a.snapshot_id,b.snapshot_id);
  const turn=page.getByLabel('Conversation history').locator('article').last();
  for(const item of [a,b]){
   const stamp=new Date(item.chart_time*1000).toISOString().replace('.000Z','Z');
   await turn.getByText(`Chart time (UTC) ${stamp}`,{exact:true}).waitFor();
   await turn.getByText(`Choice ${item.decision.action}`,{exact:true}).first().waitFor();
  }
  const panel=page.getByLabel('Current chart decision');
  await panel.getByText(`Choice ${a.decision.action} · Probability ${a.decision.probabilities?.[a.decision.action]??'unavailable'}`,{exact:true}).waitFor();
  await panel.screenshot({path:'docs/evidence/comparison-live-chart.png'});
  fs.writeFileSync('data/comparison-live.json',JSON.stringify({conversation_id:id,results},null,2));
  await page.reload();await page.getByLabel('Conversation history').locator('article').nth(2).waitFor();
  assert.equal(await page.evaluate(()=>localStorage.getItem('stocks.conversation')),id);
  await page.getByRole('button',{name:'New chat',exact:true}).click();
  await page.getByText('New conversation started.',{exact:true}).waitFor();
  assert.equal(await page.getByLabel('Conversation history').locator('article').count(),0);
  assert.equal(await page.getByLabel('Current chart decision').count(),0);
  await page.getByRole('button',{name:'Replay',exact:true}).click();
  await range('2026-11-12T22:34');
  await page.getByLabel('Message',{exact:true}).fill(questions[2]);
  const [r]=await Promise.all([page.waitForResponse(r=>r.url().endsWith('/messages')),page.getByRole('button',{name:'Send',exact:true}).click()]);
  const isolated=await r.json();assert.equal(isolated.ok,true);assert.equal(isolated.previous_assessment,null);
  await page.getByText('No earlier assessment for this ticker and data mode in this conversation.',{exact:true}).waitFor();
  await page.getByLabel('Conversation history').screenshot({path:'docs/evidence/comparison-live-new-chat.png'});
  fs.writeFileSync('data/comparison-live.json',JSON.stringify({conversation_id:id,results,isolated},null,2));
  console.log('PASS: real three-question recorded replay comparison, later chart/card, exact tool values, refresh restoration and New chat isolation.');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exit(1)});
