"""SDK executor — executes dispatch routes via claude_agent_sdk."""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any
from .router import RouteResult


@dataclass
class ExecutionResult:
    route: RouteResult
    output: str = ""
    success: bool = False
    error: str = ""
    cost_usd: float = 0.0
    duration_ms: int = 0


async def execute_codegen(route: RouteResult) -> ExecutionResult:
    result = ExecutionResult(route=route)
    try:
        from claude_agent_sdk import query, ClaudeAgentOptions, AssistantMessage, TextBlock, ResultMessage
        options = ClaudeAgentOptions(
            system_prompt={"type": "preset", "preset": "claude_code"},
            permission_mode="acceptEdits",
            setting_sources=["project"],
            allowed_tools=["Read", "Write", "Edit", "Bash", "Grep", "Glob"],
        )
        parts: list[str] = []
        async for message in query(prompt=route.agent_prompt, options=options):
            if isinstance(message, AssistantMessage):
                for block in message.content:
                    if isinstance(block, TextBlock):
                        parts.append(block.text)
            elif isinstance(message, ResultMessage):
                result.cost_usd = message.total_cost_usd or 0.0
                result.duration_ms = message.duration_ms
                result.success = not message.is_error
        result.output = "\n".join(parts)
    except ImportError:
        result.error = "claude_agent_sdk not installed. Run: pip install claude-agent-sdk"
    except Exception as e:
        result.error = str(e)
    return result


async def execute_cowork(route: RouteResult) -> ExecutionResult:
    result = ExecutionResult(route=route)
    try:
        from claude_agent_sdk import ClaudeSDKClient, ClaudeAgentOptions, AssistantMessage, TextBlock, ResultMessage
        options = ClaudeAgentOptions(
            system_prompt={"type": "preset", "preset": "claude_code"},
            permission_mode="default",
            setting_sources=["project"],
        )
        parts: list[str] = []
        async with ClaudeSDKClient(options) as client:
            await client.query(route.agent_prompt)
            async for message in client.receive_response():
                if isinstance(message, AssistantMessage):
                    for block in message.content:
                        if isinstance(block, TextBlock):
                            parts.append(block.text)
                elif isinstance(message, ResultMessage):
                    result.cost_usd = message.total_cost_usd or 0.0
                    result.duration_ms = message.duration_ms
                    result.success = not message.is_error
        result.output = "\n".join(parts)
    except ImportError:
        result.error = "claude_agent_sdk not installed. Run: pip install claude-agent-sdk"
    except Exception as e:
        result.error = str(e)
    return result


async def execute_dispatch(route: RouteResult) -> ExecutionResult:
    if route.execution_mode == "dry_run":
        from .router import format_dry_run
        return ExecutionResult(route=route, output=format_dry_run(route), success=True)
    elif route.execution_mode == "codegen_oneshot":
        return await execute_codegen(route)
    elif route.execution_mode == "cowork_session":
        return await execute_cowork(route)
    return ExecutionResult(route=route, error=f"Unknown mode: {route.execution_mode}")
