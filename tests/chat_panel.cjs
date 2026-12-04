// Deterministic SDK tool fixture; provider is explicitly mocked by chat_server.
const assert=require('node:assert/strict');
const {chromium}=require(process.env.DASH_PLAYWRIGHT || 'playwright');
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.DASH_EDGE||undefined});
 try{
  const page=await browser.newPage({viewport:{width:1440,height:1080}});page.setDefaultTimeout(15000);
  await page.goto('http://127.0.0.1:18771/');
  const history=page.getByLabel('Conversation history'), panel=page.getByLabel('Current chart decision');
  async function send(question,change){
   await page.getByLabel('Message',{exact:true}).fill(question);
   const response=page.waitForResponse(r=>r.url().endsWith('/messages'));
   await page.getByRole('button',{name:'Send',exact:true}).click();
   if(change)await change();
   const r=await response;const data=await r.json();
   await page.waitForFunction(()=>!document.querySelector('.chat-form button').disabled);
   return data;
  }
  const rules=await send('What does WAIT mean in this app?');
  assert.deepEqual(rules.tool_results.map(t=>t.tool),['read_workstation_rules']);
  assert.equal(await panel.count(),0);
  const ambiguous=await send('Should I wait?');
  assert.equal(ambiguous.current_assessment,null);
  const assessed=await send('Run a decision on this chart.');
  const a=assessed.current_assessment;
  assert.equal(a.ok,true);assert.equal(a.decision.action,'buy');
  await panel.getByText('Choice buy · Probability 0.7',{exact:true}).waitFor();
  assert.match(await panel.innerText(),new RegExp(a.symbol));
  assert.match(await history.locator('article').last().innerText(),/Choice buy/);
  await panel.getByText('Captured image',{exact:true}).click();
  assert.ok((await panel.locator('img').getAttribute('src')).startsWith('data:image/png;base64,'));
  await panel.screenshot({path:'docs/evidence/chat-panel-mock.png'});
  await page.route('**/messages',async route=>{
   if (!route.request().postDataJSON().question.includes('wrong ticker')) return route.continue();
   const r=await route.fetch();const data=await r.json();
   data.current_assessment.symbol='MSFT';
   await route.fulfill({response:r,json:data});
  });
  await send('Run a decision wrong ticker test.');
  assert.doesNotMatch(await panel.innerText(),/MSFT/);
  await panel.getByText('Choice buy · Probability 0.7',{exact:true}).waitFor();
  const failed=await send('Run a decision failure check.');
  assert.equal(failed.ok,false);
  assert.match(failed.current_assessment.error.message,/Mock provider unavailable/);
  // A failed request must not replace the prior successful result with invented values.
  await panel.getByText('Choice buy · Probability 0.7',{exact:true}).waitFor();
  await send('Run a slow decision on this chart.',async()=>{
   await page.getByRole('button',{name:'Replay',exact:true}).click();
   await page.getByRole('status').getByText('Replay finished',{exact:true}).waitFor();
  });
  assert.equal(await panel.count(),0);
  await page.getByText('Response saved for the earlier snapshot. Current chart unchanged.',{exact:true}).waitFor();
  await history.locator('article').last().screenshot({path:'docs/evidence/chat-delayed-snapshot.png'});
  console.log('PASS: rules/ambiguous no assessment, matching tool/chat/chart choice and probability, preview, provider failure, delayed different-snapshot isolation. Provider mocked.');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exit(1)});
