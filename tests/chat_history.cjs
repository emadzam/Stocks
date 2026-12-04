const assert = require("node:assert/strict");
const fs = require("node:fs");
const { chromium } = require(process.env.DASH_PLAYWRIGHT || "playwright");
const base = "http://127.0.0.1:18771";

(async () => {
  const browser = await chromium.launch({
    executablePath: process.env.DASH_EDGE || undefined, headless: true,
  });
  const restoring = process.env.CHAT_TEST_PHASE === "restart";
  const context = await browser.newContext(restoring ? {storageState:"data/chat-storage.json"} : {});
  const page = await context.newPage();
  page.setDefaultTimeout(15000);
  try {
    await page.goto(base);
    const history = page.getByLabel("Conversation history");
    if (restoring) {
      await page.getByText("Chart chat", {exact:true}).waitFor();
      await page.waitForFunction(() => document.querySelectorAll(".chat-turn").length === 3);
      const state = JSON.parse(fs.readFileSync("data/chat-observed.json", "utf8"));
      assert.equal(await page.evaluate(() => localStorage.getItem("stocks.conversation")), state.conversation_id);
      assert.equal(await history.locator("article").count(), 3);
      await history.screenshot({path:"docs/evidence/chat-04-after-restart.png"});
      await page.getByRole("button", {name:"New chat", exact:true}).click();
      await page.getByText("New conversation started.", {exact:true}).waitFor();
      assert.equal(await history.locator("article").count(), 0);
      await page.getByRole("button", {name:"Replay", exact:true}).click();
      await page.getByRole("status").getByText("Replay finished", {exact:true}).waitFor();
      const message = "Run a new decision for this chart and compare it with the earlier assessment.";
      await page.getByLabel("Message", {exact:true}).fill(message);
      const returned = page.waitForResponse(r => r.url().endsWith("/messages"));
      await page.getByRole("button", {name:"Send", exact:true}).click();
      const result = await (await returned).json();
      assert.equal(result.previous_assessment, null);
      assert.match(result.comparison.message, /No earlier assessment/);
      const newId = await page.evaluate(() => localStorage.getItem("stocks.conversation"));
      assert.notEqual(newId, state.conversation_id);
      await history.getByText(result.comparison.message, {exact:true}).waitFor();
      await history.screenshot({path:"docs/evidence/chat-05-new-chat.png"});
      console.log("Passed backend restart restoration and New chat assessment isolation.");
      return;
    }

    await page.getByRole("button", {name:"Replay", exact:true}).click();
    await page.getByRole("status").getByText("Replay finished", {exact:true}).waitFor();
    async function range(start, end) {
      await page.getByLabel("From (UTC)").fill(start);
      await page.getByLabel("To (UTC)").fill(end);
      await page.getByRole("button", {name:"Play range", exact:true}).click();
      await page.getByRole("status").getByText("Replay finished", {exact:true}).waitFor();
    }
    await range("2026-11-12T17:00", "2026-11-12T17:01");
    await page.getByText("Complete · $201.00", {exact:false}).or(page.getByText("In progress · $201.00", {exact:false})).waitFor();
    const questions = [
      "What does WAIT mean in this app?",
      "Run the decision on the chart I'm looking at. What do you recommend?",
      "Run a new decision for this chart and compare it with the earlier assessment.",
    ];
    const results = [];
    for (let index = 0; index < questions.length; index++) {
      if (index === 2) {
        await range("2026-11-12T17:01", "2026-11-12T17:02");
        await page.getByText("In progress · $202.00", {exact:false}).or(page.getByText("Complete · $202.00", {exact:false})).waitFor();
      }
      if (index > 0) {
        await page.getByRole("region", {name:"Price and volume", exact:true})
          .screenshot({path:`docs/evidence/chat-chart-0${index + 1}.png`});
      }
      await page.getByLabel("Message", {exact:true}).fill(questions[index]);
      const returned = page.waitForResponse(r => r.url().endsWith("/messages"));
      await page.getByRole("button", {name:"Send", exact:true}).click();
      const result = await (await returned).json();
      assert.equal(result.ok, true);
      results.push(result);
      await page.getByRole("status").getByText("Response received.", {exact:true}).waitFor();
      await history.locator("article").last().screenshot({path:`docs/evidence/chat-0${index + 1}.png`});
      if (result.current_assessment?.ok) {
        const a=result.current_assessment;
        const panel=page.getByLabel('Current chart decision');
        await panel.getByText(`Choice ${a.decision.action} · Probability ${a.decision.probabilities[a.decision.action]}`,{exact:true}).waitFor();
        assert.ok((await panel.innerText()).includes(a.symbol));
      }
    }
    assert.deepEqual(results[0].tool_results.map(r => r.tool), ["read_workstation_rules"]);
    assert.match(results[0].explanation, /WAIT means remain in cash/);
    for (const result of results.slice(1)) {
      assert.deepEqual(result.tool_results.map(r => r.tool), ["read_workstation_rules", "request_chart_assessment"]);
    }
    assert.equal(results[1].current_assessment.decision.action, "buy");
    assert.deepEqual(results[1].current_assessment.decision.probabilities, {buy:0.7, sell:0.1, hold:0.2});
    assert.equal(results[1].previous_assessment, null);
    assert.equal(results[2].current_assessment.decision.action, "hold");
    assert.deepEqual(results[2].current_assessment.decision.probabilities, {buy:0.2, sell:0.1, hold:0.7});
    assert.deepEqual(results[2].previous_assessment, results[1].current_assessment);
    assert.equal(results[2].previous_assessment.chart_time, 1794502800);
    assert.equal(results[2].current_assessment.chart_time, 1794502860);
    assert.notEqual(results[1].snapshot_id, results[2].snapshot_id);
    const lastTurn = history.locator("article").last();
    await lastTurn.getByText("Chart time (UTC) 2026-11-12T17:00:00Z", {exact:true}).waitFor();
    await lastTurn.getByText("Chart time (UTC) 2026-11-12T17:01:00Z", {exact:true}).waitFor();
    await lastTurn.getByText('Probabilities {"buy":0.2,"sell":0.1,"hold":0.7}', {exact:true}).waitFor();
    assert.ok(results[2].explanation.includes('"chart_time":1794502800') || results[2].explanation.includes('"chart_time": 1794502800'));
    const id = await page.evaluate(() => localStorage.getItem("stocks.conversation"));
    fs.writeFileSync("data/chat-observed.json", JSON.stringify({conversation_id:id, results}, null, 2));
    await page.reload();
    await page.waitForFunction(() => document.querySelectorAll(".chat-turn").length === 3);
    assert.equal(await page.evaluate(() => localStorage.getItem("stocks.conversation")), id);
    await context.storageState({path:"data/chat-storage.json"});
    console.log("Passed all three questions, tools, exact probabilities, both chart times, updated chart, and refresh history.");
  } finally {
    await browser.close();
  }
})().catch(error => {console.error(error); process.exitCode = 1;});
