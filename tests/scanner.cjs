const assert = require("node:assert/strict");
const { chromium } = require(process.env.DASH_PLAYWRIGHT || "playwright");

(async () => {
  const browser = await chromium.launch({executablePath:process.env.DASH_EDGE || undefined, headless:true});
  try {
    const page = await browser.newPage();
    page.setDefaultTimeout(20000);
    await page.goto("http://127.0.0.1:18774");
    const region = page.getByRole("region", {name:"Recorded cutoff scan"});
    await page.getByLabel("Scan tickers", {exact:true}).fill("AAPL, MSFT, NVDA, AMZN, GOOGL");
    async function saveScan(cutoff) {
      await page.getByLabel("Recorded cutoff (UTC)", {exact:true}).fill(cutoff);
      const response = page.waitForResponse(r => r.url().endsWith("/api/scans") && r.request().method() === "POST");
      await page.getByRole("button", {name:"Save cutoff scan", exact:true}).click();
      const result = await (await response).json();
      await page.getByRole("status").getByText("Scan saved. Images and bars are frozen at the recorded cutoff.", {exact:true}).waitFor();
      return result;
    }
    await saveScan("2026-11-12T17:02");
    await page.getByRole("button", {name:"Run once", exact:true}).click();
    await page.getByRole("status").getByText("Session: complete", {exact:true}).waitFor();
    const cards = region.locator(".capture-decision");
    assert.equal(await cards.count(), 2);
    const selected = region.locator(".scan-capture").filter({has:page.getByRole("heading", {name:"AAPL · SYNTHETIC TEST DATA", exact:true})});
    await selected.getByText("Returned choice WAIT · Probability 0.8", {exact:false}).waitFor();
    await selected.getByText("Chart time (UTC) 2026-11-12T17:01:00Z", {exact:true}).waitFor();
    const labels = await selected.locator(".capture-decision strong").allTextContents();
    assert.deepEqual(labels, ["read_workstation_rules", "request_chart_assessment"]);
    await selected.screenshot({path:"docs/evidence/scanner-selected-wait.png"});
    await saveScan("2026-11-12T16:52");
    await page.getByRole("button", {name:"Run once", exact:true}).click();
    await page.getByText("No candidates selected.", {exact:true}).waitFor();
    assert.equal(await region.locator(".capture-decision").count(), 0);
    await region.screenshot({path:"docs/evidence/scanner-no-candidates.png"});
    console.log("Passed running-interface selected WAIT, probability 0.8, chart binding, required tool order, and empty candidate scan.");
  } finally { await browser.close(); }
})().catch(error => {console.error(error); process.exitCode=1;});
