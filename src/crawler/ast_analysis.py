"""AST-based primitive and directive detection using tree-sitter.

Detects Anthropic API primitives across languages:
  - Tool use: tool definitions, tool_use blocks, tool_result handling
  - Streaming: stream=True, StreamEvent, SSE patterns
  - Thinking: extended_thinking, adaptive_thinking, effort
  - Structured output: output_format, json_schema validation
  - Context: prompt_caching, cache_control, compaction
  - Agent: claude_agent_sdk, MCP servers, subagents, hooks
  - Content: vision, PDF, citations, search_results
  - Batch: message_batch, batch processing

Uses tree-sitter for AST parsing with regex fallback for unsupported languages.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

try:
    import tree_sitter
    import tree_sitter_python
    import tree_sitter_javascript
    import tree_sitter_typescript
    import tree_sitter_go
    import tree_sitter_rust
    import tree_sitter_java
    import tree_sitter_ruby
    import tree_sitter_bash
    import tree_sitter_json
    import tree_sitter_yaml
    import tree_sitter_toml

    TREE_SITTER_AVAILABLE = True
except ImportError:
    TREE_SITTER_AVAILABLE = False

# Extension → language mapping
SUPPORTED_EXTENSIONS: dict[str, str] = {
    ".py": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".go": "go",
    ".rs": "rust",
    ".java": "java",
    ".rb": "ruby",
    ".sh": "bash",
    ".bash": "bash",
    ".json": "json",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".toml": "toml",
    ".md": "markdown",
}

# Language module mapping for tree-sitter
_LANGUAGE_MODULES: dict[str, Any] = {}
if TREE_SITTER_AVAILABLE:
    _LANGUAGE_MODULES = {
        "python": tree_sitter_python,
        "javascript": tree_sitter_javascript,
        "typescript": tree_sitter_typescript,
        "go": tree_sitter_go,
        "rust": tree_sitter_rust,
        "java": tree_sitter_java,
        "ruby": tree_sitter_ruby,
        "bash": tree_sitter_bash,
        "json": tree_sitter_json,
        "yaml": tree_sitter_yaml,
        "toml": tree_sitter_toml,
    }


def get_language_for_extension(ext: str) -> str | None:
    """Get the tree-sitter language name for a file extension."""
    return SUPPORTED_EXTENSIONS.get(ext)


# ── Anthropic API Primitive Patterns ─────────────────────────────

@dataclass
class PrimitivePattern:
    """A pattern that identifies an Anthropic API primitive."""
    name: str
    category: str
    patterns: list[str]  # regex patterns
    ast_queries: dict[str, str] | None = None  # language → tree-sitter query
    confidence: float = 0.8


PRIMITIVE_PATTERNS: list[PrimitivePattern] = [
    # ── Tool Use ──
    PrimitivePattern(
        "tool_definition",
        "tool_use",
        [r"(?:tools|tool_choice|tool_use)", r"@tool\s*\(", r"input_schema", r"\"type\":\s*\"tool_use\""],
    ),
    PrimitivePattern(
        "tool_result_handling",
        "tool_use",
        [r"tool_result", r"tool_use_id", r"ToolResultBlock", r"ToolUseBlock"],
    ),
    PrimitivePattern(
        "parallel_tool_use",
        "tool_use",
        [r"parallel.*tool", r"disable_parallel_tool_use", r"Promise\.all.*tool"],
    ),
    PrimitivePattern(
        "tool_search",
        "tool_use",
        [r"ToolSearch", r"tool_search", r"deferred.*tool", r"progressive.*disclosure"],
    ),
    PrimitivePattern(
        "server_tools",
        "tool_use",
        [r"server.*tool", r"web_search_tool", r"code_execution", r"memory_tool"],
    ),
    PrimitivePattern(
        "programmatic_tool_calling",
        "tool_use",
        [r"programmatic.*tool", r"tool.*calling.*pattern"],
    ),

    # ── Streaming ──
    PrimitivePattern(
        "streaming_messages",
        "streaming",
        [r"stream\s*[=:]\s*[Tt]rue", r"StreamEvent", r"message_start", r"content_block_delta"],
    ),
    PrimitivePattern(
        "fine_grained_streaming",
        "streaming",
        [r"input_json_delta", r"content_block_start", r"include_partial_messages"],
    ),

    # ── Extended Thinking ──
    PrimitivePattern(
        "extended_thinking",
        "thinking",
        [r"extended_thinking", r"ThinkingBlock", r"thinking.*budget", r"max_thinking_tokens"],
    ),
    PrimitivePattern(
        "adaptive_thinking",
        "thinking",
        [r"adaptive.*thinking", r"\"type\":\s*\"adaptive\"", r"ThinkingConfigAdaptive"],
    ),
    PrimitivePattern(
        "effort_control",
        "thinking",
        [r"effort\s*[=:]\s*[\"'](?:low|medium|high|max)[\"']", r"\.effort\b"],
    ),
    PrimitivePattern(
        "fast_mode",
        "thinking",
        [r"fast.*mode", r"fast_output", r"/fast\b"],
    ),

    # ── Structured Output ──
    PrimitivePattern(
        "structured_output",
        "structured_output",
        [r"output_format", r"json_schema", r"structured_output", r"response_format"],
    ),
    PrimitivePattern(
        "citations",
        "structured_output",
        [r"citation", r"cite.*index", r"cited_text", r"source.*citation"],
    ),

    # ── Context Management ──
    PrimitivePattern(
        "prompt_caching",
        "context",
        [r"cache_control", r"ephemeral", r"cache_creation.*token", r"cache_read.*token"],
    ),
    PrimitivePattern(
        "compaction",
        "context",
        [r"compact", r"PreCompact", r"PostCompact", r"context.*window.*manage"],
    ),
    PrimitivePattern(
        "context_windows",
        "context",
        [r"max_tokens\s*[=:]\s*\d{4,}", r"200000", r"context.*1m", r"context-1m-2025"],
    ),

    # ── Agent SDK ──
    PrimitivePattern(
        "agent_sdk_python",
        "agent_sdk",
        [r"claude_agent_sdk", r"ClaudeAgentOptions", r"ClaudeSDKClient", r"from claude_agent_sdk"],
    ),
    PrimitivePattern(
        "agent_sdk_typescript",
        "agent_sdk",
        [r"@anthropic-ai/claude-agent-sdk", r"AgentDefinition", r"unstable_v2_createSession"],
    ),
    PrimitivePattern(
        "mcp_server",
        "agent_sdk",
        [r"McpServer", r"mcp_servers", r"create_sdk_mcp_server", r"@modelcontextprotocol"],
    ),
    PrimitivePattern(
        "subagents",
        "agent_sdk",
        [r"subagent", r"SubagentStart", r"SubagentStop", r"Agent\(.*\)", r"\.claude/agents/"],
    ),
    PrimitivePattern(
        "hooks",
        "agent_sdk",
        [r"PreToolUse|PostToolUse|UserPromptSubmit|SessionStart", r"HookMatcher", r"hook_event_name"],
    ),
    PrimitivePattern(
        "permissions",
        "agent_sdk",
        [r"can_use_tool", r"PermissionResult", r"permission_mode", r"bypassPermissions"],
    ),

    # ── Content Types ──
    PrimitivePattern(
        "vision",
        "content",
        [r"\"type\":\s*\"image\"", r"image/jpeg|image/png|image/webp", r"base64.*image", r"source.*media_type"],
    ),
    PrimitivePattern(
        "pdf_support",
        "content",
        [r"\"type\":\s*\"document\"", r"application/pdf", r"pdf.*support"],
    ),
    PrimitivePattern(
        "search_results",
        "content",
        [r"search_result", r"WebSearch", r"web_search_tool", r"search.*query"],
    ),

    # ── Batch Processing ──
    PrimitivePattern(
        "batch_processing",
        "batch",
        [r"message.*batch", r"batch.*create", r"batch.*result", r"BatchProcessor"],
    ),

    # ── Messages API ──
    PrimitivePattern(
        "messages_api",
        "messages_api",
        [r"messages\.create", r"client\.messages", r"Anthropic\(\)", r"@anthropic-ai/sdk"],
    ),
    PrimitivePattern(
        "stop_reason_handling",
        "messages_api",
        [r"stop_reason", r"end_turn", r"tool_use.*stop", r"max_tokens.*stop"],
    ),

    # ── Multilingual ──
    PrimitivePattern(
        "multilingual",
        "content",
        [r"multilingual", r"language.*support", r"locale", r"i18n"],
        confidence=0.6,
    ),

    # ── Embeddings ──
    PrimitivePattern(
        "embeddings",
        "content",
        [r"embed", r"voyage.*embed", r"vector.*embed", r"semantic.*search"],
        confidence=0.6,
    ),
]


# ── Detection Engine ────────────────────────────────────────────

def detect_primitives(
    source: str,
    language: str,
    file_path: str = "",
) -> list[dict[str, Any]]:
    """Detect Anthropic API primitives in source code.

    Uses tree-sitter AST parsing for structural detection,
    with regex patterns for broad coverage.
    """
    results: list[dict[str, Any]] = []
    lines = source.splitlines()

    # Try AST-based detection first
    ast_detections = _detect_with_ast(source, language) if TREE_SITTER_AVAILABLE else []

    # Regex-based detection (always runs for broad coverage)
    for pattern_def in PRIMITIVE_PATTERNS:
        matches = _find_pattern_matches(source, lines, pattern_def)
        if matches:
            # Boost confidence if AST also detected
            ast_boost = 0.1 if pattern_def.name in {d["name"] for d in ast_detections} else 0.0

            results.append({
                "name": pattern_def.name,
                "category": pattern_def.category,
                "confidence": min(1.0, pattern_def.confidence + ast_boost),
                "match_count": len(matches),
                "first_line": matches[0]["line_number"],
                "sample": matches[0]["text"][:120],
                "all_lines": [m["line_number"] for m in matches[:10]],
            })

    # Add AST-only detections
    seen_names = {r["name"] for r in results}
    for det in ast_detections:
        if det["name"] not in seen_names:
            results.append(det)

    return results


def _find_pattern_matches(
    source: str,
    lines: list[str],
    pattern_def: PrimitivePattern,
) -> list[dict[str, Any]]:
    """Find all regex matches for a primitive pattern."""
    matches: list[dict[str, Any]] = []

    for regex_str in pattern_def.patterns:
        try:
            regex = re.compile(regex_str, re.IGNORECASE)
        except re.error:
            continue

        for i, line in enumerate(lines):
            if regex.search(line):
                matches.append({
                    "line_number": i + 1,
                    "text": line.strip(),
                    "pattern": regex_str,
                })

    return matches


def _detect_with_ast(source: str, language: str) -> list[dict[str, Any]]:
    """Use tree-sitter AST for structural primitive detection."""
    if language not in _LANGUAGE_MODULES:
        return []

    try:
        lang_module = _LANGUAGE_MODULES[language]
        lang = tree_sitter.Language(lang_module.language())
        parser = tree_sitter.Parser(lang)
        tree = parser.parse(source.encode("utf-8"))
    except Exception:
        return []

    results: list[dict[str, Any]] = []

    # Detect imports of Anthropic SDK
    if language in ("python", "javascript", "typescript"):
        results.extend(_detect_sdk_imports(tree, source, language))

    # Detect function/method definitions that match tool patterns
    results.extend(_detect_tool_definitions(tree, source, language))

    # Detect class definitions extending SDK types
    results.extend(_detect_sdk_class_usage(tree, source, language))

    return results


def _detect_sdk_imports(
    tree: Any, source: str, language: str
) -> list[dict[str, Any]]:
    """Detect imports of Anthropic SDK packages."""
    results = []
    root = tree.root_node

    if language == "python":
        # Find import statements
        for node in _walk_tree(root):
            if node.type in ("import_statement", "import_from_statement"):
                text = source[node.start_byte:node.end_byte]
                if "anthropic" in text.lower() or "claude_agent_sdk" in text:
                    results.append({
                        "name": "agent_sdk_python" if "claude_agent_sdk" in text else "messages_api",
                        "category": "agent_sdk" if "claude_agent_sdk" in text else "messages_api",
                        "confidence": 0.95,
                        "match_count": 1,
                        "first_line": node.start_point[0] + 1,
                        "sample": text[:120],
                        "all_lines": [node.start_point[0] + 1],
                        "detection": "ast",
                    })

    elif language in ("javascript", "typescript"):
        for node in _walk_tree(root):
            if node.type == "import_statement":
                text = source[node.start_byte:node.end_byte]
                if "@anthropic-ai" in text or "claude-agent-sdk" in text:
                    is_agent = "agent-sdk" in text or "claude-agent-sdk" in text
                    results.append({
                        "name": "agent_sdk_typescript" if is_agent else "messages_api",
                        "category": "agent_sdk" if is_agent else "messages_api",
                        "confidence": 0.95,
                        "match_count": 1,
                        "first_line": node.start_point[0] + 1,
                        "sample": text[:120],
                        "all_lines": [node.start_point[0] + 1],
                        "detection": "ast",
                    })

    return results


def _detect_tool_definitions(
    tree: Any, source: str, language: str
) -> list[dict[str, Any]]:
    """Detect function definitions that look like tool handlers."""
    results = []
    root = tree.root_node

    if language == "python":
        for node in _walk_tree(root):
            if node.type == "decorated_definition":
                text = source[node.start_byte:node.end_byte]
                if "@tool" in text:
                    results.append({
                        "name": "tool_definition",
                        "category": "tool_use",
                        "confidence": 0.95,
                        "match_count": 1,
                        "first_line": node.start_point[0] + 1,
                        "sample": text[:120],
                        "all_lines": [node.start_point[0] + 1],
                        "detection": "ast",
                    })

    return results


def _detect_sdk_class_usage(
    tree: Any, source: str, language: str
) -> list[dict[str, Any]]:
    """Detect class definitions or usages of SDK types."""
    results = []
    root = tree.root_node

    sdk_types = {
        "ClaudeSDKClient", "ClaudeAgentOptions", "AgentDefinition",
        "HookMatcher", "PermissionResultAllow", "PermissionResultDeny",
        "McpSdkServerConfig", "SdkMcpTool", "ThinkingConfigEnabled",
    }

    for node in _walk_tree(root):
        if node.type == "identifier":
            text = source[node.start_byte:node.end_byte]
            if text in sdk_types:
                results.append({
                    "name": "agent_sdk_python" if language == "python" else "agent_sdk_typescript",
                    "category": "agent_sdk",
                    "confidence": 0.9,
                    "match_count": 1,
                    "first_line": node.start_point[0] + 1,
                    "sample": text,
                    "all_lines": [node.start_point[0] + 1],
                    "detection": "ast",
                })

    return results


def _walk_tree(node: Any):
    """Recursively walk a tree-sitter AST."""
    yield node
    for child in node.children:
        yield from _walk_tree(child)
