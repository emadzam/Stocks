// Explicit opt-in real chatbot test; no mocked model response.
const assert=require('node:assert/strict'),fs=require('node:fs');
const {chromium}=require(process.env.DASH_PLAYWRIGHT || 'playwright');
if(process.env.RUN_LIVE_PART3!=='1') throw Error('Explicit opt-in required.');
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.DASH_EDGE || undefined});
 try{
  const page=await browser.newPage({viewport:{width:1440,height:1000}});page.setDefaultTimeout(120000);
  await page.goto('http://127.0.0.1:8000/');
  await page.getByRole('button',{name:'New chat',exact:true}).click();
  await page.getByLabel('Message',{exact:true}).fill('What does WAIT mean here, and what are my current simulated cash and shares?');
  const [r]=await Promise.all([
   page.waitForResponse(r=>r.url().includes('/messages')&&r.request().method()==='POST'),
   page.getByRole('button',{name:'Send',exact:true}).click()]);
  const result=await r.json();fs.writeFileSync('data/part3-live-chat.json',JSON.stringify(result,null,2));
  assert.equal(result.ok,true,JSON.stringify(result.error));
  assert.ok(result.tool_results.some(t=>t.tool==='read_workstation_rules'));
  assert.match(result.explanation,/1,?000|thousand/i);assert.match(result.explanation,/zero|0/);
  await page.getByLabel('Conversation history').screenshot({path:'docs/evidence/part3-live-chat.png'});
  console.log('PASS: real SDK chat, rules tool, account-grounded cash/shares answer.');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exit(1)});
