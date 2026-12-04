import tempfile
import unittest
import uuid
from datetime import datetime, timezone
from unittest.mock import patch

from backend.market import Market
from backend.scans import ScanStore, ScanRequest, DEFAULT_TICKERS
from backend.scan_agents import AgentRuns, Candidate, ScannerSelection, ScanOptions, eligible_captures, original_snapshot, validate_selection
from tests.scan_fixture import CUTOFF_MS, seed_scan_data
from tests.scanner_server import mock_run, mock_assess
from test_review_agent import png_url


class ScannerTests(unittest.IsolatedAsyncioTestCase):
    async def test_checked_selection_wait_and_empty(self):
        with tempfile.TemporaryDirectory() as directory:
            market = Market(":memory:")
            self.addCleanup(market.db.close)
            seed_scan_data(market)
            store = ScanStore(market.db, directory, synthetic=True)
            scan = store.create(ScanRequest(id=uuid.uuid4(), tickers=DEFAULT_TICKERS,
                                cutoff=datetime.fromtimestamp(CUTOFF_MS / 1000, timezone.utc)))
            for capture in scan["captures"]:
                store.save_image(capture["id"], png_url())
            scan = store.get_scan(scan["id"])
            ranked = eligible_captures(scan)
            self.assertEqual([capture["symbol"] for capture, _ in ranked], ["AAPL", "AMZN"])
            aapl = ranked[0][0]
            accepted = Candidate(ticker='AAPL', capture_id=aapl['id'], observation='Rising complete bars.')
            for bad_candidates in (
                [accepted, accepted],
                [Candidate(ticker='AAPL', capture_id='not-in-scan', observation='Invented ID.')],
                [Candidate(ticker='AMZN', capture_id=ranked[1][0]['id'], observation='Second rank.'), accepted],
            ):
                with self.assertRaises(ValueError):
                    validate_selection(scan, ScannerSelection(candidates=bad_candidates), 3)
            with self.assertRaises(ValueError):
                validate_selection(scan, ScannerSelection(candidates=[
                    Candidate(ticker="MSFT", capture_id=aapl["id"], observation="Wrong ticker")]), 3)
            with self.assertRaises(ValueError):
                validate_selection(scan, ScannerSelection(candidates=[
                    Candidate(ticker="AMZN", capture_id=ranked[1][0]["id"], observation="Too low for limit one")]), 1)
            self.assertEqual(original_snapshot(store, aapl["id"]).candles[-1].close, 101)
            with patch.object(store, 'image', return_value=b'altered image'):
                with self.assertRaisesRegex(ValueError, 'image hash'):
                    original_snapshot(store, aapl['id'])
            runs = AgentRuns(market.db, store)
            run = runs.create(scan["id"], ScanOptions(limit=1))
            with (
                patch.dict("os.environ", {"OPENAI_API_KEY": "test-only"}),
                patch("backend.scan_agents.Runner.run", mock_run),
                patch("backend.review_agent.assess_chart", mock_assess),
            ):
                await runs.execute(run["id"])
                result = runs.get(run["id"])
                self.assertEqual(result["status"], "complete")
                self.assertEqual(len(result["candidates"]), 1)
                candidate = result["candidates"][0]
                self.assertEqual(candidate["result"]["decision"]["action"], "wait")
                self.assertEqual(candidate["result"]["decision"]["probabilities"]["wait"], 0.8)
                self.assertEqual([row["tool"] for row in candidate["tool_results"]],
                                 ["read_workstation_rules", "request_chart_assessment"])
                empty = store.create(ScanRequest(id=uuid.uuid4(), tickers=DEFAULT_TICKERS,
                                    cutoff=datetime.fromtimestamp((CUTOFF_MS - 600000) / 1000, timezone.utc)))
                for capture in empty["captures"]:
                    store.save_image(capture["id"], png_url())
                run = runs.create(empty["id"], ScanOptions())
                await runs.execute(run["id"])
                self.assertEqual(runs.get(run["id"])["candidates"], [])
                self.assertEqual(runs.get(run["id"])["status"], "complete")

    async def test_ties(self):
        capture = {"id":"one", "symbol":"ZZZ", "cutoff_ms":CUTOFF_MS, "image_ready":True,
                   "stale_at_cutoff":False,
                   "bars":[{"time":CUTOFF_MS//1000-120,"complete":True,"missing":False,"close":100},
                           {"time":CUTOFF_MS//1000-60,"complete":True,"missing":False,"close":101}]}
        other = {**capture, "id":"two", "symbol":"AAA"}
        self.assertEqual([row[0]["symbol"] for row in eligible_captures({"captures":[capture,other]})], ["AAA","ZZZ"])


if __name__ == "__main__":
    unittest.main()
