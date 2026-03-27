#!/usr/bin/env python3
"""CLI entry point for the dispatch router.

Usage:
  python -m sprint_team.dispatch.cli "deploy my app to AWS"
  python -m sprint_team.dispatch.cli --dry-run "scan for security vulnerabilities"
  python -m sprint_team.dispatch.cli --dry-run --slack-context "auth is broken" "fix the login redirect loop"
  python -m sprint_team.dispatch.cli --list-plugins --mode codegen --domain testing
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Dispatch router — autonomous plugin routing for cowork & codegen"
    )
    parser.add_argument("request", nargs="?", help="The dispatch request")
    parser.add_argument("--dry-run", action="store_true", help="Classify and match without executing")
    parser.add_argument("--list-plugins", action="store_true", help="List available plugins")
    parser.add_argument("--mode", choices=["codegen", "cowork"], help="Filter by mode")
    parser.add_argument("--domain", help="Filter by domain")
    parser.add_argument("--slack-context", nargs="*", help="Slack thread context messages")
    parser.add_argument("--full", action="store_true", help="Show full dispatch config (hooks, tools, plugins)")
    parser.add_argument("--json", action="store_true", help="Output as JSON")
    args = parser.parse_args()

    from .plugin_registry import PluginRegistry

    registry = PluginRegistry()

    # List plugins mode
    if args.list_plugins:
        if args.mode:
            plugins = registry.list_by_mode(args.mode)
        elif args.domain:
            plugins = registry.list_by_domain(args.domain)
        else:
            plugins = registry.list_all()

        if args.domain and args.mode:
            plugins = [p for p in plugins if args.domain in p.domains]

        if args.json:
            print(json.dumps([
                {"name": p.name, "mode": p.mode, "domains": p.domains, "description": p.description[:80]}
                for p in plugins
            ], indent=2))
        else:
            print(f"{'Name':<30} {'Mode':<10} {'Domains':<30} Description")
            print("-" * 100)
            for p in plugins:
                domains_str = ", ".join(p.domains[:3])
                print(f"{p.name:<30} {p.mode:<10} {domains_str:<30} {p.description[:40]}")
        sys.exit(0)

    # Dispatch mode
    if not args.request:
        parser.error("Request is required unless using --list-plugins")

    # Handle dispatch modes
    if args.full:
        result = asyncio.run(_dispatch_full(args.request, registry))
    elif args.slack_context:
        result = asyncio.run(_dispatch_slack(args.request, args.slack_context, registry, args.dry_run))
    else:
        result = asyncio.run(_dispatch(args.request, registry, args.dry_run))

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(result["display"])

    sys.exit(0 if result.get("success", True) else 1)


async def _dispatch(request: str, registry, dry_run: bool) -> dict:
    from .classifier import classify_dispatch
    from .router import route, format_dry_run

    classification = await classify_dispatch(request, registry=registry, use_dspy=False)
    route_result = route(classification, dry_run=True)  # always dry_run for now in CLI

    return {
        "request": request,
        "mode": classification.mode,
        "domain": classification.domain,
        "method": classification.method,
        "rationale": classification.rationale,
        "plugins": [p.name for p in classification.plugins],
        "display": format_dry_run(route_result),
        "success": True,
    }


async def _dispatch_slack(
    request: str, thread_context: list[str], registry, dry_run: bool
) -> dict:
    from .slack_bridge import handle_slack_dispatch

    result = await handle_slack_dispatch(
        message=request,
        thread_context=thread_context,
        registry=registry,
        dry_run=True,
    )

    return {
        "request": request,
        "slack_context": thread_context,
        "mode": result.classification.mode,
        "domain": result.classification.domain,
        "plugins": result.plugin_names,
        "display": result.response_text,
        "success": True,
    }


async def _dispatch_full(request: str, registry) -> dict:
    from .orchestrator import orchestrate_dispatch, format_dispatch_config

    config = await orchestrate_dispatch(request, registry=registry, dry_run=True)

    return {
        "request": request,
        "mode": config.mode,
        "domain": config.domain,
        "agent": config.agent_slug,
        "agent_role": config.agent_role,
        "allowed_tools": config.allowed_tools,
        "denied_tools": config.denied_tools,
        "permission_mode": config.permission_mode,
        "plugins": config.plugins,
        "hooks_count": len(config.hooks),
        "hooks_json": config.hooks_json,
        "display": format_dispatch_config(config),
        "success": True,
    }


if __name__ == "__main__":
    main()
