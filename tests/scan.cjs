const assert = require("node:assert/strict");
const fs = require("node:fs");
const { chromium } = require(process.env.DASH_PLAYWRIGHT || "playwright");

(async () => {
  const browser = await chromium.launch({
    executablePath: process.env.DASH_EDGE || undefined, headless: true,
  });
  const base = process.env.DASH_TEST_URL || "http://127.0.0.1:18772";
  const synthetic = process.env.SCAN_REAL_DATA !== "1";
  try {
    const page = await browser.newPage();
    page.setDefaultTimeout(synthetic ? 20000 : 60000);
    await page.goto(base);
    await page.getByLabel("Scan tickers", {exact:true}).fill("AAPL, MSFT, NVDA, AMZN, GOOGL");
    if (synthetic) await page.getByLabel("Recorded cutoff (UTC)", {exact:true}).fill("2026-11-12T17:02");
    else await page.waitForFunction(() => document.querySelector('section[aria-label="Recorded cutoff scan"] input[type="datetime-local"]').value !== "");
    const created = page.waitForResponse(r => r.url().endsWith("/api/scans") && r.request().method() === "POST");
    await page.getByRole("button", {name:"Save cutoff scan", exact:true}).click();
    const initial = await (await created).json();
    await page.getByRole("status").getByText("Scan saved. Images and bars are frozen at the recorded cutoff.", {exact:true}).waitFor();
    const region = page.getByRole("region", {name:"Recorded cutoff scan", exact:true});
    assert.equal(await region.locator(".scan-image").count(), 5);
    const scanResponse = await page.request.get(base + "/api/scans/" + initial.id);
    const before = await scanResponse.json();
    assert.equal(before.captures.length, 5);
    const images = {};
    for (const capture of before.captures) {
      assert.equal(capture.synthetic, synthetic);
      assert.equal(capture.image_ready, true);
      assert.equal(capture.bars.length, 2);
      assert.deepEqual(capture.bars.map(bar => bar.time),
        [capture.cutoff_ms / 1000 - 120, capture.cutoff_ms / 1000 - 60]);
      images[capture.id] = (await (await page.request.get(base + capture.image_url)).body()).toString("base64");
    }
    if (synthetic) {
      const aapl = before.captures.find(capture => capture.symbol === "AAPL");
      assert.deepEqual(aapl.bars.map(bar => bar.close), [100, 101]);
      assert.deepEqual(aapl.bars.map(bar => bar.volume), [4, 6]);
      assert.ok(before.captures.find(capture => capture.symbol === "MSFT").stale_at_cutoff);
      assert.equal(before.captures.find(capture => capture.symbol === "GOOGL").missing_bar_times.length, 2);
    }
    await region.locator(".scan-capture").first().screenshot({
      path:synthetic ? "docs/evidence/scan-synthetic.png" : "docs/evidence/scan-recorded.png",
    });
    await page.getByRole("button", {name:"Replay", exact:true}).click();
    await page.getByRole("status").getByText("Replay finished", {exact:true}).waitFor();
    await page.getByLabel("From (UTC)").fill(synthetic ? "2026-11-12T17:00" : "2026-11-12T22:22");
    await page.getByLabel("To (UTC)").fill(synthetic ? "2026-11-12T17:03" : "2026-11-20T00:00");
    await page.getByRole("button", {name:"Play range", exact:true}).click();
    await page.getByRole("status").getByText("Replay finished", {exact:true}).waitFor();
    if (synthetic) await page.getByText("In progress · $105.00", {exact:false}).waitFor();
    const after = await (await page.request.get(base + "/api/scans/" + initial.id)).json();
    assert.deepEqual(after, before);
    for (const capture of after.captures) {
      const image = await (await page.request.get(base + capture.image_url)).body();
      assert.equal(image.toString("base64"), images[capture.id]);
    }
    const conflict = await page.request.put(base + "/api/captures/" + after.captures[0].id + "/image", {
      data: {image: "data:image/png;base64," + images[after.captures[1].id]},
    });
    assert.equal(conflict.status(), 409);
    const filename = synthetic ? "data/scan-test-observed.json" : "data/scan-recorded-observed.json";
    fs.writeFileSync(filename, JSON.stringify({scan: before, immutable_after_replay:true}, null, 2));
    await page.reload();
    await page.getByRole("region", {name:"Recorded cutoff scan"}).getByText("Scan ID " + initial.id + " · Cutoff " + initial.settings.cutoff, {exact:true}).waitFor();
    console.log("Passed " + (synthetic ? "SYNTHETIC" : "recorded") + " five-ticker capture, PNG saving, bar times, replay immutability, image replacement rejection, and refresh restoration. Scan " + initial.id);
  } finally {
    await browser.close();
  }
})().catch(error => {console.error(error); process.exitCode = 1;});
