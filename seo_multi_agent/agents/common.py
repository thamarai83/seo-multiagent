"""Shared AutoGen agent construction helpers."""

from collections.abc import Awaitable, Callable, Sequence
from typing import Any

from autogen_agentchat.agents import AssistantAgent
from autogen_core.models import ChatCompletionClient
from autogen_core.tools import BaseTool

AgentTool = BaseTool[Any, Any] | Callable[..., Any] | Callable[..., Awaitable[Any]]


def make_agent(
    *,
    name: str,
    system_message: str,
    model_client: ChatCompletionClient,
    tools: Sequence[AgentTool] | None = None,
    reflect_on_tool_use: bool = False,
) -> AssistantAgent:
    return AssistantAgent(
        name=name,
        model_client=model_client,
        system_message=system_message,
        tools=list(tools) if tools is not None else None,
        reflect_on_tool_use=reflect_on_tool_use,
    )

