const assert = require("node:assert/strict");
const fs = require("node:fs");
const { chromium } = require(process.env.DASH_PLAYWRIGHT || "playwright");
const base = "http://127.0.0.1:18774";

(async () => {
  const browser = await chromium.launch({executablePath:process.env.DASH_EDGE || undefined, headless:true});
  try {
    const page = await browser.newPage();
    page.setDefaultTimeout(30000);
    await page.goto(base);
    await page.getByLabel("Scan tickers", {exact:true}).fill("AAPL, MSFT, NVDA, AMZN, GOOGL");
    await page.getByLabel("Recorded cutoff (UTC)", {exact:true}).fill("2026-11-12T17:02");
    await page.getByRole("button", {name:"Save cutoff scan", exact:true}).click();
    await page.getByRole("status").getByText("Scan saved. Images and bars are frozen at the recorded cutoff.", {exact:true}).waitFor();

    async function launch(button) {
      const sent = page.waitForResponse(r => r.url().includes("/sessions?once=") && r.request().method()==="POST");
      await page.getByRole("button", {name:button, exact:true}).click();
      return await (await sent).json();
    }
    async function state(id) {
      return await (await page.request.get(base + "/api/sessions/" + id)).json();
    }
    const once = await launch("Run once");
    await page.getByRole("status").getByText("Session: complete", {exact:true}).waitFor();
    const first = await state(once.id);
    assert.equal(first.cycles_completed, 1);
    assert.equal(first.calls_started, 8);
    assert.equal(first.assessments.length, 2);
    const events = await (await page.request.get(base + "/api/sessions/" + once.id + "/activity")).json();
    assert.equal(events.filter(row => row.kind==="duplicate").length, 2);
    assert.equal(events.filter(row => row.kind==="call_started" && row.data.role==="decision_api").length, 2);
    assert.ok(events.some(row => row.kind==="scanner_evidence"));
    assert.ok(events.some(row => row.kind==="tool_result" && row.capture_id===first.assessments[0].capture_id));
    await page.getByText("Read-only activity log", {exact:true}).click();
    await page.getByLabel("Activity category", {exact:true}).selectOption("scanner_evidence");
    await page.getByRole("region", {name:"Recorded cutoff scan"}).locator(".chat-turn").first()
      .screenshot({path:"docs/evidence/session-scanner-evidence.png"});
    await page.getByLabel("Activity category", {exact:true}).selectOption("tool_result");
    await page.getByRole("region", {name:"Recorded cutoff scan"}).locator(".chat-turn")
      .filter({hasText:first.assessments[0].capture_id}).filter({hasText:"request_chart_assessment"}).first()
      .screenshot({path:"docs/evidence/session-corresponding-result.png"});
    await page.getByLabel("Activity category", {exact:true}).selectOption("duplicate");
    await page.getByRole("region", {name:"Recorded cutoff scan"}).screenshot({path:"docs/evidence/session-duplicate-delivery.png"});

    await page.getByLabel("Interval (seconds)", {exact:true}).fill("0.05");
    await page.getByLabel("Maximum cycles", {exact:true}).fill("2");
    const started = await launch("Start");
    await page.getByRole("status").getByText("Session: complete", {exact:true}).waitFor();
    const complete = await state(started.id);
    assert.equal(complete.cycles_completed, 2);
    assert.equal(complete.calls_started, 16);
    assert.equal(complete.assessments.length, 4);

    await page.getByLabel('Session call limit', {exact:true}).fill('4');
    const limited = await launch('Start');
    await page.getByRole('status').getByText('Session: limit_reached', {exact:true}).waitFor();
    const quota = await state(limited.id);
    assert.equal(quota.calls_started, 4);
    assert.equal(quota.cycles_started, 1);
    assert.equal(quota.assessments.length, 1);
    const quotaEvents = await (await page.request.get(base+'/api/sessions/'+limited.id+'/activity')).json();
    assert.equal(quotaEvents.filter(row=>row.kind==='call_started'&&row.data.role==='decision_api').length,1);
    await page.getByLabel('Session call limit', {exact:true}).fill('20');

    await page.getByLabel("Maximum cycles", {exact:true}).fill("5");
    const slow = await launch("Start");
    for (let attempt=0; attempt<100; attempt++) {
      if ((await state(slow.id)).calls_started>0) break;
      await page.waitForTimeout(20);
    }
    const stopped = page.waitForResponse(r => r.url().endsWith("/stop") && r.request().method()==="POST");
    await page.getByRole("button", {name:"Stop", exact:true}).click();
    const atStop = await (await stopped).json();
    await page.getByRole("status").getByText("Session: stopped", {exact:true}).waitFor();
    const final = await state(slow.id);
    assert.equal(final.calls_started, atStop.calls_started);
    assert.equal(final.cycles_started, 1);
    assert.equal(final.assessments.length, 0);
    const late = await (await page.request.get(base + "/api/sessions/" + slow.id + "/activity")).json();
    assert.ok(late.some(row => row.kind==="late"));
    await page.getByLabel("Activity category", {exact:true}).selectOption("late");
    await page.getByRole("region", {name:"Recorded cutoff scan"}).screenshot({path:"docs/evidence/session-slow-stop.png"});
    fs.writeFileSync("data/session-observed.json", JSON.stringify({once:first, cycles:complete, limited:quota, stopped:final, late}, null, 2));
    console.log("Passed Run once, serial Start cycles, Decision API counting, repeated delivery, one completed assessment per candidate/cycle, and Stop with a late slow response.");
  } finally { await browser.close(); }
})().catch(error => {console.error(error); process.exitCode=1;});
