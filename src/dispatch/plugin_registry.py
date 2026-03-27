"""Plugin registry — searchable index of claude-community marketplace plugins."""

from __future__ import annotations
import json
from dataclasses import dataclass, field
from typing import Literal


@dataclass
class PluginEntry:
    name: str
    description: str
    mode: Literal["codegen", "cowork", "both"]
    domains: list[str] = field(default_factory=list)
    homepage: str = ""
    installed: bool = False


CURATED_PLUGINS: list[PluginEntry] = [
    PluginEntry("prisma", "Postgres database management, schema migrations", "codegen", ["database", "schema", "migration"]),
    PluginEntry("mongodb", "MongoDB operations — collections, queries, indexes", "codegen", ["database", "nosql"]),
    PluginEntry("supabase-expert", "Supabase RLS, Auth, Storage, security auditing", "codegen", ["database", "supabase", "auth", "security"]),
    PluginEntry("duckdb-skills", "DuckDB data exploration — CSV, Parquet, JSON, SQL", "codegen", ["database", "data", "analytics"]),
    PluginEntry("cockroachdb", "CockroachDB schema, SQL optimization, distributed DB", "codegen", ["database", "distributed"]),
    PluginEntry("planetscale", "PlanetScale database branches, schema, Insights", "codegen", ["database", "schema"]),
    PluginEntry("playwright-pro", "Playwright E2E testing — generate, migrate, fix", "codegen", ["testing", "e2e", "browser"]),
    PluginEntry("tdd-guard", "TDD enforcement — blocks non-TDD file operations", "codegen", ["testing", "tdd"]),
    PluginEntry("e2e-runner", "JSON-driven E2E browser test runner", "codegen", ["testing", "e2e", "browser"]),
    PluginEntry("test-generator", "Auto-generate test files for new code", "codegen", ["testing", "automation"]),
    PluginEntry("trunk", "Flaky test detection and root cause analysis", "codegen", ["testing", "ci"]),
    PluginEntry("aikido", "SAST, secrets, IaC vulnerability detection", "codegen", ["security", "scanning", "sast"]),
    PluginEntry("shield", "Security orchestrator — pentests, SAST, secrets, deps", "codegen", ["security", "scanning", "pentest"]),
    PluginEntry("railguard", "Context-aware permission control for Claude Code", "codegen", ["security", "permissions"]),
    PluginEntry("nightvision", "DAST and API Discovery for web apps", "codegen", ["security", "dast", "api"]),
    PluginEntry("deploy-on-aws", "Deploy to AWS with architecture recommendations", "codegen", ["deployment", "aws", "infrastructure"]),
    PluginEntry("railway", "Deploy apps, databases on Railway", "codegen", ["deployment", "railway"]),
    PluginEntry("coderocket", "Generate CI/CD workflows from codebase", "codegen", ["ci-cd", "github-actions"]),
    PluginEntry("gh-guard", "Harden CI/CD pipelines — SHA-pinned actions, SLSA", "codegen", ["ci-cd", "security"]),
    PluginEntry("aws-serverless", "AWS serverless application development", "codegen", ["deployment", "aws", "serverless"]),
    PluginEntry("flutter-skills", "Flutter/Dart with Riverpod, Freezed, Flame", "codegen", ["flutter", "dart", "mobile"]),
    PluginEntry("astronomer", "Apache Airflow DAG development and debugging", "codegen", ["data-engineering", "airflow"]),
    PluginEntry("dbt-toolkit", "dbt project management workflows", "codegen", ["data-engineering", "dbt"]),
    PluginEntry("flow", "Project backlog management with kanban board", "cowork", ["productivity", "project-management", "kanban"]),
    PluginEntry("pm", "Project lead — plans, guides, troubleshoots, tracks", "cowork", ["productivity", "project-management"]),
    PluginEntry("mvpify", "MVP scoping — smallest functional loops", "cowork", ["productivity", "planning"]),
    PluginEntry("draft", "Context-Driven Development — specs before code", "cowork", ["productivity", "planning", "specs"]),
    PluginEntry("whatsapp", "WhatsApp Business Cloud API channel", "cowork", ["communication", "whatsapp"]),
    PluginEntry("imessage", "Two-way iMessage bridge for Claude Code", "cowork", ["communication", "imessage"]),
    PluginEntry("telegram-per-project", "Telegram with per-project bot isolation", "cowork", ["communication", "telegram"]),
    PluginEntry("halyard", "Connect Claude Code to human experts via Slack", "cowork", ["communication", "slack"]),
    PluginEntry("scout", "Web search with privacy-aware tool selection", "cowork", ["research", "search", "web"]),
    PluginEntry("bright-data", "Web scraping, search, structured data extraction", "cowork", ["research", "scraping"]),
    PluginEntry("paper-search", "Academic paper search via OpenAlex", "cowork", ["research", "academic"]),
    PluginEntry("nagomi", "PubMed biomedical research with GRADE ratings", "cowork", ["research", "biomedical"]),
    PluginEntry("content-studio", "Content pipeline — LinkedIn, blog, opinion", "cowork", ["content", "writing", "linkedin"]),
    PluginEntry("brand-md", "Generate brand identity files", "cowork", ["content", "branding"]),
    PluginEntry("cold-email", "Hyper-personalized cold email sequences", "cowork", ["content", "email", "outreach"]),
    PluginEntry("venture-capital-intelligence", "VC — screening, modeling, cap tables", "cowork", ["finance", "vc"]),
    PluginEntry("billing-plane", "Stripe billing integration guardrails", "both", ["finance", "billing", "stripe"]),
    PluginEntry("legalzoom", "Attorney guidance, document review", "cowork", ["legal", "compliance"]),
    PluginEntry("compliance-checks", "EU regulatory — NIS-2, AI Act, GDPR", "cowork", ["legal", "compliance", "eu"]),
    PluginEntry("posthog", "PostHog analytics, feature flags, error tracking", "both", ["analytics", "monitoring"]),
    PluginEntry("pagerduty", "Deployment risk scoring, incident correlation", "codegen", ["monitoring", "incidents"]),
    PluginEntry("devteam", "Multi-agent dev team orchestration (10 agents)", "both", ["orchestration", "team"]),
    PluginEntry("challenger", "Multi-agent adversarial stress-testing", "both", ["review", "adversarial"]),
]


