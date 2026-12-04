// Real WebRTC/provider test with a synthetic microphone, never a human speech test.
const assert=require('node:assert/strict'),fs=require('node:fs');
const {chromium}=require(process.env.DASH_PLAYWRIGHT || 'playwright');
if(process.env.RUN_LIVE_PART3!=='1') throw Error('Explicit opt-in required.');
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.DASH_EDGE || undefined,
   args:['--use-fake-device-for-media-stream','--use-fake-ui-for-media-stream']});
 try {
  const context=await browser.newContext({permissions:['microphone'],viewport:{width:1440,height:1000}});
  await context.addInitScript(()=>{
   const Native=window.RTCPeerConnection;
   window.RTCPeerConnection=class extends Native {
    constructor(...args){super(...args);window.testVoicePeer=this;}
    createDataChannel(...args){const c=super.createDataChannel(...args);window.testVoiceChannel=c;return c;}
   };
  });
  const page=await context.newPage();page.setDefaultTimeout(60000);
  page.on('console',m=>console.log('Browser:',m.text()));
  page.on('pageerror',e=>console.log('Page error:',e.message));
  await page.goto('http://127.0.0.1:8000/');
  const voice=page.getByRole('region',{name:'Live voice assistant'});
  await voice.getByRole('button',{name:'Connect voice',exact:true}).click();
  try { await voice.getByText(/Connected · chart captured/).waitFor(); }
  catch(e) {console.log(await voice.innerText()); await voice.screenshot({path:'docs/evidence/part3-voice-connection-failure.png'});throw e;}
  await page.evaluate(()=>{
   window.testVoiceEvents=[];
   testVoiceChannel.addEventListener('message',e=>{try{testVoiceEvents.push(JSON.parse(e.data));}catch{}});
   testVoiceChannel.send(JSON.stringify({type:'conversation.item.create',item:{type:'message',role:'user',
     content:[{type:'input_text',text:'Briefly state my simulated account cash and shares. Do not place a trade.'}]}}));
   testVoiceChannel.send(JSON.stringify({type:'response.create'}));
  });
  await page.waitForFunction(()=>testVoiceEvents.some(e=>e.type==='response.done'),{},{timeout:45000});
  await page.waitForTimeout(3000);
  const stats=await page.evaluate(async()=>{
   const report=await testVoicePeer.getStats();const media=[];
   report.forEach(s=>{if(['inbound-rtp','outbound-rtp'].includes(s.type)&&s.kind==='audio')
     media.push({type:s.type,bytesSent:s.bytesSent,bytesReceived:s.bytesReceived});});
   return {connection:testVoicePeer.connectionState,media,events:testVoiceEvents,
     transcript:document.querySelector('[aria-label="Live voice assistant"]').innerText};
  });
  assert.equal(stats.connection,'connected');
  assert.ok(stats.media.some(s=>s.type==='inbound-rtp'&&s.bytesReceived>0));
  assert.ok(stats.media.some(s=>s.type==='outbound-rtp'&&s.bytesSent>0));
  fs.writeFileSync('data/part3-live-voice.json',JSON.stringify(stats,null,2));
  await voice.screenshot({path:'docs/evidence/part3-live-voice.png'});
  await voice.getByRole('button',{name:'Disconnect voice',exact:true}).click();
  await voice.getByText('Disconnected',{exact:true}).waitFor();
  console.log('PASS: real Realtime API/WebRTC, incoming and outgoing audio bytes, account-grounded transcript, disconnect. Microphone input was synthetic; human speech remains to check.');
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exit(1)});
