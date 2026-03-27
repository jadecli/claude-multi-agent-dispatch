"""Slack bridge — routes Slack @Claude mentions through the dispatch router."""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any
from .classifier import classify_dispatch, ClassificationResult
from .plugin_registry import PluginRegistry
from .router import route, format_dry_run


@dataclass
class SlackDispatchResult:
    classification: ClassificationResult
    response_text: str = ""
    plugin_names: list[str] = field(default_factory=list)
    execution_mode: str = ""


async def handle_slack_dispatch(
    message: str,
    thread_context: list[str] | None = None,
    registry: PluginRegistry | None = None,
    dry_run: bool = False,
) -> SlackDispatchResult:
    context_parts = list(thread_context or []) + [message]
    full_context = "\n---\n".join(context_parts)
    reg = registry or PluginRegistry()
    classification = await classify_dispatch(full_context, registry=reg)
    route_result = route(classification, dry_run=dry_run)
    response = format_dry_run(route_result) if dry_run else (
        f"Routing to {classification.mode}/{classification.domain}: "
        + ", ".join(p.name for p in classification.plugins)
    )
    return SlackDispatchResult(
        classification=classification, response_text=response,
        plugin_names=route_result.plugin_names, execution_mode=route_result.execution_mode,
    )


async def slack_dispatch_hook(
    input_data: dict[str, Any], tool_use_id: str | None, context: dict[str, Any],
) -> dict[str, Any]:
    prompt = input_data.get("prompt", "")
    if not prompt:
        return {}
    reg = PluginRegistry()
    classification = await classify_dispatch(prompt, registry=reg)
    if not classification.plugins:
        return {}
    plugin_info = ", ".join(f"{p.name} ({p.mode}/{'/'.join(p.domains[:2])})" for p in classification.plugins)
    return {
        "hookSpecificOutput": {
            "hookEventName": "UserPromptSubmit",
            "additionalContext": f"[Dispatch Router] Matched: {plugin_info}. Mode: {classification.mode}, Domain: {classification.domain}.",
        }
    }


def format_slack_response(result: SlackDispatchResult) -> dict[str, Any]:
    blocks = [{"type": "section", "text": {"type": "mrkdwn", "text": f"*Dispatch Router* → `{result.classification.mode}/{result.classification.domain}`"}}]
    if result.plugin_names:
        plugin_list = "\n".join(f"• `{name}`" for name in result.plugin_names)
        blocks.append({"type": "section", "text": {"type": "mrkdwn", "text": f"*Matched Plugins:*\n{plugin_list}"}})
    return {"blocks": blocks, "text": result.response_text}
