// Explicit opt-in real model verification. Does not call any trading API.
const assert=require('node:assert/strict'),fs=require('node:fs');
const {chromium}=require(process.env.DASH_PLAYWRIGHT||'playwright');
if(process.env.RUN_LIVE_PART3!=='1')throw Error('Explicit live-call opt-in required.');
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.DASH_EDGE||undefined});
 try{
  const page=await browser.newPage({viewport:{width:1440,height:1080}});page.setDefaultTimeout(120000);
  await page.goto('http://127.0.0.1:8000/');
  const observed=[];
  for(const question of ['What does WAIT mean in this app?','Should I wait?','Please assess the chart currently on screen.']){
   await page.getByLabel('Message',{exact:true}).fill(question);
   const [r]=await Promise.all([page.waitForResponse(r=>r.url().endsWith('/messages')),
    page.getByRole('button',{name:'Send',exact:true}).click()]);
   const result=await r.json();assert.equal(result.ok,true,JSON.stringify(result.error));observed.push({question,result});
   if(observed.length<3)assert.equal(result.current_assessment,null,'Rule/ambiguous question requested a decision');
  }
  const a=observed[2].result.current_assessment;assert.equal(a.ok,true);
  const p=a.decision.probabilities?.[a.decision.action]??'unavailable';
  const panel=page.getByLabel('Current chart decision');
  await panel.getByText(`Choice ${a.decision.action} · Probability ${p}`,{exact:true}).waitFor();
  assert.match(observed[1].result.explanation,/\?|would you|want me|would like/i);
  fs.writeFileSync('data/chat-panel-live.json',JSON.stringify(observed,null,2));
  await panel.screenshot({path:'docs/evidence/chat-panel-live.png'});
  await page.getByLabel('Conversation history').locator('article').last().screenshot({path:'docs/evidence/chat-panel-live-response.png'});
  console.log('PASS: real rules, ambiguous clarification without assessment, explicit chart decision and matching displayed probability. No trading calls.');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exit(1)});
