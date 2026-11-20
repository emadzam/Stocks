import base64
import json
import struct
import unittest
import zlib
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from backend.chart_review import ChartDecision, ChartSnapshot, DecisionProbabilities, assess_chart, lookup_rules
from backend.review_agent import ReviewContext, build_agent, review_snapshot
from agents import RunConfig
from agents.tool_context import ToolContext


def png_url():
    def chunk(kind, value):
        return struct.pack(">I", len(value)) + kind + value + struct.pack(">I", zlib.crc32(kind + value))
    content = (b"\x89PNG\r\n\x1a\n" +
               chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0)) +
               chunk(b"IDAT", zlib.compress(b"\x00\x00\x00\x00")) + chunk(b"IEND", b""))
    return "data:image/png;base64," + base64.b64encode(content).decode()


def snapshot():
    return ChartSnapshot(
        image=png_url(), captured_at="2026-11-19T15:00:00Z",
        source="sample", symbol="AAPL", minutes=1, short=2, long=3,
        candles=[{"time": 1795093200, "open": 100, "high": 103, "low": 99,
                  "close": 102, "volume": 1200, "complete": True}],
    )


def tool_context(context, name, arguments):
    return ToolContext(context=context, tool_name=name, tool_call_id="test-call",
                       tool_arguments=arguments, run_config=RunConfig(tracing_disabled=True))


class ReviewTests(unittest.IsolatedAsyncioTestCase):
    async def test_tools_reuse_bound_functions_and_return_results(self):
        bound = snapshot()
        context = ReviewContext(bound)
        tools = build_agent().tools
        self.assertEqual([tool.name for tool in tools],
                         ["read_workstation_rules", "request_chart_assessment"])
        for tool in tools:
            self.assertTrue(tool.description)
            self.assertFalse(tool.params_json_schema["additionalProperties"])
        self.assertEqual(tools[1].params_json_schema["properties"], {})
        topic_schema = tools[0].params_json_schema["properties"]["topic"]
        self.assertEqual(topic_schema["enum"], ["all", "sma", "execution", "data", "assessment"])
        rules = json.loads(await tools[0].on_invoke_tool(
            tool_context(context, tools[0].name, '{"topic":"sma"}'), '{"topic":"sma"}'))
        self.assertEqual(rules["rules"], lookup_rules("sma"))
        result = {"action": "hold", "explanation": "Insufficient completed history", "limitations": ["Warm-up"]}
        with patch("backend.review_agent.assess_chart", new=AsyncMock(return_value=result)) as function:
            wrapper = tool_context(context, tools[1].name, "{}")
            returned = json.loads(await tools[1].on_invoke_tool(wrapper, "{}"))
            self.assertEqual(returned["decision"], result)
            function.assert_awaited_once_with(bound)
            await tools[1].on_invoke_tool(wrapper, "{}")
            function.assert_awaited_once()
        self.assertEqual(returned["snapshot_id"], context.snapshot_id)
        self.assertEqual(len(context.tool_results), 3)

    async def test_tool_errors_and_missing_key(self):
        context = ReviewContext(snapshot())
        with patch("backend.review_agent.assess_chart", new=AsyncMock(side_effect=ValueError("Bad model response"))):
            result = json.loads(await build_agent().tools[1].on_invoke_tool(
                tool_context(context, "request_chart_assessment", "{}"), "{}"))
        self.assertFalse(result["ok"])
        self.assertEqual(result["error"], {"type": "ValueError", "message": "Bad model response"})
        with patch.dict("os.environ", {"OPENAI_API_KEY": ""}):
            response = await review_snapshot(snapshot())
        self.assertFalse(response["ok"])
        self.assertIn("not configured", response["error"]["message"])

    async def test_decision_binds_image_and_data(self):
        bound = snapshot()
        client = SimpleNamespace(responses=SimpleNamespace(parse=AsyncMock(
            return_value=SimpleNamespace(output_parsed=ChartDecision(
                action="hold", explanation="Warm-up", limitations=["Synthetic data"])))))
        result = await assess_chart(bound, client=client)
        self.assertEqual(result["action"], "hold")
        request = client.responses.parse.call_args.kwargs
        payload = request["input"][1]["content"]
        self.assertEqual(payload[1]["image_url"], bound.image)
        self.assertEqual(json.loads(payload[0]["text"])["candles"][0]["close"], 102)
        client.responses.parse.return_value = SimpleNamespace(output_parsed=None)
        with self.assertRaisesRegex(ValueError, "no valid structured"):
            await assess_chart(bound, client=client)

    async def test_snapshot_validation(self):
        with self.assertRaises(ValueError):
            DecisionProbabilities(buy=0.8, sell=0.8, hold=0.2)
        values = snapshot().model_dump()
        values["image"] = "data:image/png;base64,broken"
        with self.assertRaises(ValueError):
            ChartSnapshot(**values)
        values = snapshot().model_dump()
        values["candles"] = [values["candles"][0], values["candles"][0]]
        with self.assertRaises(ValueError):
            ChartSnapshot(**values)


if __name__ == "__main__":
    unittest.main()
