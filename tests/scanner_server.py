"""Mock provider harness; production still uses the installed Agents SDK runner."""
import json
import os
import asyncio
from types import SimpleNamespace

from backend import review_agent
from backend.scan_agents import ScannerSelection
from agents import Runner, RunConfig
from agents.tool_context import ToolContext
from agents.models.interface import Model
from agents.models.openai_provider import OpenAIProvider
import uvicorn


async def invoke(tool, context, arguments):
    return json.loads(await tool.on_invoke_tool(ToolContext(
        context=context, tool_name=tool.name, tool_call_id=tool.name,
        tool_arguments=arguments, run_config=RunConfig(tracing_disabled=True)), arguments))


async def mock_run(agent, input, context, **kwargs):
    provider = kwargs["run_config"].model_provider
    counted = hasattr(provider, "control")
    if counted:
        await provider.get_model(agent.model).get_response()
    if agent.name == "Scanner Agent":
        read = await invoke(agent.tools[0], context, "{}")
        if counted:
            await provider.get_model(agent.model).get_response()
        return SimpleNamespace(final_output=ScannerSelection(candidates=[
            {"ticker": row["ticker"], "capture_id": row["capture_id"],
             "observation": f"Mock scanner: completed closes increased {row['increase_percent']:.4f}%."}
            for row in read["ranked_eligible"][:read["limit"]]
        ]))
    for tool in agent.tools:
        if not tool.is_enabled(SimpleNamespace(context=context), agent):
            raise ValueError("Test observed an incorrect tool order.")
        await invoke(tool, context, '{"topic":"all"}' if tool.name == "read_workstation_rules" else "{}")
        if tool.name == "request_chart_assessment" and os.environ.get("TEST_DUPLICATE_DELIVERY") == "1":
            await context.on_tool_result(context.tool_results[-1])
    if counted:
        await provider.get_model(agent.model).get_response()
    return SimpleNamespace(final_output="Mock Decision Agent: WAIT remains a valid outcome for a selected chart. This is a provider test fixture.")


async def mock_assess(snapshot, call_control=None):
    async def result():
        return {"action": "wait", "probabilities": {"buy": 0.1, "sell": 0.05, "hold": 0.05, "wait": 0.8},
            "explanation": "Mock provider: two bars leave the long SMA in warm-up.",
            "limitations": ["SYNTHETIC TEST DATA; no real provider call."]}
    return await call_control.decision(result) if call_control else await result()


class FakeModel(Model):
    async def get_response(self, *args, **kwargs):
        await asyncio.sleep(float(os.environ.get("TEST_RESPONSE_DELAY", "0")))
        return SimpleNamespace(response_id="mock-provider-response", output=[])

    async def stream_response(self, *args, **kwargs):
        raise RuntimeError("Test uses non-streaming requests")
        yield


if __name__ == "__main__":
    os.environ["OPENAI_API_KEY"] = "test-only-no-provider-calls"
    os.environ["MARKET_OFFLINE"] = "1"
    os.environ["MARKET_DB"] = "data/scan-test.sqlite3"
    os.environ["MARKET_SYNTHETIC"] = "1"
    os.environ["MARKET_DATA_LABEL"] = "SYNTHETIC TEST DATA - scanner agents"
    Runner.run = mock_run
    OpenAIProvider.get_model = lambda self, name: FakeModel()
    review_agent.assess_chart = mock_assess
    uvicorn.run("app:app", host="127.0.0.1", port=18774)
