const assert = require("node:assert/strict");
const { chromium } = require(process.env.DASH_PLAYWRIGHT || "playwright");

(async () => {
  const browser = await chromium.launch({
    executablePath: process.env.DASH_EDGE || undefined, headless: true,
  });
  try {
    const page = await browser.newPage();
    page.setDefaultTimeout(10000);
    const errors = [];
    page.on("pageerror", error => errors.push(error.message));
    const base = process.env.DASH_TEST_URL || "http://127.0.0.1:18766";
    await page.goto(base);
    await page.getByLabel("History", {exact: true}).selectOption("sample");
    await page.getByRole("button", {name: "Run backtest"}).click();
    await page.getByText("Backtest saved. Each run starts a new simulated account.", {exact:true}).waitFor();
    assert.ok(await page.locator(".strategy tbody tr").count() > 0);
    await page.getByText("Account and indicator history", {exact:true}).click();
    await page.getByRole("cell", {name:"16.0000", exact:true}).first().waitFor();
    await page.getByLabel("Short SMA", {exact:true}).fill("4");
    await page.getByRole("button", {name:"Run backtest"}).click();
    await page.getByText("Short SMA must be smaller than long SMA.", {exact:true}).waitFor();
    assert.deepEqual(errors, []);
    const response = await page.request.post(base + "/api/backtest", {
      data: {source:"sample", short:2, long:3, initial_cash:1000},
    });
    assert.equal(response.status(), 200);
    const result = await response.json();
    const saved = await page.request.get(base + "/api/backtests/" + result.id);
    assert.deepEqual(await saved.json(), result);
    const historical = await page.request.post(base + "/api/backtest", {
      data: {source:"recorded_demo", short:2, long:3, initial_cash:1000},
    });
    assert.equal(historical.status(), 200);
    const recorded = await historical.json();
    assert.equal(recorded.candles.length, 136);
    assert.equal(recorded.fills.length, 61);
    assert.ok(Math.abs(recorded.summary.equity - 1000.4962) < 0.000001);
    console.log("Passed Part 2 browser controls, indicators, account table, validation, and saved-run retrieval.");
  } finally {
    await browser.close();
  }
})().catch(error => {console.error(error); process.exitCode = 1;});
