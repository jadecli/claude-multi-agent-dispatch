"""Full dispatch orchestrator — classify + select hooks + select tools + recommend plugins.

Combines all dispatch subsystems into a single pipeline that produces
a complete execution config from a user request.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from .classifier import classify_dispatch, ClassificationResult
from .plugin_registry import PluginRegistry
from .router import route, format_dry_run, RouteResult
from .hook_signatures import (
    select_hooks_for_task,
    select_tools_for_agent,
    generate_hooks_json,
    HookConfig,
    HOOK_EVENT_INFO,
    TOOLS_BY_NAME,
)


@dataclass
class DispatchConfig:
    """Complete dispatch configuration — everything needed to execute a task."""
    # Classification
    request: str
    mode: str
    domain: str
    method: str

    # Routing
    plugins: list[str] = field(default_factory=list)
    install_commands: list[str] = field(default_factory=list)

    # Agent config
    agent_slug: str = ""
    agent_role: str = ""
    allowed_tools: list[str] = field(default_factory=list)
    denied_tools: list[str] = field(default_factory=list)
    permission_mode: str = "default"

    # Hooks
    hooks: list[dict] = field(default_factory=list)
    hooks_json: dict = field(default_factory=dict)

    # Execution
    execution_mode: str = "dry_run"
    agent_prompt: str = ""


async def orchestrate_dispatch(
    request: str,
    context: str = "",
    dry_run: bool = True,
    registry: PluginRegistry | None = None,
) -> DispatchConfig:
    """Full dispatch orchestration pipeline.

    1. Classify request → mode + domain
    2. Route to plugins
    3. Select hooks for safety + automation
    4. Select tools for agent
    5. Generate complete execution config
    """
    reg = registry or PluginRegistry()

    # 1. Classify
    full_request = f"{context}\n{request}".strip() if context else request
    classification = await classify_dispatch(full_request, registry=reg)

    # 2. Route to plugins
    route_result = route(classification, dry_run=dry_run)

    # 3. Infer agent role from domain
    agent_role = _infer_agent_role(classification.mode, classification.domain)
    agent_slug = _select_agent_slug(classification.mode, classification.domain)

    # 4. Select hooks
    hooks = select_hooks_for_task(
        mode=classification.mode,
        domain=classification.domain,
        task_description=request,
    )
    hooks_json = generate_hooks_json(hooks)

    # 5. Select tools
    allowed_tools, denied_tools, permission_mode = select_tools_for_agent(
        mode=classification.mode,
        agent_role=agent_role,
    )

    return DispatchConfig(
        request=request,
        mode=classification.mode,
        domain=classification.domain,
        method=classification.method,
        plugins=route_result.plugin_names,
        install_commands=route_result.install_commands,
        agent_slug=agent_slug,
        agent_role=agent_role,
        allowed_tools=allowed_tools,
        denied_tools=denied_tools,
        permission_mode=permission_mode,
        hooks=[_hook_to_dict(h) for h in hooks],
        hooks_json=hooks_json,
        execution_mode=route_result.execution_mode,
        agent_prompt=route_result.agent_prompt,
    )


def format_dispatch_config(config: DispatchConfig) -> str:
    """Format a dispatch config for display."""
    lines = [
        "=" * 60,
        "DISPATCH CONFIGURATION",
        "=" * 60,
        f"Request:    {config.request[:80]}",
        f"Mode:       {config.mode}",
        f"Domain:     {config.domain}",
        f"Method:     {config.method}",
        "",
        f"Agent:      {config.agent_slug} (role: {config.agent_role})",
        f"Permission: {config.permission_mode}",
        "",
        "Allowed Tools:",
        *[f"  - {t}" for t in config.allowed_tools],
        "",
        "Denied Tools:",
        *[f"  - {t}" for t in (config.denied_tools or ["(none)"])],
        "",
        f"Plugins ({len(config.plugins)}):",
        *[f"  - {p}" for p in config.plugins],
        "",
        f"Hooks ({len(config.hooks)}):",
        *[f"  - {h['event']}" + (f" [{h['matcher']}]" if h.get('matcher') else "") + f" ({h['hook_type']})" for h in config.hooks],
        "",
        "Install Commands:",
        *[f"  {cmd}" for cmd in config.install_commands],
        "",
        "Hooks JSON (for settings.json):",
        json.dumps(config.hooks_json, indent=2),
        "=" * 60,
    ]
    return "\n".join(lines)


def _infer_agent_role(mode: str, domain: str) -> str:
    """Infer the agent role from mode and domain."""
    if domain in ("orchestration", "project-management"):
        return "lead"
    if domain in ("testing", "ci", "quality"):
        return "tester"
    if domain in ("architecture", "security", "monitoring", "analytics"):
        return "specialist"
    return "implementer"


def _select_agent_slug(mode: str, domain: str) -> str:
    """Select the best sprint agent for a domain."""
    domain_to_agent = {
        "database": "data-engineering",
        "schema": "data-engineering",
        "migration": "data-engineering",
        "supabase": "data-engineering",
        "data-engineering": "data-engineering",
        "testing": "claude-qae",
        "ci": "claude-qae",
        "ci-cd": "integration-engineering",
        "security": "claude-qae",
        "deployment": "integration-engineering",
        "devops": "integration-engineering",
        "infrastructure": "integration-engineering",
        "monitoring": "software-dev-manager",
        "analytics": "software-dev-manager",
        "telemetry": "software-dev-manager",
        "architecture": "claude-architect",
        "documentation": "claude-architect",
    }
    return domain_to_agent.get(domain, "sprint-orchestrator")


def _hook_to_dict(hook: HookConfig) -> dict:
    """Convert HookConfig to a display dict."""
    d: dict[str, Any] = {"event": hook.event, "hook_type": hook.hook_type}
    if hook.matcher:
        d["matcher"] = hook.matcher
    if hook.command:
        d["command"] = hook.command[:80]
    if hook.prompt:
        d["prompt"] = hook.prompt[:80]
    return d
