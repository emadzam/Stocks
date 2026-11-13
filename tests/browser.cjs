const assert = require("node:assert/strict");
const { chromium } = require(process.env.DASH_PLAYWRIGHT || "playwright");
(async () => {
  const url = process.env.DASH_TEST_URL || "http://127.0.0.1:18766";
  const health = await fetch(url + "/api/health");
  assert.equal(health.status, 200);
  assert.deepEqual(await health.json(), { status: "ok" });
  const history = await fetch(url + "/api/history");
  assert.equal(history.status, 200);
  assert.deepEqual(await history.json(), [
    {timestamp:"2026-11-09T14:30:00Z",open:100,high:103,low:99,close:102,volume:1200},
    {timestamp:"2026-11-09T14:31:00Z",open:102,high:104,low:100,close:101,volume:850},
    {timestamp:"2026-11-09T14:32:00Z",open:101,high:105,low:101,close:104,volume:1500},
  ]);
  const browser = await chromium.launch({ executablePath: process.env.DASH_EDGE, headless: true });
  try {
    const page = await browser.newPage();
    const errors = [];
    page.on("pageerror", error => errors.push(error.message));
    await page.goto(url);
    await page.getByRole("status").getByText("Synthetic sample").waitFor({ timeout: 8000 });
    await page.getByRole("button", {name:"Check connection"}).click();
    await page.getByText("HTTP 200 · status: ok").waitFor();
    const selector = page.getByLabel("Inspect candle");
    assert.equal(await selector.locator("option").count(), 4);
    await selector.selectOption({label:"2026-11-09T14:31:00Z"});
    await page.getByText("2026-11-09T14:31:00Z · Open 102 · High 104 · Low 100 · Close 101 · Volume 850", {exact:true}).waitFor();
    assert.ok(await page.locator(".chart canvas").count() > 0);
    const duration = page.getByLabel("Candle duration (minutes)");
    const apply = page.getByRole("button", {name:"Apply", exact:true});
    await duration.fill("5");
    await apply.click();
    await page.getByRole("heading", {name:"5-minute candles"}).waitFor();
    await page.getByText("2026-11-09T14:30:00Z · Open 100 · High 105 · Low 99 · Close 104 · Volume 3550 · 3/5 minutes observed", {exact:true}).waitFor();
    await page.getByRole("button", {name:"Live"}).click();
    await page.getByRole("status").getByText("Feed unavailable").waitFor();
    await page.getByText("Volume unavailable for latest candle").waitFor();
    await page.getByRole("heading", {name:"5-minute candles"}).waitFor();
    await page.getByText("Last receipt time (UTC)").waitFor();
    await page.getByRole("button", {name:"Replay"}).click();
    await page.getByRole("status").getByText("Replay finished").waitFor();
    await page.getByText("$202.00", {exact:false}).waitFor();
    await page.getByText("2/5 minutes observed", {exact:false}).waitFor();
    await page.getByText("Replay observation (UTC)").waitFor();
    await page.getByLabel("From (UTC)").fill("2026-11-12T17:00");
    await page.getByLabel("To (UTC)").fill("2026-11-12T17:01");
    await page.getByRole("button", {name:"Play range"}).click();
    await page.getByRole("status").getByText("Replay finished").waitFor();
    await page.getByText("$201.00", {exact:false}).waitFor();
    await page.getByLabel("From (UTC)").fill("2026-11-12T16:00");
    await page.getByLabel("To (UTC)").fill("2026-11-12T16:01");
    await page.getByRole("button", {name:"Play range"}).click();
    await page.getByRole("status").getByText("No recordings yet").waitFor();
    assert.deepEqual(errors, []);
    console.log("Passed: health round trip, all CSV fields, chart inspection, unavailable live mode, and SQLite replay.");
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
