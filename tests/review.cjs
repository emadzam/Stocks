const assert = require("node:assert/strict");
const { chromium } = require(process.env.DASH_PLAYWRIGHT || "playwright");

(async () => {
  const browser = await chromium.launch({
    executablePath: process.env.DASH_EDGE || undefined, headless: true,
  });
  try {
    const page = await browser.newPage();
    const base = process.env.DASH_TEST_URL || "http://127.0.0.1:18766";
    await page.goto(base);
    await page.getByRole("status").getByText("Synthetic sample", {exact:true}).waitFor();
    const sent = page.waitForRequest(request => request.url().endsWith("/api/chart-review"));
    const received = page.waitForResponse(response => response.url().endsWith("/api/chart-review"));
    await page.getByRole("button", {name:"Capture and assess chart"}).click();
    const request = (await sent).postDataJSON();
    assert.ok(request.image.startsWith("data:image/png;base64,"));
    assert.equal(request.source, "sample");
    assert.equal(request.minutes, 1);
    assert.deepEqual(request.candles.map(candle => candle.close), [102, 101, 104]);
    const response = await received;
    assert.equal(response.status(), 200);
    const result = await response.json();
    assert.equal(result.ok, false);
    assert.match(result.error.message, /not configured/);
    assert.equal(result.tool_results.length, 0);
    await page.getByText("Assessment returned an error. See details below.", {exact:true}).waitFor();
    console.log("Passed browser PNG/candle capture, request binding, and actual missing-key response.");
  } finally {
    await browser.close();
  }
})().catch(error => {console.error(error); process.exitCode = 1;});
