"""DSPy signatures for Claude Code hook lifecycle and tool orchestration.

Models the complete Claude Code event system (25 hook events), tool registry
(30+ tools), and plugin architecture for intelligent dispatch routing.

The dispatch router uses these signatures to:
  1. Select which hooks to wire for a given task
  2. Choose which tools to allow/deny per agent
  3. Recommend plugins to install
  4. Generate hook configurations (command/http/prompt/agent types)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Literal


# ── Hook Events (all 25) ─────────────────────────────────────────

class HookEvent(str, Enum):
    # Session lifecycle
    SESSION_START = "SessionStart"
    SESSION_END = "SessionEnd"

    # User input
    USER_PROMPT_SUBMIT = "UserPromptSubmit"

    # Tool lifecycle
    PRE_TOOL_USE = "PreToolUse"
    POST_TOOL_USE = "PostToolUse"
    POST_TOOL_USE_FAILURE = "PostToolUseFailure"
    PERMISSION_REQUEST = "PermissionRequest"

    # Notifications
    NOTIFICATION = "Notification"

    # Agent lifecycle
    SUBAGENT_START = "SubagentStart"
    SUBAGENT_STOP = "SubagentStop"
    TEAMMATE_IDLE = "TeammateIdle"

    # Task lifecycle
    TASK_CREATED = "TaskCreated"
    TASK_COMPLETED = "TaskCompleted"

    # Stop events
    STOP = "Stop"
    STOP_FAILURE = "StopFailure"

    # Configuration
    INSTRUCTIONS_LOADED = "InstructionsLoaded"
    CONFIG_CHANGE = "ConfigChange"

    # Environment
    CWD_CHANGED = "CwdChanged"
    FILE_CHANGED = "FileChanged"

    # Worktree
    WORKTREE_CREATE = "WorktreeCreate"
    WORKTREE_REMOVE = "WorktreeRemove"

    # Context
    PRE_COMPACT = "PreCompact"
    POST_COMPACT = "PostCompact"

    # MCP elicitation
    ELICITATION = "Elicitation"
    ELICITATION_RESULT = "ElicitationResult"


# Hook event metadata
HOOK_EVENT_INFO: dict[str, dict] = {
    "SessionStart":        {"blockable": False, "matcher": "startup|resume|clear|compact", "context_injectable": True},
    "UserPromptSubmit":    {"blockable": True,  "matcher": None, "context_injectable": True},
    "PreToolUse":          {"blockable": True,  "matcher": "tool_name", "context_injectable": True},
    "PermissionRequest":   {"blockable": True,  "matcher": "tool_name", "context_injectable": False},
    "PostToolUse":         {"blockable": False, "matcher": "tool_name", "context_injectable": True},
    "PostToolUseFailure":  {"blockable": False, "matcher": "tool_name", "context_injectable": True},
    "Notification":        {"blockable": False, "matcher": "notification_type", "context_injectable": True},
    "SubagentStart":       {"blockable": False, "matcher": "agent_type", "context_injectable": True},
    "SubagentStop":        {"blockable": True,  "matcher": "agent_type", "context_injectable": False},
    "TaskCreated":         {"blockable": True,  "matcher": None, "context_injectable": False},
    "TaskCompleted":       {"blockable": True,  "matcher": None, "context_injectable": False},
    "Stop":                {"blockable": True,  "matcher": None, "context_injectable": False},
    "StopFailure":         {"blockable": False, "matcher": "error_type", "context_injectable": False},
    "TeammateIdle":        {"blockable": True,  "matcher": None, "context_injectable": False},
    "InstructionsLoaded":  {"blockable": False, "matcher": "load_reason", "context_injectable": False},
    "ConfigChange":        {"blockable": True,  "matcher": "source_type", "context_injectable": False},
    "CwdChanged":          {"blockable": False, "matcher": None, "context_injectable": False},
    "FileChanged":         {"blockable": False, "matcher": "filename", "context_injectable": False},
    "WorktreeCreate":      {"blockable": True,  "matcher": None, "context_injectable": False},
    "WorktreeRemove":      {"blockable": True,  "matcher": None, "context_injectable": False},
    "PreCompact":          {"blockable": False, "matcher": "manual|auto", "context_injectable": False},
    "PostCompact":         {"blockable": False, "matcher": "manual|auto", "context_injectable": False},
    "Elicitation":         {"blockable": False, "matcher": "mcp_server_name", "context_injectable": False},
    "ElicitationResult":   {"blockable": False, "matcher": "mcp_server_name", "context_injectable": False},
    "SessionEnd":          {"blockable": False, "matcher": "end_reason", "context_injectable": False},
}


# ── Tools Registry (all 30+) ────────────────────────────────────

@dataclass
class ToolInfo:
    name: str
    description: str
    permission_required: bool
    category: str  # file_ops, search, execution, agent, task, web, mcp, plan, other


TOOLS_REGISTRY: list[ToolInfo] = [
    # File operations
    ToolInfo("Read", "Reads file contents", False, "file_ops"),
    ToolInfo("Write", "Creates or overwrites files", True, "file_ops"),
    ToolInfo("Edit", "Makes targeted edits to files", True, "file_ops"),
    ToolInfo("NotebookEdit", "Modifies Jupyter notebook cells", True, "file_ops"),

    # Search
    ToolInfo("Glob", "Finds files based on pattern matching", False, "search"),
    ToolInfo("Grep", "Searches for patterns in file contents", False, "search"),
    ToolInfo("ToolSearch", "Searches for and loads deferred tools", False, "search"),

    # Execution
    ToolInfo("Bash", "Executes shell commands", True, "execution"),
    ToolInfo("PowerShell", "Executes PowerShell commands (Windows)", True, "execution"),

    # Agent & Task
    ToolInfo("Agent", "Spawns a subagent with its own context window", False, "agent"),
    ToolInfo("AskUserQuestion", "Asks multiple-choice questions", False, "agent"),
    ToolInfo("TaskCreate", "Creates a new task in the task list", False, "task"),
    ToolInfo("TaskGet", "Retrieves full details for a specific task", False, "task"),
    ToolInfo("TaskList", "Lists all tasks with their current status", False, "task"),
    ToolInfo("TaskUpdate", "Updates task status, dependencies, details", False, "task"),
    ToolInfo("TaskStop", "Kills a running background task by ID", False, "task"),
    ToolInfo("TaskOutput", "Retrieves output from a background task (deprecated)", False, "task"),
    ToolInfo("TodoWrite", "Manages the session task checklist", False, "task"),

    # Web
    ToolInfo("WebFetch", "Fetches content from a specified URL", True, "web"),
    ToolInfo("WebSearch", "Performs web searches", True, "web"),

    # MCP
    ToolInfo("ListMcpResourcesTool", "Lists resources exposed by MCP servers", False, "mcp"),
    ToolInfo("ReadMcpResourceTool", "Reads a specific MCP resource by URI", False, "mcp"),

    # Plan mode
    ToolInfo("EnterPlanMode", "Switches to plan mode", False, "plan"),
    ToolInfo("ExitPlanMode", "Presents plan for approval", True, "plan"),

    # Worktree
    ToolInfo("EnterWorktree", "Creates an isolated git worktree", False, "worktree"),
    ToolInfo("ExitWorktree", "Exits a worktree session", False, "worktree"),

    # Scheduling
    ToolInfo("CronCreate", "Schedules a recurring prompt in session", False, "scheduling"),
    ToolInfo("CronDelete", "Cancels a scheduled task by ID", False, "scheduling"),
    ToolInfo("CronList", "Lists all scheduled tasks", False, "scheduling"),

    # Code intelligence
    ToolInfo("LSP", "Code intelligence via language servers", False, "code_intelligence"),

    # Skills
    ToolInfo("Skill", "Executes a skill within the main conversation", True, "skill"),
]

TOOLS_BY_NAME: dict[str, ToolInfo] = {t.name: t for t in TOOLS_REGISTRY}
TOOLS_BY_CATEGORY: dict[str, list[ToolInfo]] = {}
for _t in TOOLS_REGISTRY:
    TOOLS_BY_CATEGORY.setdefault(_t.category, []).append(_t)


# ── Hook Types ───────────────────────────────────────────────────

@dataclass
class HookConfig:
    """A single hook configuration for generating settings.json entries."""
    event: str
    matcher: str | None = None
    hook_type: Literal["command", "http", "prompt", "agent"] = "command"
    command: str | None = None  # for type=command
    url: str | None = None      # for type=http
    prompt: str | None = None   # for type=prompt
    timeout: int | None = None


# ── DSPy Signatures ──────────────────────────────────────────────

try:
    import dspy

    class HookSelector(dspy.Signature):
        """Select which hooks to wire for a dispatch task based on mode, domain, and safety requirements."""

        task_description: str = dspy.InputField(desc="The user's dispatch request")
        mode: str = dspy.InputField(desc="codegen or cowork")
        domain: str = dspy.InputField(desc="Primary domain (database, testing, security, etc.)")
        available_hooks: str = dspy.InputField(desc="JSON of available hook events with metadata")

        selected_hooks: str = dspy.OutputField(
            desc="JSON array of hook configs: [{event, matcher, hook_type, rationale}]"
        )
        safety_hooks: str = dspy.OutputField(
            desc="JSON array of mandatory safety hooks that should always be active"
        )
        rationale: str = dspy.OutputField(desc="Why these hooks were selected")

    class ToolSelector(dspy.Signature):
        """Select which tools to allow/deny for an agent executing a dispatch task."""

        task_description: str = dspy.InputField(desc="The user's dispatch request")
        mode: str = dspy.InputField(desc="codegen or cowork")
        agent_role: str = dspy.InputField(desc="lead, implementer, tester, or specialist")
        available_tools: str = dspy.InputField(desc="JSON of all available tools with categories")

        allowed_tools: str = dspy.OutputField(
            desc="JSON array of tool names this agent should have access to"
        )
        denied_tools: str = dspy.OutputField(
            desc="JSON array of tool names to explicitly deny"
        )
        permission_mode: str = dspy.OutputField(
            desc="default, acceptEdits, plan, or bypassPermissions"
        )
        rationale: str = dspy.OutputField(desc="Why these tools were selected")

    class PluginRecommender(dspy.Signature):
        """Recommend plugins to install for a dispatch task based on the registry."""

        task_description: str = dspy.InputField(desc="The user's dispatch request")
        mode: str = dspy.InputField(desc="codegen or cowork")
        domain: str = dspy.InputField(desc="Primary domain")
        installed_plugins: str = dspy.InputField(desc="JSON array of already installed plugin names")
        available_plugins: str = dspy.InputField(desc="JSON array of available plugins with descriptions")

        recommended_plugins: str = dspy.OutputField(
            desc="JSON array of plugin names to install, ordered by relevance"
        )
        install_commands: str = dspy.OutputField(
            desc="JSON array of 'claude plugins add ...' commands"
        )
        rationale: str = dspy.OutputField(desc="Why these plugins were recommended")

    class HookConfigGenerator(dspy.Signature):
        """Generate a complete hook configuration for settings.json."""

        task_description: str = dspy.InputField(desc="What the hooks should accomplish")
        selected_hooks: str = dspy.InputField(desc="JSON array of selected hook events")
        plugin_context: str = dspy.InputField(desc="Which plugins are being used")

        settings_json: str = dspy.OutputField(
            desc="Complete JSON hooks block for settings.json"
        )
        hook_scripts: str = dspy.OutputField(
            desc="JSON array of {filename, content} for any shell scripts needed"
        )
        rationale: str = dspy.OutputField(desc="How the hooks work together")

    class DispatchOrchestrator(dspy.Signature):
        """Full dispatch orchestration: classify → select hooks → select tools → recommend plugins → generate config."""

        request: str = dspy.InputField(desc="User's dispatch request")
        context: str = dspy.InputField(desc="Additional context (Slack thread, project state, etc.)")

        mode: str = dspy.OutputField(desc="codegen or cowork")
        domain: str = dspy.OutputField(desc="Primary domain")
        agent_slug: str = dspy.OutputField(desc="Best agent for this task")
        hooks: str = dspy.OutputField(desc="JSON hook configuration")
        tools: str = dspy.OutputField(desc="JSON allowed/denied tools")
        plugins: str = dspy.OutputField(desc="JSON recommended plugins")
        execution_plan: str = dspy.OutputField(desc="Step-by-step execution plan")

    DSPY_AVAILABLE = True

except ImportError:
    DSPY_AVAILABLE = False


# ── Keyword-based Fallbacks ──────────────────────────────────────

def select_hooks_for_task(
    mode: str,
    domain: str,
    task_description: str = "",
) -> list[HookConfig]:
    """Select hooks based on mode and domain (keyword fallback)."""
    hooks: list[HookConfig] = []

    # Always-on safety hooks
    hooks.append(HookConfig(
        event="PreToolUse", matcher="Bash",
        hook_type="command",
        command='echo "$CLAUDE_TOOL_INPUT" | jq -r \'.tool_input.command // ""\' | grep -qiE "rm -rf /|DROP TABLE|git push --force" && echo "Blocked dangerous command" >&2 && exit 2 || exit 0',
    ))

    if mode == "codegen":
        # Auto-format on write
        hooks.append(HookConfig(
            event="PostToolUse", matcher="Write|Edit",
            hook_type="command",
            command='jq -r \'.tool_input.file_path // ""\' | xargs -I{} sh -c \'case "{}" in *.py) ruff format "{}" 2>/dev/null;; *.ts|*.js|*.tsx|*.jsx) npx biome format --write "{}" 2>/dev/null;; esac\'',
        ))

        if domain == "testing":
            # Quality gate: verify tests pass before stopping
            hooks.append(HookConfig(
                event="Stop", hook_type="prompt",
                prompt="Check if the task included writing tests. If tests were written, verify they were run and passed. If not run, respond with {\"ok\": false, \"reason\": \"Tests need to be run\"}.",
            ))

        if domain == "security":
            # Block writing secrets
            hooks.append(HookConfig(
                event="PreToolUse", matcher="Write|Edit",
                hook_type="command",
                command='jq -r \'.tool_input.content // .tool_input.new_string // ""\' | grep -qiE "AKIA[A-Z0-9]{16}|sk-[a-zA-Z0-9]{48}|password\\s*=\\s*[\"\\x27][^\"\\x27]+" && echo "Blocked: potential secret detected" >&2 && exit 2 || exit 0',
            ))

        if domain == "database":
            # Block destructive SQL in bash
            hooks.append(HookConfig(
                event="PreToolUse", matcher="Bash",
                hook_type="command",
                command='jq -r \'.tool_input.command // ""\' | grep -qiE "\\b(DROP|TRUNCATE|DELETE FROM)\\b" && echo "Blocked: destructive SQL operation" >&2 && exit 2 || exit 0',
            ))

    elif mode == "cowork":
        # Re-inject context after compaction
        hooks.append(HookConfig(
            event="SessionStart", matcher="compact",
            hook_type="command",
            command='echo "Reminder: this is a cowork session. Focus on communication and coordination."',
        ))

        if domain == "communication":
            # Notify on completion
            hooks.append(HookConfig(
                event="Notification", hook_type="command",
                command="osascript -e 'display notification \"Dispatch complete\" with title \"Claude Code\"' 2>/dev/null || true",
            ))

    return hooks


def select_tools_for_agent(
    mode: str,
    agent_role: str,
) -> tuple[list[str], list[str], str]:
    """Select allowed/denied tools and permission mode based on agent role.

    Returns: (allowed_tools, denied_tools, permission_mode)
    """
    # Base read-only tools everyone gets
    read_tools = ["Read", "Glob", "Grep", "ToolSearch", "LSP"]

    if agent_role == "lead":
        allowed = read_tools + ["Agent", "TaskCreate", "TaskList", "TaskUpdate", "Bash", "WebSearch"]
        denied = ["Write", "Edit", "NotebookEdit"]  # leads plan, don't implement
        perm = "default"

    elif agent_role == "implementer":
        allowed = read_tools + ["Write", "Edit", "Bash"]
        denied = ["Agent"]  # implementers don't spawn subagents
        perm = "acceptEdits"

    elif agent_role == "tester":
        allowed = read_tools + ["Write", "Edit", "Bash"]
        denied = ["WebFetch", "WebSearch", "Agent"]
        perm = "acceptEdits"

    elif agent_role == "specialist":
        allowed = read_tools + ["Bash", "WebSearch", "WebFetch"]
        denied = []
        perm = "default"

    else:
        allowed = read_tools
        denied = []
        perm = "default"

    # Cowork mode additions
    if mode == "cowork":
        if "WebSearch" not in allowed:
            allowed.append("WebSearch")
        if "WebFetch" not in allowed:
            allowed.append("WebFetch")

    return allowed, denied, perm


def generate_hooks_json(hooks: list[HookConfig]) -> dict:
    """Generate a hooks block for settings.json from HookConfig list."""
    result: dict[str, list] = {}

    for hook in hooks:
        entry: dict = {}
        if hook.matcher:
            entry["matcher"] = hook.matcher
        hook_def: dict = {"type": hook.hook_type}

        if hook.hook_type == "command" and hook.command:
            hook_def["command"] = hook.command
        elif hook.hook_type == "http" and hook.url:
            hook_def["url"] = hook.url
            hook_def["method"] = "POST"
        elif hook.hook_type == "prompt" and hook.prompt:
            hook_def["prompt"] = hook.prompt
        elif hook.hook_type == "agent" and hook.prompt:
            hook_def["prompt"] = hook.prompt

        if hook.timeout:
            hook_def["timeout"] = hook.timeout

        entry["hooks"] = [hook_def]

        result.setdefault(hook.event, []).append(entry)

    return result
