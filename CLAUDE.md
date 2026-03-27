# claude-multi-agent-dispatch

Multi-agent dispatch router that classifies user requests and routes them to the right Claude Code plugin, agent, and channel.

## What this does

When you dispatch a task from your iPhone (Claude Desktop Dispatch), this system:
1. **Classifies** the request as codegen or cowork
2. **Selects** the best agent (data-engineering, claude-qae, integration-engineering, etc.)
3. **Wires** safety hooks (block dangerous commands, detect secrets, auto-format)
4. **Chooses** tools to allow/deny based on agent role
5. **Recommends** community plugins to install
6. **Routes** through channels (Telegram, Discord, iMessage, Slack)

## Quick start

```bash
cd ~/repos/claude-multi-agent-dispatch
uv pip install -e ".[dev]"

# Dry-run a dispatch
PYTHONPATH=. python -m src.dispatch.cli --full "add a migration for analytics events"

# List available plugins
PYTHONPATH=. python -m src.dispatch.cli --list-plugins --mode codegen
```

## Project structure

```
src/
  dispatch/
    classifier.py        — codegen/cowork classification
    router.py            — plugin matching + routing
    orchestrator.py      — full pipeline (classify → hooks → tools → plugins)
    hook_signatures.py   — 25 hook events, 30+ tools, DSPy signatures
    channels.py          — channel abstraction (telegram, discord, imessage, slack)
    plugin_registry.py   — 46 curated community plugins
    sdk_executor.py      — claude_agent_sdk execution (query/ClaudeSDKClient)
    slack_bridge.py      — Slack dispatch bridge
    cli.py               — CLI entry point
  crawler/
    ast_analysis.py      — tree-sitter primitive detection (31 patterns, 11 languages)
tests/
  test_dispatch.py       — dispatch test scenarios
.claude/agents/
  dispatch-router.md     — haiku classifier agent
```

## Conventions

- Python 3.12+, async everywhere
- `uv` for package management (no pip)
- `ruff` for linting, `pyright` for types
- Tests mirror source: `src/dispatch/classifier.py` → `tests/test_classifier.py`
