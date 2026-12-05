"""M0 smoke: openjiuwen ReActAgent + one tool + DeepSeek.

Run from the repo root with the .venv Python and SCOUT_LLM_API_KEY set.
This script is deliberately small; it proves the runtime before product code.
"""

from __future__ import annotations

import asyncio
import os

from openjiuwen.core.foundation.tool import tool
from openjiuwen.core.runner import Runner
from openjiuwen.core.single_agent import AgentCard, ReActAgent, ReActAgentConfig


@tool(
    name="get_current_time",
    description="Return the current local time for a city.",
    input_params={
        "type": "object",
        "properties": {"city": {"type": "string", "description": "City name"}},
        "required": ["city"],
    },
)
def get_current_time(city: str) -> str:
    return f"2026-12-05T10:00:00+02:00 ({city})"


async def main() -> None:
    api_key = os.environ.get("SCOUT_LLM_API_KEY", "")
    if not api_key:
        raise SystemExit("SCOUT_LLM_API_KEY is required")
    agent = ReActAgent(
        card=AgentCard(
            id="scout-m0",
            name="Scout M0",
            description="A one-tool runtime smoke test.",
        )
    )
    config = (
        ReActAgentConfig()
        .configure_model_client(
            provider="DeepSeek",
            api_key=api_key,
            api_base=os.environ.get("SCOUT_LLM_BASE_URL", "https://api.deepseek.com"),
            model_name=os.environ.get("SCOUT_LLM_MODEL", "deepseek-v4-flash"),
            verify_ssl=True,
        )
        .configure_prompt_template(
            [
                {
                    "role": "system",
                    "content": "You are a tool-using assistant. Use the provided tool when asked. Be concise.",
                }
            ]
        )
        .configure_max_iterations(4)
    )
    agent.configure(config)
    Runner.resource_mgr.add_tool(get_current_time)
    agent.ability_manager.add(get_current_time.card)
    result = await agent.invoke(
        {"query": "What time is it in Tel Aviv? Use the get_current_time tool."}
    )
    print("RESULT:", result)


if __name__ == "__main__":
    asyncio.run(main())