class PluginRegistry:
    def __init__(self, plugins: list[PluginEntry] | None = None):
        self._plugins = {p.name: p for p in (plugins or CURATED_PLUGINS)}

    def search(self, query: str, mode: str | None = None, domain: str | None = None, limit: int = 5) -> list[PluginEntry]:
        query_lower = query.lower()
        scored: list[tuple[float, PluginEntry]] = []
        for plugin in self._plugins.values():
            if mode and plugin.mode not in (mode, "both"):
                continue
            if domain and domain not in plugin.domains:
                continue
            score = 0.0
            if query_lower in plugin.name:
                score += 3.0
            desc_lower = plugin.description.lower()
            for word in query_lower.split():
                if word in desc_lower:
                    score += 1.0
                if word in plugin.name:
                    score += 2.0
            for d in plugin.domains:
                if d in query_lower or query_lower in d:
                    score += 1.5
            if score > 0:
                scored.append((score, plugin))
        scored.sort(key=lambda x: -x[0])
        return [p for _, p in scored[:limit]]

    def get(self, name: str) -> PluginEntry | None:
        return self._plugins.get(name)

    def list_by_mode(self, mode: str) -> list[PluginEntry]:
        return [p for p in self._plugins.values() if p.mode in (mode, "both")]

    def list_by_domain(self, domain: str) -> list[PluginEntry]:
        return [p for p in self._plugins.values() if domain in p.domains]

    def list_all(self) -> list[PluginEntry]:
        return list(self._plugins.values())

    def to_json(self) -> str:
        return json.dumps([{"name": p.name, "mode": p.mode, "domains": p.domains} for p in self._plugins.values()], indent=2)
