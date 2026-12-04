import asyncio
import tempfile
import time
import unittest
import uuid
from datetime import datetime, timezone
from unittest.mock import patch

from backend.market import Market
from backend.scans import ScanStore, ScanRequest, DEFAULT_TICKERS
from backend.scan_agents import AgentRuns
from backend.cycle_sessions import CountedProvider, CycleControl, CycleSessions, SessionOptions, WorkStopped
from tests.scan_fixture import CUTOFF_MS, seed_scan_data
from tests.scanner_server import mock_run, mock_assess, FakeModel
from test_review_agent import png_url
from agents import Agent, Runner, RunConfig
from agents.items import ModelResponse
from agents.usage import Usage
from agents.models.interface import ModelProvider
from openai.types.responses import ResponseOutputMessage, ResponseOutputText


class SessionTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        market = Market(":memory:")
        self.addCleanup(market.db.close)
        seed_scan_data(market)
        scans = ScanStore(market.db, folder.name, synthetic=True)
        scan = scans.create(ScanRequest(id=uuid.uuid4(), tickers=DEFAULT_TICKERS,
                            cutoff=datetime.fromtimestamp(CUTOFF_MS / 1000, timezone.utc)))
        for capture in scan["captures"]:
            scans.save_image(capture["id"], png_url())
        self.scan_id = scan["id"]
        self.capture_id = scan["captures"][0]["id"]
        self.manager = CycleSessions(market.db, AgentRuns(market.db, scans))

    async def test_serial_cycles_and_exact_call_limit(self):
        with (
            patch.dict("os.environ", {"OPENAI_API_KEY":"test-only", "TEST_DUPLICATE_DELIVERY":"1"}),
            patch("backend.scan_agents.Runner.run", mock_run),
            patch("backend.review_agent.assess_chart", mock_assess),
            patch("agents.models.openai_provider.OpenAIProvider.get_model", lambda self, name: FakeModel()),
        ):
            state = self.manager.create(self.scan_id, SessionOptions(
                interval_seconds=0.01, maximum_cycles=2, call_limit=20), launch=False)
            with self.assertRaises(ValueError):
                self.manager.create(self.scan_id, SessionOptions(), launch=False)
            await self.manager.execute(state["id"])
            result = self.manager.get(state["id"])
            self.assertEqual((result["status"], result["cycles_completed"], result["calls_started"]),
                             ("complete", 2, 16))
            self.assertEqual(len(result["assessments"]), 4)
            rows = self.manager.activity(state["id"])
            self.assertEqual(len([row for row in rows if row["kind"] == "duplicate"]), 4)
            self.assertEqual([row["kind"] for row in rows if row["kind"] in {"cycle_started","cycle_finished"}],
                             ["cycle_started","cycle_finished","cycle_started","cycle_finished"])
            self.assertEqual(len([row for row in rows if row["kind"] == "call_started" and row["data"]["role"] == "decision_api"]), 4)
            limited = self.manager.create(self.scan_id, SessionOptions(
                interval_seconds=0.01, maximum_cycles=5, call_limit=4), launch=False)
            await self.manager.execute(limited["id"])
            result = self.manager.get(limited["id"])
            self.assertEqual(result["calls_started"], 4)
            self.assertEqual(result["cycles_started"], 1)
            self.assertEqual(result["status"], "limit_reached")
            # The fourth allowed request was the Decision API. Preserve that assessment
            # even though a fifth model request for narration is blocked.
            self.assertEqual(len(result["assessments"]), 1)

    async def test_stop_slow_response_duplicate_and_failure(self):
        state = self.manager.create(self.scan_id, SessionOptions(), launch=False)
        session_id = state["id"]
        control = CycleControl(self.manager, session_id, 1, None, time.monotonic() + 90,
                               capture_id=self.capture_id)
        result = {"tool":"request_chart_assessment", "result":{
            "ok":True, "decision":{"action":"wait"}, "chart_time":1794502860}}
        self.assertTrue(control.deliver(result, self.capture_id))
        self.assertFalse(control.deliver(result, self.capture_id))
        async def fail():
            raise ValueError("Mock provider failure")
        with self.assertRaises(ValueError):
            await control.call("scanner_model", fail)
        started, release = asyncio.Event(), asyncio.Event()
        async def slow():
            started.set()
            await release.wait()
            return {"action":"buy", "explanation":"Late mock response"}
        task = asyncio.create_task(control.decision(slow))
        await started.wait()
        self.manager.stop(session_id)
        release.set()
        with self.assertRaises(WorkStopped):
            await task
        with self.assertRaises(WorkStopped):
            await control.call("decision_api", slow)
        result = self.manager.get(session_id)
        self.assertEqual(result["calls_started"], 2)
        self.assertEqual(len(result["assessments"]), 1)
        self.assertEqual(result["assessments"][0]["result"]["decision"]["action"], "wait")
        kinds = [row["kind"] for row in self.manager.activity(session_id)]
        self.assertIn("failed", kinds)
        self.assertIn("late", kinds)
        self.assertIn("duplicate", kinds)

    async def test_real_sdk_model_boundary(self):
        class SDKModel(FakeModel):
            async def get_response(self, *args, **kwargs):
                return ModelResponse(
                    output=[ResponseOutputMessage(id="mock-message", type="message",
                            role="assistant", status="completed",
                            content=[ResponseOutputText(type="output_text", text="Mock SDK response", annotations=[])])],
                    usage=Usage(requests=1, input_tokens=1, output_tokens=1, total_tokens=2),
                    response_id="mock-response",
                )

        class Provider(ModelProvider):
            def get_model(self, name):
                return SDKModel()

        state = self.manager.create(self.scan_id, SessionOptions(), launch=False)
        control = CycleControl(self.manager, state["id"], 1, None, time.monotonic() + 90)
        result = await Runner.run(Agent(name="SDK counter test", model="mock"), "Return the fixture",
                                  run_config=RunConfig(tracing_disabled=True,
                                    model_provider=CountedProvider(Provider(), control, "scanner_model", None)))
        self.assertEqual(result.final_output, "Mock SDK response")
        self.assertEqual(self.manager.state(state["id"])["calls_started"], 1)

    async def test_stop_wakes_interval_without_starting_another_cycle(self):
        with (
            patch.dict('os.environ', {'OPENAI_API_KEY': 'test-only'}),
            patch('backend.scan_agents.Runner.run', mock_run),
            patch('backend.review_agent.assess_chart', mock_assess),
            patch('agents.models.openai_provider.OpenAIProvider.get_model', lambda self, name: FakeModel()),
        ):
            state = self.manager.create(self.scan_id, SessionOptions(interval_seconds=60, maximum_cycles=5))
            task = self.manager.tasks[state['id']]
            async def waiting():
                while self.manager.state(state['id'])['status'] != 'waiting':
                    await asyncio.sleep(0.01)
            await asyncio.wait_for(waiting(), timeout=5)
            count = self.manager.state(state['id'])['calls_started']
            self.manager.stop(state['id'])
            await asyncio.wait_for(task, timeout=1)
            final = self.manager.state(state['id'])
            self.assertEqual(final['status'], 'stopped')
            self.assertEqual(final['cycles_started'], 1)
            self.assertEqual(final['calls_started'], count)


if __name__ == "__main__":
    unittest.main()
