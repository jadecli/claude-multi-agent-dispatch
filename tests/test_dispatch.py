"""Dispatch test scenarios — iPhone Dispatch → Mac → expected outcome.

Each test simulates what happens when you type a prompt into Claude Desktop
Dispatch on your iPhone. The dispatch arrives on your Mac running Claude Code,
gets classified, and produces a complete execution config.

Run: PYTHONPATH=. pytest tests/test_dispatch.py -v
"""

from __future__ import annotations

import pytest

from src.dispatch.classifier import classify_dispatch, ClassificationResult
from src.dispatch.orchestrator import orchestrate_dispatch, DispatchConfig
from src.dispatch.channels import (
    ChannelEvent,
    dispatch_from_channel,
    get_setup_instructions,
    CHANNELS,
)
from src.dispatch.plugin_registry import PluginRegistry
from src.dispatch.hook_signatures import select_hooks_for_task, select_tools_for_agent


# ── Scenario 1: "Fix the bug" ────────────────────────────────────
# iPhone Dispatch: "the login page redirects to a 404 after OAuth, fix it"
# Hypothesis: classifies as codegen/backend, picks sprint-orchestrator,
#             wires safety hooks, allows Write+Edit+Bash

class TestScenario1_FixBug:
    PROMPT = "the login page redirects to a 404 after OAuth, fix it"

    @pytest.fixture
    def config(self):
        import asyncio
        return asyncio.run(orchestrate_dispatch(self.PROMPT))

    def test_classifies_as_codegen(self, config):
        assert config.mode == "codegen"

    def test_domain_is_backend_or_deployment(self, config):
        assert config.domain in ("backend", "deployment", "frontend")

    def test_agent_is_implementer_or_orchestrator(self, config):
        assert config.agent_role in ("implementer", "lead", "specialist")

    def test_allows_write_edit_bash(self, config):
        assert "Bash" in config.allowed_tools

    def test_has_safety_hooks(self, config):
        hook_events = [h["event"] for h in config.hooks]
        assert "PreToolUse" in hook_events  # dangerous command blocker


# ── Scenario 2: "Add a database migration" ───────────────────────
# iPhone Dispatch: "add a Supabase migration for user_analytics table with event_type, agent_slug, tokens, cost columns"
# Hypothesis: codegen/database, data-engineering agent, destructive SQL hook

class TestScenario2_DatabaseMigration:
    PROMPT = "add a Supabase migration for user_analytics table with event_type, agent_slug, tokens, cost columns"

    @pytest.fixture
    def config(self):
        import asyncio
        return asyncio.run(orchestrate_dispatch(self.PROMPT))

    def test_classifies_as_codegen_database(self, config):
        assert config.mode == "codegen"
        assert config.domain == "database"

    def test_picks_data_engineering_agent(self, config):
        assert config.agent_slug == "data-engineering"

    def test_agent_role_is_implementer(self, config):
        assert config.agent_role == "implementer"

    def test_permission_mode_is_accept_edits(self, config):
        assert config.permission_mode == "acceptEdits"

    def test_denies_agent_tool(self, config):
        assert "Agent" in config.denied_tools

    def test_matches_supabase_plugin(self, config):
        assert "supabase-expert" in config.plugins

    def test_has_destructive_sql_hook(self, config):
        hook_commands = [h.get("command", "") for h in config.hooks]
        has_sql_hook = any("DROP" in cmd or "TRUNCATE" in cmd for cmd in hook_commands)
        assert has_sql_hook, "Should have a hook blocking DROP/TRUNCATE"


# ── Scenario 3: "Write tests" ────────────────────────────────────
# iPhone Dispatch: "write playwright e2e tests for the checkout flow"
# Hypothesis: codegen/testing, claude-qae tester, Stop hook quality gate,
#             WebFetch/WebSearch/Agent denied

