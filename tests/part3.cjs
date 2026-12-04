// Synthetic bars, mocked Decision API, real browser UI; no live-provider claims.
const assert=require('node:assert/strict');
const {chromium}=require(process.env.DASH_PLAYWRIGHT || 'playwright');
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.DASH_EDGE || undefined,
   args:['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream']});
 try {
  const context=await browser.newContext({permissions:['microphone'],viewport:{width:1440,height:1000}});
  const page=await context.newPage();const errors=[];page.on('pageerror',e=>errors.push(e.message));
  const base=process.env.PART3_TEST_URL || 'http://127.0.0.1:18778';
  await page.route('**/api/history',route=>route.fulfill({json:[13,10,7,13,19].map((c,i,a)=>({
    timestamp:new Date((1796304600+i*60)*1000).toISOString(),open:i?a[i-1]:c,
    high:Math.max(i?a[i-1]:c,c),low:Math.min(i?a[i-1]:c,c),close:c,volume:100}))}));
  await page.goto(base);
  const paper=page.getByRole('region',{name:'AI paper trading'});
  await paper.getByRole('button',{name:'Assess and run one cycle'}).click();
  await paper.getByText('AI buy · MOCK provider for deterministic tests.').waitFor();
  await paper.getByText(/order queued/).first().waitFor();
  await paper.screenshot({path:'docs/evidence/part3-paper-mock.png'});
  await paper.getByRole('button',{name:'Assess and run one cycle'}).click();
  await paper.getByText('This completed bar was already processed; no new model call.').waitFor();
  const voice=page.getByRole('region',{name:'Live voice assistant'});
  await voice.getByRole('button',{name:'Connect voice',exact:true}).click();
  await voice.getByText('OPENAI_API_KEY is not configured on the backend.',{exact:true}).waitFor();
  assert.equal(await voice.getByRole('button',{name:'Disconnect voice'}).isDisabled(),true);
  await voice.screenshot({path:'docs/evidence/part3-voice-unavailable.png'});
  await page.evaluate(()=>{navigator.mediaDevices.getUserMedia=()=>Promise.reject(new Error('Microphone permission denied (test).'));});
  await voice.getByRole('button',{name:'Connect voice',exact:true}).click();
  await voice.getByText('Microphone permission denied (test).',{exact:true}).waitFor();
  assert.deepEqual(errors,[]);
  console.log('PASS: mock AI/SMA queued order, repeated-bar deduplication, missing voice key, microphone denial and cleanup. No live provider calls.');
 } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exit(1)});
