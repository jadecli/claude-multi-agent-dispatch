"""Dispatch classifier — classifies requests into mode, domain, and matching plugins."""

from __future__ import annotations
from dataclasses import dataclass, field
from .plugin_registry import PluginRegistry, PluginEntry

@dataclass
class ClassificationResult:
    request: str
    mode: str
    domain: str
    plugins: list[PluginEntry] = field(default_factory=list)
    rationale: str = ""
    method: str = "keyword"

CODEGEN_KEYWORDS = {
    "database": ["migration", "schema", "table", "sql", "index", "supabase", "postgres", "prisma", "mongodb"],
    "testing": ["test", "e2e", "playwright", "vitest", "pytest", "tdd", "coverage", "flaky"],
    "security": ["security", "vulnerability", "scan", "audit", "sast", "dast", "pentest", "secrets"],
    "deployment": ["deploy", "aws", "railway", "docker", "kubernetes", "terraform", "serverless"],
    "ci-cd": ["ci/cd", "pipeline", "github actions", "workflow", "build", "release"],
    "frontend": ["react", "vue", "svelte", "nextjs", "css", "component", "ui"],
    "backend": ["api", "endpoint", "server", "fastapi", "express", "django"],
    "data-engineering": ["etl", "pipeline", "airflow", "dbt", "warehouse", "spark"],
    "devops": ["docker", "terraform", "infrastructure", "iac", "monitoring"],
}

COWORK_KEYWORDS = {
    "productivity": ["plan", "roadmap", "backlog", "kanban", "sprint", "project management", "task", "todo"],
    "communication": ["slack", "email", "whatsapp", "telegram", "imessage", "message", "notification"],
    "research": ["research", "search", "paper", "article", "academic", "pubmed", "scrape", "crawl"],
    "content": ["write", "blog", "linkedin", "brand", "content", "cold email", "newsletter"],
    "finance": ["financial", "investment", "portfolio", "billing", "stripe", "revenue", "budget"],
    "legal": ["legal", "compliance", "gdpr", "contract", "regulation", "policy"],
}


def classify_by_keywords(request: str, registry: PluginRegistry) -> ClassificationResult:
    request_lower = request.lower()
    codegen_score, codegen_domain = 0, ""
    for domain, keywords in CODEGEN_KEYWORDS.items():
        score = sum(1 for kw in keywords if kw in request_lower)
        if score > codegen_score:
            codegen_score, codegen_domain = score, domain

    cowork_score, cowork_domain = 0, ""
    for domain, keywords in COWORK_KEYWORDS.items():
        score = sum(1 for kw in keywords if kw in request_lower)
        if score > cowork_score:
            cowork_score, cowork_domain = score, domain

    if codegen_score >= cowork_score:
        mode, domain = "codegen", codegen_domain or "backend"
    else:
        mode, domain = "cowork", cowork_domain or "productivity"

    plugins = registry.search(request, mode=mode, domain=domain, limit=3)
    return ClassificationResult(
        request=request, mode=mode, domain=domain, plugins=plugins,
        rationale=f"Keyword match: {mode}/{domain} (codegen={codegen_score}, cowork={cowork_score})",
        method="keyword",
    )


async def classify_dispatch(request: str, registry: PluginRegistry | None = None, use_dspy: bool = False) -> ClassificationResult:
    reg = registry or PluginRegistry()
    return classify_by_keywords(request, reg)
