"""Channel abstraction layer — unified interface for all Claude Code channels.

Channels push events INTO a running Claude Code session from external sources.
This module wraps the channel protocol so the dispatch router can:
  1. Receive dispatch requests from any channel (Telegram, Discord, iMessage, Slack, webhooks)
  2. Route them through the full orchestrator (classify → hooks → tools → plugins)
  3. Reply back through the same channel

Supported channels (research preview):
  - telegram: Telegram bot via BotFather token
  - discord: Discord bot via Developer Portal token
  - imessage: macOS Messages.app via AppleScript (no token needed)
  - fakechat: localhost demo UI at http://localhost:8787
  - slack: Slack @Claude mention → Claude Code on web → channel bridge
  - webhook: generic webhook → channel (CI, monitoring, deploy events)

Channel lifecycle:
  1. Install: /plugin install {channel}@claude-plugins-official
  2. Configure: /{channel}:configure <token>
  3. Enable: claude --channels plugin:{channel}@claude-plugins-official
  4. Pair: /{channel}:access pair <code>
  5. Lock: /{channel}:access policy allowlist

Architecture:
  External source → Channel MCP server → <channel source="X"> event → session
  Session → channel reply tool → External source
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Literal


# ── Channel Types ────────────────────────────────────────────────

class ChannelType(str, Enum):
    TELEGRAM = "telegram"
    DISCORD = "discord"
    IMESSAGE = "imessage"
    SLACK = "slack"
    FAKECHAT = "fakechat"
    WEBHOOK = "webhook"


@dataclass
class ChannelConfig:
    """Configuration for a channel plugin."""
    channel_type: ChannelType
    plugin_name: str
    marketplace: str = "claude-plugins-official"
    requires_token: bool = True
    requires_pairing: bool = True
    supports_permission_relay: bool = False
    platform: str = "all"  # "all", "macos", "windows", "linux"

    @property
    def install_command(self) -> str:
        return f"/plugin install {self.plugin_name}@{self.marketplace}"

    @property
    def channels_flag(self) -> str:
        return f"plugin:{self.plugin_name}@{self.marketplace}"

    @property
    def configure_command(self) -> str:
        return f"/{self.plugin_name}:configure <token>"

    @property
    def pair_command(self) -> str:
        return f"/{self.plugin_name}:access pair <code>"

    @property
    def lock_command(self) -> str:
        return f"/{self.plugin_name}:access policy allowlist"


# Pre-configured channels
CHANNELS: dict[str, ChannelConfig] = {
    "telegram": ChannelConfig(
        channel_type=ChannelType.TELEGRAM,
        plugin_name="telegram",
        requires_token=True,
        requires_pairing=True,
    ),
    "discord": ChannelConfig(
        channel_type=ChannelType.DISCORD,
        plugin_name="discord",
        requires_token=True,
        requires_pairing=True,
    ),
    "imessage": ChannelConfig(
        channel_type=ChannelType.IMESSAGE,
        plugin_name="imessage",
        requires_token=False,
        requires_pairing=False,
        platform="macos",
    ),
    "fakechat": ChannelConfig(
        channel_type=ChannelType.FAKECHAT,
        plugin_name="fakechat",
        requires_token=False,
        requires_pairing=False,
    ),
    "slack": ChannelConfig(
        channel_type=ChannelType.SLACK,
        plugin_name="slack",
        marketplace="claude-community",
        requires_token=True,
        requires_pairing=False,
    ),
}


# ── Channel Events ───────────────────────────────────────────────

@dataclass
class ChannelEvent:
    """An event pushed into a session from a channel."""
    source: str  # channel name (telegram, discord, etc.)
    sender_id: str
    sender_name: str
    message: str
    thread_id: str | None = None
    attachments: list[dict] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_xml(self) -> str:
        """Format as the XML tag Claude Code injects into the session."""
        parts = [f'<channel source="{self.source}">']
        parts.append(f"  <sender>{self.sender_name} ({self.sender_id})</sender>")
        parts.append(f"  <message>{self.message}</message>")
        if self.thread_id:
            parts.append(f"  <thread>{self.thread_id}</thread>")
        if self.attachments:
            parts.append(f"  <attachments>{json.dumps(self.attachments)}</attachments>")
        parts.append("</channel>")
        return "\n".join(parts)


@dataclass
class ChannelReply:
    """A reply sent back through a channel."""
    channel: str
    recipient_id: str
    message: str
    thread_id: str | None = None
    attachments: list[dict] = field(default_factory=list)


# ── Dispatch-Channel Integration ─────────────────────────────────

@dataclass
class ChannelDispatchResult:
    """Result of routing a channel event through the dispatch orchestrator."""
    event: ChannelEvent
    mode: str
    domain: str
    agent_slug: str
    plugins: list[str]
    hooks_count: int
    reply: ChannelReply | None = None
    error: str | None = None


async def dispatch_from_channel(
    event: ChannelEvent,
    dry_run: bool = True,
) -> ChannelDispatchResult:
    """Route a channel event through the full dispatch orchestrator.

    1. Extract message + context from channel event
    2. Run orchestrate_dispatch() for classification + config
    3. Return result with optional reply
    """
    from .orchestrator import orchestrate_dispatch

    config = await orchestrate_dispatch(
        request=event.message,
        context=f"[Channel: {event.source}] From: {event.sender_name}",
        dry_run=dry_run,
    )

    reply = None
    if not dry_run:
        reply = ChannelReply(
            channel=event.source,
            recipient_id=event.sender_id,
            message=f"Dispatched to {config.agent_slug} ({config.mode}/{config.domain}). "
                    f"Plugins: {', '.join(config.plugins)}",
            thread_id=event.thread_id,
        )

    return ChannelDispatchResult(
        event=event,
        mode=config.mode,
        domain=config.domain,
        agent_slug=config.agent_slug,
        plugins=config.plugins,
        hooks_count=len(config.hooks),
        reply=reply,
        error=None,
    )


# ── Channel Setup Helpers ────────────────────────────────────────

def get_setup_instructions(channel_name: str) -> str:
    """Get step-by-step setup instructions for a channel."""
    config = CHANNELS.get(channel_name)
    if not config:
        return f"Unknown channel: {channel_name}. Available: {', '.join(CHANNELS.keys())}"

    steps = [
        f"Setup: {channel_name.title()} Channel",
        "=" * 40,
        "",
        f"1. Install the plugin:",
        f"   {config.install_command}",
        "",
    ]

    if config.requires_token:
        steps.extend([
            f"2. Configure your token:",
            f"   {config.configure_command}",
            "",
        ])

    steps.extend([
        f"{'3' if config.requires_token else '2'}. Restart with channel enabled:",
        f"   claude --channels {config.channels_flag}",
        "",
    ])

    if config.requires_pairing:
        step_num = "4" if config.requires_token else "3"
        steps.extend([
            f"{step_num}. Pair your account:",
            f"   {config.pair_command}",
            f"   {config.lock_command}",
            "",
        ])

    if config.platform != "all":
        steps.append(f"Note: Requires {config.platform}")

    return "\n".join(steps)


def get_enterprise_config(
    enabled_channels: list[str] | None = None,
) -> dict:
    """Generate enterprise managed settings for channels."""
    config: dict[str, Any] = {"channelsEnabled": True}

    if enabled_channels:
        config["allowedChannelPlugins"] = [
            {
                "marketplace": CHANNELS[ch].marketplace if ch in CHANNELS else "claude-community",
                "plugin": ch,
            }
            for ch in enabled_channels
        ]

    return config


def generate_channels_cli_flag(channels: list[str]) -> str:
    """Generate the --channels CLI flag for multiple channels."""
    flags = []
    for ch in channels:
        config = CHANNELS.get(ch)
        if config:
            flags.append(config.channels_flag)
        else:
            flags.append(f"plugin:{ch}@claude-community")
    return " ".join(flags)
