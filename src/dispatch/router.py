"""Dispatch router — routes classified requests to plugin execution."""

from __future__ import annotations
from dataclasses import dataclass
from .classifier import ClassificationResult


@dataclass
class RouteResult:
    classification: ClassificationResult
    execution_mode: str
    plugin_names: list[str]
    install_commands: list[str]
    agent_prompt: str


def build_agent_prompt(classification: ClassificationResult) -> str:
    plugin_descriptions = "\n".join(f"  - {p.name}: {p.description}" for p in classification.plugins)
    return f"""\
<dispatch>
<mode>{classification.mode}</mode>
<domain>{classification.domain}</domain>
<matched_plugins>
{plugin_descriptions}
</matched_plugins>
<user_request>{classification.request}</user_request>
</dispatch>

Execute the user's request using the matched plugins above."""


def route(classification: ClassificationResult, dry_run: bool = False) -> RouteResult:
    plugin_names = [p.name for p in classification.plugins]
    install_commands = [f"claude plugins add claude-community/{name}" for name in plugin_names]
    execution_mode = "dry_run" if dry_run else ("codegen_oneshot" if classification.mode == "codegen" else "cowork_session")
    return RouteResult(
        classification=classification, execution_mode=execution_mode,
        plugin_names=plugin_names, install_commands=install_commands,
        agent_prompt=build_agent_prompt(classification),
    )


def format_dry_run(result: RouteResult) -> str:
    lines = [
        f"Dispatch Classification:",
        f"  Mode:   {result.classification.mode}",
        f"  Domain: {result.classification.domain}",
        f"  Method: {result.classification.method}",
        f"  Reason: {result.classification.rationale}",
        f"",
        f"Matched Plugins ({len(result.plugin_names)}):",
    ]
    for plugin in result.classification.plugins:
        lines.append(f"  - {plugin.name}: {plugin.description[:60]}")
    lines.append("")
    lines.append(f"Execution Mode: {result.execution_mode}")
    lines.append("")
    lines.append("Install Commands:")
    for cmd in result.install_commands:
        lines.append(f"  {cmd}")
    return "\n".join(lines)