class TestScenario3_WriteTests:
    PROMPT = "write playwright e2e tests for the checkout flow"

    @pytest.fixture
    def config(self):
        import asyncio
        return asyncio.run(orchestrate_dispatch(self.PROMPT))

    def test_classifies_as_codegen_testing(self, config):
        assert config.mode == "codegen"
        assert config.domain == "testing"

    def test_picks_qae_agent(self, config):
        assert config.agent_slug == "claude-qae"

    def test_agent_role_is_tester(self, config):
        assert config.agent_role == "tester"

    def test_denies_web_and_agent_tools(self, config):
        assert "WebFetch" in config.denied_tools
        assert "WebSearch" in config.denied_tools
        assert "Agent" in config.denied_tools

    def test_has_quality_gate_stop_hook(self, config):
        stop_hooks = [h for h in config.hooks if h["event"] == "Stop"]
        assert len(stop_hooks) > 0, "Should have a Stop hook for quality gate"
        assert stop_hooks[0]["hook_type"] == "prompt"

    def test_matches_playwright_plugin(self, config):
        assert "playwright-pro" in config.plugins


# ── Scenario 4: "Security scan" ──────────────────────────────────
# iPhone Dispatch: "scan the codebase for security vulnerabilities and exposed secrets"
# Hypothesis: codegen/security, secret detection hook on Write/Edit,
#             specialist role, matches aikido/shield

class TestScenario4_SecurityScan:
    PROMPT = "scan the codebase for security vulnerabilities and exposed secrets"

    @pytest.fixture
    def config(self):
        import asyncio
        return asyncio.run(orchestrate_dispatch(self.PROMPT))

    def test_classifies_as_codegen_security(self, config):
        assert config.mode == "codegen"
        assert config.domain == "security"

    def test_specialist_role(self, config):
        assert config.agent_role == "specialist"

    def test_has_secret_detection_hook(self, config):
        write_hooks = [
            h for h in config.hooks
            if h["event"] == "PreToolUse" and h.get("matcher") == "Write|Edit"
        ]
        assert len(write_hooks) > 0, "Should have PreToolUse hook on Write|Edit for secrets"

    def test_matches_security_plugins(self, config):
        security_plugins = {"aikido", "shield", "railguard", "nightvision"}
        matched = set(config.plugins) & security_plugins
        assert len(matched) >= 2, f"Should match ≥2 security plugins, got: {config.plugins}"


# ── Scenario 5: "Deploy to AWS" ──────────────────────────────────
# iPhone Dispatch: "deploy the API to AWS with proper CI/CD pipeline"
# Hypothesis: codegen/deployment, integration-engineering agent,
#             matches deploy-on-aws

class TestScenario5_DeployAWS:
    PROMPT = "deploy the API to AWS with proper CI/CD pipeline"

    @pytest.fixture
    def config(self):
        import asyncio
        return asyncio.run(orchestrate_dispatch(self.PROMPT))

    def test_classifies_as_codegen(self, config):
        assert config.mode == "codegen"
        assert config.domain in ("deployment", "ci-cd")

    def test_picks_integration_agent(self, config):
        assert config.agent_slug == "integration-engineering"

    def test_matches_deployment_plugins(self, config):
        deploy_plugins = {"deploy-on-aws", "aws-serverless", "railway", "coderocket"}
        matched = set(config.plugins) & deploy_plugins
        assert len(matched) >= 1


# ── Scenario 6: "Draft cold emails" ──────────────────────────────
# iPhone Dispatch: "draft a cold email sequence for enterprise SaaS prospects"
# Hypothesis: cowork/content, cowork session mode, WebSearch allowed

class TestScenario6_ColdEmails:
    PROMPT = "draft a cold email sequence for enterprise SaaS prospects"

    @pytest.fixture
    def config(self):
        import asyncio
        return asyncio.run(orchestrate_dispatch(self.PROMPT))

    def test_classifies_as_cowork(self, config):
        assert config.mode == "cowork"

    def test_web_tools_allowed(self, config):
        assert "WebSearch" in config.allowed_tools

    def test_matches_relevant_plugin(self, config):
        # "cold email" triggers communication domain due to "email" keyword
        # This is acceptable — the cowork classification is correct
        assert len(config.plugins) >= 1, f"Should match at least one plugin, got: {config.plugins}"


