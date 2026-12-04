"""Browser-test server with mock model transport; never contacts OpenAI."""
import json
import os
import asyncio
from unittest.mock import patch
from types import SimpleNamespace

from backend import review_agent
from backend.market import Market
from agents import RunConfig
from agents.tool_context import ToolContext
import uvicorn


async def fake_assessment(snapshot):
    earlier = snapshot.candles[-1].close < 202
    return {
        "action": "buy" if earlier else "hold",
        "probabilities": {"buy": 0.7, "sell": 0.1, "hold": 0.2} if earlier else
                         {"buy": 0.2, "sell": 0.1, "hold": 0.7},
        "explanation": "Mock provider result for conversation verification.",
        "limitations": ["Synthetic fixture; no real provider call."],
    }


async def fake_run(agent, input, context, **kwargs):
    prompt = json.loads(input)
    if 'slow' in prompt['question'].lower():
        await asyncio.sleep(1)
    output = []
    for tool in agent.tools:
        if tool.name == "request_chart_assessment" and "decision" not in prompt["question"].lower():
            continue
        arguments = '{"topic":"all"}' if tool.name == "read_workstation_rules" else "{}"
        tool_context = ToolContext(context=context, tool_name=tool.name, tool_call_id=tool.name,
                                   tool_arguments=arguments, run_config=RunConfig(tracing_disabled=True))
        if tool.name == 'request_chart_assessment' and 'failure' in prompt['question'].lower():
            async def fail(*args,**kwargs):
                raise RuntimeError('Mock provider unavailable for failure check.')
            with patch('backend.review_agent.assess_chart',new=fail):
                result = json.loads(await tool.on_invoke_tool(tool_context, arguments))
        else:
            result = json.loads(await tool.on_invoke_tool(tool_context, arguments))
        if tool.name == "read_workstation_rules":
            output.append("Mock provider: " + result["rules"]["execution"])
        else:
            output.append("Mock provider: " + json.dumps(result))
            previous = prompt["previous_assessment"]
            output.append("Earlier: " + json.dumps(previous) if previous else "No earlier assessment.")
    return SimpleNamespace(final_output="\n".join(output))


if __name__ == "__main__":
    os.environ["OPENAI_API_KEY"] = "test-only-no-provider-calls"
    os.environ["MARKET_OFFLINE"] = "1"
    os.environ["MARKET_DB"] = "data/chat-test.sqlite3"
    market = Market(os.environ["MARKET_DB"])
    for timestamp, close in [(1794502805000, 201), (1794502865000, 202)]:
        market.record({"id": "AAPL", "time": timestamp, "price": close, "last_size": 1},
                      received_ms=timestamp + 1000)
    market.db.close()
    review_agent.assess_chart = fake_assessment
    review_agent.Runner.run = fake_run
    uvicorn.run("app:app", host="127.0.0.1", port=18771)