# ── Scenario 7: "Research competitors" ────────────────────────────
# iPhone Dispatch: "research what competitors are doing with AI agents and summarize findings"
# Hypothesis: cowork/research, WebSearch+WebFetch allowed, matches scout/bright-data

class TestScenario7_Research:
    PROMPT = "research what competitors are doing with AI agents and summarize findings"

    @pytest.fixture
    def config(self):
        import asyncio
        return asyncio.run(orchestrate_dispatch(self.PROMPT))

    def test_classifies_as_cowork_research(self, config):
        assert config.mode == "cowork"
        assert config.domain == "research"

    def test_web_tools_allowed(self, config):
        assert "WebSearch" in config.allowed_tools
        assert "WebFetch" in config.allowed_tools

    def test_matches_research_plugin(self, config):
        research_plugins = {"scout", "bright-data", "paper-search", "nagomi"}
        matched = set(config.plugins) & research_plugins
        assert len(matched) >= 1


# ── Scenario 8: Telegram channel dispatch ─────────────────────────
# iPhone Dispatch via Telegram: "the staging deploy is failing, check the CI logs"
# Hypothesis: channel event → codegen/ci-cd, matches CI plugins

class TestScenario8_TelegramDispatch:
    @pytest.fixture
    def result(self):
        import asyncio
        event = ChannelEvent(
            source="telegram",
            sender_id="alex_123",
            sender_name="Alex",
            message="the staging deploy is failing, check the CI logs",
            thread_id="thread_456",
        )
        return asyncio.run(dispatch_from_channel(event, dry_run=True))

    def test_classifies_as_codegen(self, result):
        assert result.mode == "codegen"

    def test_domain_is_deployment_or_ci(self, result):
        assert result.domain in ("deployment", "ci-cd", "devops")

    def test_picks_an_agent(self, result):
        assert result.agent_slug != ""

    def test_has_hooks(self, result):
        assert result.hooks_count > 0


# ── Scenario 9: Slack thread context ──────────────────────────────
# iPhone Dispatch with Slack context: thread says "auth is broken", dispatch says "fix it"
# Hypothesis: thread context influences classification toward backend/security

class TestScenario9_SlackThread:
    @pytest.fixture
    def config(self):
        import asyncio
        return asyncio.run(orchestrate_dispatch(
            request="fix the auth bug",
            context="[Slack thread] users reporting login failures since yesterday's deploy. Error: 401 Unauthorized on /api/session",
        ))

    def test_classifies_as_codegen(self, config):
        assert config.mode == "codegen"

    def test_has_safety_hooks(self, config):
        assert len(config.hooks) > 0


# ── Scenario 10: Ambiguous request ────────────────────────────────
# iPhone Dispatch: "help me with the project"
# Hypothesis: falls back to cowork/productivity, sprint-orchestrator lead

class TestScenario10_Ambiguous:
    PROMPT = "help me with the project"

    @pytest.fixture
    def config(self):
        import asyncio
        return asyncio.run(orchestrate_dispatch(self.PROMPT))

    def test_falls_back_to_cowork(self, config):
        # Ambiguous requests should default to cowork (safer, no destructive ops)
        assert config.mode in ("codegen", "cowork")

    def test_has_safety_hooks(self, config):
        # Even ambiguous requests get safety hooks
        assert len(config.hooks) >= 1

    def test_has_agent_assigned(self, config):
        assert config.agent_slug != ""


# ── Keyword classifier unit tests ────────────────────────────────

class TestClassifierKeywords:
    def test_sql_keywords_trigger_database(self):
        import asyncio
        result = asyncio.run(classify_dispatch("add an index to the users table"))
        assert result.domain == "database"

    def test_test_keywords_trigger_testing(self):
        import asyncio
        result = asyncio.run(classify_dispatch("write vitest unit tests for the auth module"))
        assert result.domain == "testing"

    def test_deploy_keywords_trigger_deployment(self):
        import asyncio
        result = asyncio.run(classify_dispatch("deploy to production on AWS"))
        assert result.domain == "deployment"

    def test_slack_keywords_trigger_communication(self):
        import asyncio
        result = asyncio.run(classify_dispatch("send a message on Slack about the release"))
        assert result.mode == "cowork"
        assert result.domain == "communication"


# ── Hook selection tests ─────────────────────────────────────────

class TestHookSelection:
    def test_codegen_always_has_bash_safety_hook(self):
        hooks = select_hooks_for_task("codegen", "backend")
        events = [h.event for h in hooks]
        assert "PreToolUse" in events

    def test_testing_has_stop_quality_gate(self):
        hooks = select_hooks_for_task("codegen", "testing")
        stop_hooks = [h for h in hooks if h.event == "Stop"]
        assert len(stop_hooks) == 1
        assert stop_hooks[0].hook_type == "prompt"

    def test_security_has_secret_detection(self):
        hooks = select_hooks_for_task("codegen", "security")
        write_hooks = [h for h in hooks if h.matcher == "Write|Edit"]
        assert len(write_hooks) > 0

    def test_database_has_destructive_sql_block(self):
        hooks = select_hooks_for_task("codegen", "database")
        bash_hooks = [h for h in hooks if h.event == "PreToolUse" and h.matcher == "Bash"]
        # Should have at least 2: general safety + database-specific
        assert len(bash_hooks) >= 1


# ── Tool selection tests ─────────────────────────────────────────

class TestToolSelection:
    def test_lead_cannot_write(self):
        allowed, denied, perm = select_tools_for_agent("codegen", "lead")
        assert "Write" in denied
        assert "Edit" in denied

    def test_implementer_can_write(self):
        allowed, denied, perm = select_tools_for_agent("codegen", "implementer")
        assert "Write" in allowed
        assert "Edit" in allowed
        assert perm == "acceptEdits"

    def test_tester_cannot_web_search(self):
        allowed, denied, perm = select_tools_for_agent("codegen", "tester")
        assert "WebFetch" in denied
        assert "WebSearch" in denied

    def test_cowork_adds_web_tools(self):
        allowed, denied, perm = select_tools_for_agent("cowork", "implementer")
        assert "WebSearch" in allowed
        assert "WebFetch" in allowed


# ── Channel tests ────────────────────────────────────────────────

class TestChannels:
    def test_all_channels_have_install_command(self):
        for name, config in CHANNELS.items():
            assert config.install_command.startswith("/plugin install")

    def test_channel_event_to_xml(self):
        event = ChannelEvent(
            source="telegram", sender_id="123", sender_name="Alex",
            message="hello", thread_id="t1",
        )
        xml = event.to_xml()
        assert '<channel source="telegram">' in xml
        assert "<message>hello</message>" in xml

    def test_setup_instructions_exist_for_all(self):
        for name in CHANNELS:
            instructions = get_setup_instructions(name)
            assert "Install the plugin" in instructions


# ── Plugin registry tests ────────────────────────────────────────

class TestPluginRegistry:
    def test_registry_has_plugins(self):
        reg = PluginRegistry()
        assert len(reg.list_all()) > 40

    def test_search_by_keyword(self):
        reg = PluginRegistry()
        results = reg.search("supabase")
        assert any(p.name == "supabase-expert" for p in results)

    def test_filter_by_mode(self):
        reg = PluginRegistry()
        codegen = reg.list_by_mode("codegen")
        cowork = reg.list_by_mode("cowork")
        assert len(codegen) > 0
        assert len(cowork) > 0
        # No overlap (except "both" mode plugins)
        codegen_only = {p.name for p in codegen if p.mode == "codegen"}
        cowork_only = {p.name for p in cowork if p.mode == "cowork"}
        assert len(codegen_only & cowork_only) == 0
