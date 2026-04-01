"""
MCP Meta-Router (Tool Compass) — MVP-3
Discovery, inventory, smart routing, context-aware routing, and dynamic server management.

Tools (MVP-0 — Discovery):
  - list_available_servers: Overview of all configured MCP servers
  - list_all_tools: All tools across servers, optional keyword filter
  - describe_server: Full details for a specific server
  - refresh_discovery: Force re-scan of all servers

Tools (MVP-1 — Smart Routing):
  - recommend_tools: Ranked tool recommendations for a task description
  - get_workflow: Multi-step workflow suggestions using tools across servers

Tools (MVP-2 — Context-Aware Routing):
  - update_context: Tell the router what you're working on
  - suggest_next_tool: Context-aware next-tool suggestion
  - get_context: View current session context state

Tools (MVP-3 — Dynamic Tool Loading):
  - reload_server: Re-discover a single server without refreshing all
  - reload_config: Re-read config file and sync server list
  - get_server_health: Per-server health status and diagnostics

Architecture:
  - Reads MCP server configs from a JSON file (default: .mcp.json)
  - On startup, connects to each server via stdio, calls initialize + tools/list + prompts/list + resources/list
  - Caches results in memory for fast lookups
  - Zero-dep keyword scoring with synonym expansion for tool recommendations
  - Pattern-based workflow composition with fallback to scored ranking
  - Single-server reload and config hot-reload for dynamic management
  - Does NOT proxy tool calls — advisor only
"""

import asyncio
import json
import logging
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from fastmcp import FastMCP
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

logger = logging.getLogger("mcp-router")


@dataclass
class ToolInfo:
    name: str
    description: str
    input_schema: dict
    annotations: dict = field(default_factory=dict)
    server_name: str = ""


@dataclass
class PromptInfo:
    name: str
    description: str
    arguments: list = field(default_factory=list)
    server_name: str = ""


@dataclass
class ResourceInfo:
    uri: str
    name: str
    description: str
    mime_type: str = ""
    server_name: str = ""


@dataclass
class ServerInfo:
    name: str
    config: dict
    instructions: str = ""
    server_version: str = ""
    protocol_version: str = ""
    tools: list[ToolInfo] = field(default_factory=list)
    prompts: list[PromptInfo] = field(default_factory=list)
    resources: list[ResourceInfo] = field(default_factory=list)
    capabilities: dict = field(default_factory=dict)
    error: str = ""
    discovered: bool = False
    last_discovered_at: str = ""


# ---------------------------------------------------------------------------
# MVP-1: Smart Routing — Constants
# ---------------------------------------------------------------------------

STOPWORDS = {
    "a", "an", "the", "to", "for", "and", "or", "is", "in", "of", "with",
    "that", "this", "it", "on", "from", "by", "at", "be", "do", "my", "i",
    "we", "can", "how", "what", "which", "use", "using", "want", "need",
    "please", "me", "all", "get", "set", "has", "have", "been", "will",
    "would", "should", "could", "about", "into", "some", "them", "then",
}

SYNONYMS: dict[str, set[str]] = {
    "send": {"message", "communicate", "deliver", "notify", "tell"},
    "message": {"send", "communicate", "msg", "chat", "tell"},
    "remember": {"store", "memory", "save", "record", "keep"},
    "search": {"find", "query", "lookup", "discover", "locate"},
    "create": {"generate", "build", "make", "new", "produce"},
    "generate": {"create", "build", "make", "produce"},
    "analyze": {"examine", "inspect", "check", "review", "score", "evaluate"},
    "deploy": {"build", "publish", "release"},
    "test": {"validate", "check", "verify"},
    "music": {"audio", "song", "sound", "suno"},
    "image": {"picture", "photo", "visual", "illustration"},
    "video": {"film", "movie", "clip", "shot", "cinematic"},
    "document": {"manual", "docs", "documentation", "readme"},
    "task": {"todo", "work", "job", "loop", "queue"},
    "agent": {"bot", "nelly", "agatha"},
    "content": {"media", "post", "blog", "story", "article"},
    "showcase": {"demo", "present", "portfolio", "exhibit"},
    "handover": {"session", "continuity", "resume", "context"},
    "automate": {"loop", "batch", "schedule", "repeat", "monitor"},
    "store": {"save", "record", "persist", "remember"},
}

TOOL_CATEGORIES: dict[str, set[str]] = {
    "messaging": {"comm_"},
    "memory": {"memory_"},
    "discovery": {"list_available", "list_all_tools", "describe_server", "refresh"},
    "analysis": {"analyze", "classify", "score_content", "identify_content",
                 "discover_video", "semantic_outlier", "batch_analyze_sources"},
    "content_text": {"generate_post", "generate_blog", "generate_story",
                     "generate_chapter", "generate_script"},
    "content_narrative": {"create_character", "define_story_beats", "create_scene"},
    "content_video": {"scene_to_video", "generate_shot", "format_video",
                      "generate_video"},
    "content_image": {"scene_to_image", "generate_image", "format_image"},
    "content_music": {"generate_music", "format_music", "analyze_music",
                      "get_music_platform"},
    "content_scenario": {"create_scenario", "compose_scenario", "prepare_scenario",
                         "restore_scenario", "list_scenario"},
    "content_vocab": {"list_vocabularies", "get_vocabulary", "lookup_term",
                      "get_terms_requiring", "validate_term"},
    "content_exec": {"execute_prompt", "list_providers", "get_execution",
                     "validate_provider", "can_execute"},
    "quality": {"validate", "check_server", "suggest_fixes"},
    "mcp_building": {"analyze_log", "get_log_content", "find_recurring",
                     "define_pattern", "list_patterns", "score_patterns",
                     "generate_preview", "generate_mcp", "validate_mcp",
                     "store_pattern", "search_patterns", "learn_outcome",
                     "suggest_similar", "run_pipeline", "compare_existing",
                     "batch_analyze"},
    "documentation": {"init_manual", "analyze_project", "generate_section",
                      "update_manual", "build_manual", "list_helper"},
    "showcase": {"init_showcase", "list_templates", "extract_content",
                 "generate_demo", "build_showcase", "diff_showcase",
                 "validate_showcase"},
    "automation": {"add_task", "run_loop", "check_status", "set_loop_state",
                   "reset_task", "list_tasks", "get_task", "get_task_history",
                   "configure_breaker", "configure_skills", "get_events",
                   "get_loop_metrics"},
    "follow_up": {"loop_schedule", "loop_check", "loop_list", "loop_cancel",
                  "loop_history", "loop_dashboard", "loop_batch", "loop_write"},
    "handover": {"generate_handover", "session_resume", "generate_workspace",
                 "workspace_resume"},
    "context": {"assemble_context", "compose_scenarios"},
    "extraction": {"ui_snapshot"},
}


@dataclass
class ScoredTool:
    """Pre-tokenized tool record for fast scoring."""
    tool: ToolInfo
    name_tokens: set[str] = field(default_factory=set)
    desc_tokens: set[str] = field(default_factory=set)
    server_tokens: set[str] = field(default_factory=set)
    param_tokens: set[str] = field(default_factory=set)
    all_tokens: set[str] = field(default_factory=set)


class ToolScorer:
    """Zero-dep keyword scoring engine for tool recommendation."""

    def __init__(self, router: "MCPRouter"):
        self.router = router
        self._index: list[ScoredTool] = []
        self._index_hash: str = ""

    @staticmethod
    def tokenize(text: str) -> set[str]:
        """Lowercase, split on non-alphanumeric, remove stopwords."""
        tokens = re.split(r"[^a-z0-9]+", text.lower())
        return {t for t in tokens if len(t) > 1 and t not in STOPWORDS}

    def _compute_hash(self) -> str:
        """Hash of server names + tool counts for cache invalidation."""
        parts = sorted(
            f"{n}:{len(s.tools)}" for n, s in self.router.servers.items()
        )
        return "|".join(parts)

    def build_index(self) -> None:
        """Build scored tool records from router.servers. Cached."""
        h = self._compute_hash()
        if h == self._index_hash and self._index:
            return
        self._index.clear()
        for name, server in self.router.servers.items():
            if not server.discovered:
                continue
            server_text = f"{name} {server.instructions}"
            server_tokens = self.tokenize(server_text)
            for tool in server.tools:
                name_tokens = self.tokenize(tool.name.replace("_", " "))
                desc_tokens = self.tokenize(tool.description)
                # Extract param names/descriptions from input_schema
                param_text_parts = []
                props = tool.input_schema.get("properties", {})
                for pname, pval in props.items():
                    param_text_parts.append(pname)
                    if isinstance(pval, dict) and "description" in pval:
                        param_text_parts.append(pval["description"])
                param_tokens = self.tokenize(" ".join(param_text_parts))
                all_tokens = name_tokens | desc_tokens | server_tokens | param_tokens
                self._index.append(ScoredTool(
                    tool=tool,
                    name_tokens=name_tokens,
                    desc_tokens=desc_tokens,
                    server_tokens=server_tokens,
                    param_tokens=param_tokens,
                    all_tokens=all_tokens,
                ))
        self._index_hash = h

    def _expand_synonyms(self, tokens: set[str]) -> set[str]:
        """Expand tokens with synonyms. Returns only the new synonym tokens."""
        expanded = set()
        for token in tokens:
            if token in SYNONYMS:
                expanded |= SYNONYMS[token] - tokens
        return expanded

    def _score_tool(
        self,
        query_tokens: set[str],
        synonym_tokens: set[str],
        st: ScoredTool,
    ) -> tuple[float, list[str]]:
        """Score a single tool against query. Returns (score, matched_reasons)."""
        score = 0.0
        matched = []
        for token in query_tokens:
            if token in st.name_tokens:
                score += 3.0
                matched.append(f"name:{token}")
            if token in st.desc_tokens:
                score += 1.5
                matched.append(f"desc:{token}")
            if token in st.param_tokens:
                score += 1.0
            if token in st.server_tokens:
                score += 0.5
            # Substring match bonus for name tokens
            for nt in st.name_tokens:
                if len(token) >= 3 and (token in nt or nt in token) and token != nt:
                    score += 0.8
                    break
        # Synonym matches at reduced weight
        for token in synonym_tokens:
            if token in st.name_tokens:
                score += 1.5
                matched.append(f"synonym:{token}")
            elif token in st.desc_tokens:
                score += 0.7
            elif token in st.all_tokens:
                score += 0.3
        # Normalize by query length
        total_tokens = len(query_tokens) + len(synonym_tokens) * 0.5
        if total_tokens > 0:
            score /= total_tokens
        return score, matched

    def score(
        self,
        query: str,
        max_results: int = 10,
        category: str | None = None,
    ) -> list[dict]:
        """Score all tools against query. Returns ranked list of dicts."""
        self.build_index()
        query_tokens = self.tokenize(query)
        if not query_tokens:
            return []
        synonym_tokens = self._expand_synonyms(query_tokens)

        results = []
        for st in self._index:
            # Category filter
            if category and category in TOOL_CATEGORIES:
                cat_prefixes = TOOL_CATEGORIES[category]
                if not any(st.tool.name.startswith(p) or p in st.tool.name
                           for p in cat_prefixes):
                    continue
            score, matched = self._score_tool(query_tokens, synonym_tokens, st)
            if score > 0:
                # Deduplicate matched reasons
                seen = set()
                unique_matched = []
                for m in matched:
                    if m not in seen:
                        seen.add(m)
                        unique_matched.append(m)
                results.append({
                    "score": round(score, 2),
                    "server": st.tool.server_name,
                    "tool": st.tool.name,
                    "description": st.tool.description,
                    "why": ", ".join(unique_matched[:5]),
                })
        results.sort(key=lambda x: -x["score"])
        return results[:max_results]


# ---------------------------------------------------------------------------
# MVP-1: Workflow Engine
# ---------------------------------------------------------------------------

@dataclass
class WorkflowStep:
    """A single step in a workflow pattern."""
    description: str
    category: str
    required: bool = True


@dataclass
class WorkflowPattern:
    """A predefined multi-step workflow template."""
    name: str
    trigger_tokens: set[str]
    steps: list[WorkflowStep]
    description: str


WORKFLOW_PATTERNS = [
    WorkflowPattern(
        name="content_creation",
        trigger_tokens={"create", "generate", "write", "blog", "post",
                        "story", "content", "article", "prompt"},
        steps=[
            WorkflowStep("Analyze the topic or source material", "analysis"),
            WorkflowStep("Generate a content brief", "analysis"),
            WorkflowStep("Generate the content prompt", "content_text"),
            WorkflowStep("Validate the generated prompt", "quality"),
            WorkflowStep("Store result in memory", "memory"),
        ],
        description="Content creation pipeline: analyze, brief, generate, validate, store",
    ),
    WorkflowPattern(
        name="video_production",
        trigger_tokens={"video", "film", "movie", "clip", "shot", "cinematic"},
        steps=[
            WorkflowStep("Create story beats or scene template", "content_narrative"),
            WorkflowStep("Generate shot list", "content_video"),
            WorkflowStep("Convert scene to video prompt", "content_video"),
            WorkflowStep("Format for target platform", "content_video"),
        ],
        description="Video pipeline: story beats, shot list, video prompt, platform format",
    ),
    WorkflowPattern(
        name="image_generation",
        trigger_tokens={"image", "picture", "photo", "visual", "illustration"},
        steps=[
            WorkflowStep("Generate image prompt from scene or description", "content_image"),
            WorkflowStep("Format for target image platform", "content_image"),
            WorkflowStep("Generate style variations", "content_image"),
        ],
        description="Image pipeline: generate prompt, format for platform, create variations",
    ),
    WorkflowPattern(
        name="music_creation",
        trigger_tokens={"music", "audio", "song", "sound", "suno"},
        steps=[
            WorkflowStep("Analyze music intent and style", "content_music"),
            WorkflowStep("Generate music prompt", "content_music"),
            WorkflowStep("Format for audio platform", "content_music"),
        ],
        description="Music pipeline: analyze intent, generate prompt, format for platform",
    ),
    WorkflowPattern(
        name="agent_communication",
        trigger_tokens={"message", "nelly", "send", "communicate", "agent",
                        "tell", "ping"},
        steps=[
            WorkflowStep("Discover available agents", "messaging"),
            WorkflowStep("Send the message", "messaging"),
            WorkflowStep("Check delivery status", "messaging"),
            WorkflowStep("Poll for reply", "messaging"),
            WorkflowStep("Acknowledge reply", "messaging"),
        ],
        description="Agent messaging: discover, send, track, poll, acknowledge",
    ),
    WorkflowPattern(
        name="knowledge_management",
        trigger_tokens={"remember", "store", "recall", "knowledge", "memory",
                        "fact", "learn", "entity"},
        steps=[
            WorkflowStep("Search existing memories", "memory"),
            WorkflowStep("Create entity if needed", "memory"),
            WorkflowStep("Store the new memory", "memory"),
            WorkflowStep("Create relationships if applicable", "memory"),
        ],
        description="Knowledge storage: search existing, create entity, store, relate",
    ),
    WorkflowPattern(
        name="mcp_server_development",
        trigger_tokens={"build", "mcp", "server", "pattern", "tool"},
        steps=[
            WorkflowStep("Analyze source logs or patterns", "mcp_building"),
            WorkflowStep("Define and score patterns", "mcp_building"),
            WorkflowStep("Generate MCP server code", "mcp_building"),
            WorkflowStep("Validate the generated server", "quality"),
            WorkflowStep("Generate documentation", "documentation"),
        ],
        description="MCP server building: analyze, define patterns, generate, validate, document",
    ),
    WorkflowPattern(
        name="project_showcase",
        trigger_tokens={"showcase", "demo", "present", "portfolio", "exhibit"},
        steps=[
            WorkflowStep("Initialize showcase structure", "showcase"),
            WorkflowStep("Extract project content", "showcase"),
            WorkflowStep("Generate interactive demo", "showcase"),
            WorkflowStep("Validate for security leaks", "showcase"),
        ],
        description="Showcase pipeline: init, extract, generate demo, security scan",
    ),
    WorkflowPattern(
        name="documentation_generation",
        trigger_tokens={"document", "manual", "docs", "readme", "documentation"},
        steps=[
            WorkflowStep("Analyze project structure", "documentation"),
            WorkflowStep("Initialize manual", "documentation"),
            WorkflowStep("Generate sections", "documentation"),
            WorkflowStep("Build complete manual", "documentation"),
        ],
        description="Documentation pipeline: analyze, init, generate sections, build",
    ),
    WorkflowPattern(
        name="task_automation",
        trigger_tokens={"automate", "loop", "batch", "schedule", "repeat",
                        "monitor", "queue"},
        steps=[
            WorkflowStep("Add task to queue", "automation"),
            WorkflowStep("Run the task loop", "automation"),
            WorkflowStep("Schedule follow-up check", "follow_up"),
            WorkflowStep("Monitor loop metrics", "automation"),
        ],
        description="Task automation: queue task, run loop, schedule follow-up, monitor",
    ),
    WorkflowPattern(
        name="session_handover",
        trigger_tokens={"handover", "session", "continuity", "resume"},
        steps=[
            WorkflowStep("Summarize session to memory", "memory"),
            WorkflowStep("Generate handover document", "handover"),
            WorkflowStep("Store key decisions", "memory"),
        ],
        description="Session handover: summarize to memory, generate doc, store decisions",
    ),
]


class WorkflowEngine:
    """Pattern-based workflow composer."""

    def __init__(self, scorer: ToolScorer):
        self.scorer = scorer

    def _match_patterns(
        self, tokens: set[str]
    ) -> list[tuple[WorkflowPattern, float]]:
        """Score each workflow pattern against query tokens."""
        matches = []
        for pattern in WORKFLOW_PATTERNS:
            overlap = tokens & pattern.trigger_tokens
            if overlap:
                score = len(overlap) / len(pattern.trigger_tokens)
                matches.append((pattern, score))
        return sorted(matches, key=lambda x: -x[1])

    def _resolve_steps(
        self, pattern: WorkflowPattern, query: str
    ) -> list[dict]:
        """Resolve each workflow step to a concrete tool."""
        steps = []
        for i, step in enumerate(pattern.steps, 1):
            # Use step description + original query for tool scoring
            step_query = f"{query} {step.description}"
            candidates = self.scorer.score(
                step_query, max_results=1, category=step.category
            )
            step_entry = {
                "step": i,
                "action": step.description,
                "category": step.category,
            }
            if candidates:
                best = candidates[0]
                step_entry["server"] = best["server"]
                step_entry["tool"] = best["tool"]
                step_entry["tool_description"] = best["description"]
            else:
                step_entry["tool"] = "(no matching tool found)"
            steps.append(step_entry)
        return steps

    def _fallback_workflow(self, query: str, max_steps: int) -> dict:
        """Fallback when no workflow pattern matches: use top-N scored tools."""
        tools = self.scorer.score(query, max_results=max_steps)
        steps = []
        for i, tool in enumerate(tools, 1):
            steps.append({
                "step": i,
                "action": f"Use {tool['tool']}",
                "server": tool["server"],
                "tool": tool["tool"],
                "tool_description": tool["description"],
            })
        return {
            "task": query,
            "matched_workflow": "(none — showing top-ranked tools)",
            "confidence": 0.0,
            "steps": steps,
            "notes": "No workflow pattern matched. Showing top-ranked individual tools.",
        }

    def suggest(self, query: str, max_steps: int = 5) -> dict:
        """Suggest a workflow for the given task description."""
        tokens = ToolScorer.tokenize(query)
        if not tokens:
            return {"task": query, "error": "Could not parse any meaningful tokens from the query."}

        matches = self._match_patterns(tokens)

        if not matches or matches[0][1] < 0.15:
            return self._fallback_workflow(query, max_steps)

        best_pattern, confidence = matches[0]
        steps = self._resolve_steps(best_pattern, query)

        # Trim to max_steps
        if len(steps) > max_steps:
            steps = steps[:max_steps]

        return {
            "task": query,
            "matched_workflow": best_pattern.name,
            "workflow_description": best_pattern.description,
            "confidence": round(confidence, 2),
            "steps": steps,
            "notes": "Tools are advisory — call them yourself via MCP. "
                     "The meta-router does not proxy tool calls.",
        }


# ---------------------------------------------------------------------------
# MVP-2: Context-Aware Routing
# ---------------------------------------------------------------------------

TOOL_SUCCESSIONS: dict[str, list[str]] = {
    # Messaging flow
    "comm_send": ["comm_message_status", "comm_poll"],
    "comm_poll": ["comm_ack"],
    "comm_discover_agents": ["comm_send"],
    # Memory flow
    "memory_search": ["memory_store", "memory_add_entity"],
    "memory_store": ["memory_relate", "memory_recall"],
    "memory_add_entity": ["memory_store", "memory_relate"],
    "memory_recall": ["memory_verify", "memory_store"],
    # Content analysis → generation
    "analyze_content": ["generate_content_brief", "score_content_potential"],
    "generate_content_brief": ["generate_post_prompt", "generate_blog_prompt",
                               "generate_story_prompt"],
    # Video pipeline
    "define_story_beats": ["generate_shot_list", "create_scene_template"],
    "generate_shot_list": ["scene_to_video_prompt"],
    "scene_to_video_prompt": ["format_video_prompt"],
    # Image pipeline
    "generate_image_prompt": ["format_image_prompt", "generate_image_variations"],
    "scene_to_image_prompt": ["format_image_prompt"],
    # Music pipeline
    "analyze_music_intent": ["generate_music_prompt"],
    "generate_music_prompt": ["format_music_prompt"],
    # Showcase pipeline
    "init_showcase": ["extract_content"],
    "extract_content": ["generate_demo"],
    "generate_demo": ["validate_showcase"],
    # Documentation pipeline
    "analyze_project": ["init_manual"],
    "init_manual": ["generate_section"],
    "generate_section": ["build_manual"],
    # MCP building pipeline
    "get_log_content": ["define_pattern"],
    "define_pattern": ["score_patterns"],
    "score_patterns": ["generate_mcp"],
    "generate_mcp": ["validate_mcp"],
    # Quality
    "check_server": ["suggest_fixes"],
    # Automation
    "add_task": ["run_loop"],
    "run_loop": ["check_status", "get_loop_metrics"],
    "loop_schedule": ["loop_check", "loop_dashboard"],
    # Session
    "memory_summarize_session": ["generate_handover"],
    "generate_handover": ["session_resume"],
    # Context glue
    "create_scenario": ["compose_scenarios"],
    "assemble_context": ["create_scenario"],
    # Validation
    "validate_prompt": ["execute_prompt"],
}


@dataclass
class ContextTracker:
    """Tracks session context for context-aware routing."""
    task_summary: str = ""
    tools_used: list[str] = field(default_factory=list)
    last_updated: str = ""

    def update(self, task_summary: str, tools_used: list[str] | None = None) -> None:
        from datetime import datetime, timezone
        self.task_summary = task_summary
        if tools_used:
            for t in tools_used:
                if t not in self.tools_used:
                    self.tools_used.append(t)
        self.last_updated = datetime.now(timezone.utc).isoformat()

    def record_tool(self, tool_name: str) -> None:
        if tool_name not in self.tools_used:
            self.tools_used.append(tool_name)

    def clear(self) -> None:
        self.task_summary = ""
        self.tools_used.clear()
        self.last_updated = ""

    def to_dict(self) -> dict:
        return {
            "task_summary": self.task_summary,
            "tools_used": list(self.tools_used),
            "tools_used_count": len(self.tools_used),
            "last_updated": self.last_updated,
        }


class MCPRouter:
    """Discovers and indexes MCP servers from a config file."""

    DEFAULT_CONFIG = ".mcp.json"

    def __init__(self, config_path: str | None = None):
        self._explicit_path = config_path
        self.servers: dict[str, ServerInfo] = {}
        self._discovered = False

    @property
    def config_path(self) -> str:
        """Resolve config path fresh each time (env var may change)."""
        return self._explicit_path or os.environ.get(
            "MCP_ROUTER_CONFIG", self.DEFAULT_CONFIG
        )

    def load_config(self) -> dict:
        """Load MCP server configurations from JSON file."""
        path = Path(self.config_path)
        if not path.exists():
            logger.warning(f"Config file not found: {self.config_path}")
            return {}

        with open(path) as f:
            data = json.load(f)

        return data.get("mcpServers", {})

    @staticmethod
    def _is_inside_wsl() -> bool:
        """Detect if we're running inside WSL."""
        try:
            return "microsoft" in Path("/proc/version").read_text().lower()
        except Exception:
            return False

    @staticmethod
    def _translate_wsl_command(
        command: str, args: list[str]
    ) -> tuple[str, list[str]]:
        """Translate a WSL launch command to a direct bash command.

        When running inside WSL, configs like:
          command: "wsl", args: ["-d", "Nelly", "-e", "bash", "-c", "actual cmd"]
        become:
          command: "bash", args: ["-c", "actual cmd"]
        """
        if command != "wsl":
            return command, args

        # Find -c flag and extract the shell command after it
        try:
            c_idx = args.index("-c")
            shell_cmd = args[c_idx + 1] if c_idx + 1 < len(args) else None
        except ValueError:
            return command, args

        if shell_cmd:
            return "bash", ["-c", shell_cmd]
        return command, args

    async def discover_server(self, name: str, config: dict) -> ServerInfo:
        """Connect to a single MCP server and discover its capabilities."""
        info = ServerInfo(name=name, config=config)

        command = config.get("command", "")
        args = config.get("args", [])
        env_overrides = config.get("env", {})

        # If running inside WSL, translate wsl commands to direct bash
        if self._is_inside_wsl() and command == "wsl":
            command, args = self._translate_wsl_command(command, args)
            logger.info(f"[{name}] WSL translation: bash -c {args[-1][:80]}...")

        # Merge environment
        env = {**os.environ, **env_overrides}

        try:
            server_params = StdioServerParameters(
                command=command,
                args=args,
                env=env,
            )

            async with stdio_client(server_params) as (read, write):
                async with ClientSession(read, write) as session:
                    # Initialize
                    result = await asyncio.wait_for(
                        session.initialize(), timeout=30.0
                    )

                    info.protocol_version = getattr(
                        result, "protocolVersion", ""
                    )
                    server_info = getattr(result, "serverInfo", None)
                    if server_info:
                        info.server_version = getattr(server_info, "version", "")
                    info.instructions = getattr(result, "instructions", "") or ""
                    caps = getattr(result, "capabilities", None)
                    if caps:
                        info.capabilities = {
                            "tools": getattr(caps, "tools", None) is not None,
                            "prompts": getattr(caps, "prompts", None) is not None,
                            "resources": getattr(caps, "resources", None) is not None,
                        }

                    # Discover tools
                    if info.capabilities.get("tools"):
                        try:
                            tools_result = await asyncio.wait_for(
                                session.list_tools(), timeout=15.0
                            )
                            for tool in tools_result.tools:
                                # Convert annotations to plain dict
                                raw_ann = getattr(tool, "annotations", None)
                                if raw_ann and hasattr(raw_ann, "model_dump"):
                                    ann = raw_ann.model_dump(exclude_none=True)
                                elif isinstance(raw_ann, dict):
                                    ann = raw_ann
                                else:
                                    ann = {}
                                info.tools.append(
                                    ToolInfo(
                                        name=tool.name,
                                        description=getattr(tool, "description", "") or "",
                                        input_schema=getattr(tool, "inputSchema", {}) or {},
                                        annotations=ann,
                                        server_name=name,
                                    )
                                )
                        except Exception as e:
                            logger.warning(f"[{name}] tools/list failed: {e}")

                    # Discover prompts
                    if info.capabilities.get("prompts"):
                        try:
                            prompts_result = await asyncio.wait_for(
                                session.list_prompts(), timeout=15.0
                            )
                            for prompt in prompts_result.prompts:
                                info.prompts.append(
                                    PromptInfo(
                                        name=prompt.name,
                                        description=getattr(prompt, "description", "") or "",
                                        arguments=[
                                            {
                                                "name": a.name,
                                                "description": getattr(a, "description", ""),
                                                "required": getattr(a, "required", False),
                                            }
                                            for a in getattr(prompt, "arguments", []) or []
                                        ],
                                        server_name=name,
                                    )
                                )
                        except Exception as e:
                            logger.warning(f"[{name}] prompts/list failed: {e}")

                    # Discover resources
                    if info.capabilities.get("resources"):
                        try:
                            resources_result = await asyncio.wait_for(
                                session.list_resources(), timeout=15.0
                            )
                            for res in resources_result.resources:
                                info.resources.append(
                                    ResourceInfo(
                                        uri=str(res.uri),
                                        name=getattr(res, "name", "") or "",
                                        description=getattr(res, "description", "") or "",
                                        mime_type=getattr(res, "mimeType", "") or "",
                                        server_name=name,
                                    )
                                )
                        except Exception as e:
                            logger.warning(f"[{name}] resources/list failed: {e}")

                    info.discovered = True
                    from datetime import datetime, timezone
                    info.last_discovered_at = datetime.now(timezone.utc).isoformat()
                    logger.info(
                        f"[{name}] Discovered: {len(info.tools)} tools, "
                        f"{len(info.prompts)} prompts, {len(info.resources)} resources"
                    )

        except asyncio.TimeoutError:
            info.error = "Connection timed out (30s)"
            logger.error(f"[{name}] Timeout during discovery")
        except FileNotFoundError:
            info.error = f"Command not found: {command}"
            logger.error(f"[{name}] {info.error}")
        except Exception as e:
            info.error = str(e)
            logger.error(f"[{name}] Discovery failed: {e}")

        return info

    async def discover_all(self, force: bool = False) -> None:
        """Discover all configured MCP servers."""
        if self._discovered and not force:
            return

        configs = self.load_config()
        if not configs:
            logger.warning("No MCP servers found in config")
            return

        # Exclude self from discovery
        exclude = {"mcp-router"}

        # Discover servers concurrently (max 4 at a time to avoid resource issues)
        semaphore = asyncio.Semaphore(4)

        async def bounded_discover(name: str, config: dict) -> tuple[str, ServerInfo]:
            async with semaphore:
                return name, await self.discover_server(name, config)

        tasks = [
            bounded_discover(name, config)
            for name, config in configs.items()
            if name not in exclude
        ]

        results = await asyncio.gather(*tasks, return_exceptions=True)

        for result in results:
            if isinstance(result, Exception):
                logger.error(f"Discovery task failed: {result}")
                continue
            name, info = result
            self.servers[name] = info

        self._discovered = True
        total_tools = sum(len(s.tools) for s in self.servers.values())
        logger.info(
            f"Discovery complete: {len(self.servers)} servers, {total_tools} tools"
        )

    async def rediscover_server(self, name: str) -> ServerInfo:
        """Re-discover a single server by name.

        Looks up the server config from .mcp.json, re-runs discovery,
        and replaces the entry in self.servers.

        Raises KeyError if server name not found in config file.
        """
        configs = self.load_config()
        if name not in configs:
            raise KeyError(f"Server '{name}' not found in config file")

        info = await self.discover_server(name, configs[name])
        self.servers[name] = info
        return info

    def diff_config(self) -> dict:
        """Compare current servers dict against config file.

        Returns dict with added, removed, unchanged server name lists.
        """
        configs = self.load_config()
        config_names = set(configs.keys()) - {"mcp-router"}
        current_names = set(self.servers.keys())

        return {
            "added": sorted(config_names - current_names),
            "removed": sorted(current_names - config_names),
            "unchanged": sorted(config_names & current_names),
            "config_path": self.config_path,
        }

    def remove_server(self, name: str) -> bool:
        """Remove a server from the in-memory registry.

        Returns True if removed, False if not found.
        """
        if name in self.servers:
            del self.servers[name]
            return True
        return False


# --- Create the FastMCP server and wire up components ---

router = MCPRouter()
scorer = ToolScorer(router)
workflow_engine = WorkflowEngine(scorer)
context = ContextTracker()

mcp = FastMCP(
    name="mcp-router",
    instructions="""MCP Meta-Router (Tool Compass) — use this server to discover what MCP servers
and tools are available in your environment.

WHEN TO USE:
- When you need to find which tool to use for a task
- When you want to know what MCP servers are configured
- When you need details about a specific server's capabilities
- Before calling an unfamiliar tool, to understand its purpose and schema

TOOLS:
- list_available_servers: Quick overview of all servers and their tool counts
- list_all_tools: Search across all tools by keyword
- describe_server: Deep-dive into a specific server's full capabilities
- refresh_discovery: Force re-discovery of all servers
- recommend_tools: Get ranked tool recommendations for a task description
- get_workflow: Get multi-step workflow suggestions using tools across servers
- update_context: Tell the router what you're working on (improves suggestions)
- suggest_next_tool: Get context-aware suggestion for what tool to use next
- get_context: View current session context state
- reload_server: Re-discover a single server (faster than full refresh)
- reload_config: Re-read .mcp.json and sync server list (picks up additions/removals)
- get_server_health: Show per-server health status and diagnostics

This server is read-only and advisory — it discovers but does not proxy tool calls.""",
)


@mcp.tool(
    annotations={"readOnlyHint": True, "idempotentHint": True, "openWorldHint": False}
)
async def list_available_servers() -> str:
    """List all configured MCP servers with a summary of their capabilities.

    Returns server names, tool counts, prompt counts, resource counts,
    whether they have instructions, and any discovery errors.
    Use this first to get an overview of what's available.
    """
    await router.discover_all()

    if not router.servers:
        return json.dumps({"error": "No MCP servers found in config", "config_path": router.config_path})

    servers = []
    for name, info in sorted(router.servers.items()):
        entry = {
            "name": name,
            "discovered": info.discovered,
            "tools_count": len(info.tools),
            "prompts_count": len(info.prompts),
            "resources_count": len(info.resources),
            "has_instructions": bool(info.instructions),
            "server_version": info.server_version,
        }
        if info.error:
            entry["error"] = info.error
        if info.instructions:
            # Include first 200 chars of instructions as preview
            entry["instructions_preview"] = info.instructions[:200]
        servers.append(entry)

    total_tools = sum(s["tools_count"] for s in servers)
    total_prompts = sum(s["prompts_count"] for s in servers)

    return json.dumps(
        {
            "config_path": router.config_path,
            "server_count": len(servers),
            "total_tools": total_tools,
            "total_prompts": total_prompts,
            "servers": servers,
        },
        indent=2,
    )


@mcp.tool(
    annotations={"readOnlyHint": True, "idempotentHint": True, "openWorldHint": False}
)
async def list_all_tools(keyword: str = "") -> str:
    """List all tools across all MCP servers, optionally filtered by keyword.

    Args:
        keyword: Optional search term to filter tools by name or description.
                 Case-insensitive. Leave empty to list all tools.

    Returns tools grouped by server, with name, description, and annotations.
    Use this when you know roughly what you need but not which server has it.
    """
    await router.discover_all()

    results = []
    kw = keyword.lower()

    for name, info in sorted(router.servers.items()):
        if not info.discovered:
            continue
        for tool in info.tools:
            if kw and kw not in tool.name.lower() and kw not in tool.description.lower():
                continue
            entry = {
                "server": name,
                "tool": tool.name,
                "description": tool.description,
            }
            if tool.annotations:
                entry["annotations"] = tool.annotations
            results.append(entry)

    return json.dumps(
        {
            "keyword": keyword or "(all)",
            "matches": len(results),
            "tools": results,
        },
        indent=2,
    )


@mcp.tool(
    annotations={"readOnlyHint": True, "idempotentHint": True, "openWorldHint": False}
)
async def describe_server(server_name: str) -> str:
    """Get full details about a specific MCP server's capabilities.

    Args:
        server_name: The name of the MCP server (as configured in .mcp.json).

    Returns complete information including all tools with their input schemas,
    all prompts with arguments, all resources, and the server's instructions.
    Use this for a deep-dive into what a specific server can do.
    """
    await router.discover_all()

    info = router.servers.get(server_name)
    if not info:
        available = sorted(router.servers.keys())
        return json.dumps(
            {
                "error": f"Server '{server_name}' not found",
                "available_servers": available,
            }
        )

    result = {
        "name": server_name,
        "discovered": info.discovered,
        "server_version": info.server_version,
        "protocol_version": info.protocol_version,
        "instructions": info.instructions or "(none)",
        "capabilities": info.capabilities,
        "tools": [
            {
                "name": t.name,
                "description": t.description,
                "input_schema": t.input_schema,
                "annotations": t.annotations,
            }
            for t in info.tools
        ],
        "prompts": [
            {
                "name": p.name,
                "description": p.description,
                "arguments": p.arguments,
            }
            for p in info.prompts
        ],
        "resources": [
            {
                "uri": r.uri,
                "name": r.name,
                "description": r.description,
                "mime_type": r.mime_type,
            }
            for r in info.resources
        ],
    }

    if info.error:
        result["error"] = info.error

    return json.dumps(result, indent=2)


@mcp.tool(
    annotations={"readOnlyHint": True, "idempotentHint": True, "openWorldHint": False}
)
async def refresh_discovery() -> str:
    """Force re-discovery of all MCP servers.

    Use this if servers have been added, removed, or updated since the last discovery.
    This clears the cache and reconnects to all configured servers.
    """
    router.servers.clear()
    router._discovered = False
    await router.discover_all(force=True)

    discovered = sum(1 for s in router.servers.values() if s.discovered)
    failed = sum(1 for s in router.servers.values() if s.error)
    total_tools = sum(len(s.tools) for s in router.servers.values())

    return json.dumps(
        {
            "status": "refresh complete",
            "servers_discovered": discovered,
            "servers_failed": failed,
            "total_tools": total_tools,
        }
    )


# ---------------------------------------------------------------------------
# MVP-1 Tools: Smart Routing
# ---------------------------------------------------------------------------


@mcp.tool(
    annotations={"readOnlyHint": True, "idempotentHint": True, "openWorldHint": False}
)
async def recommend_tools(task_description: str, max_results: int = 10) -> str:
    """Get ranked tool recommendations for a task description.

    Given a natural language description of what you want to do, returns
    a ranked list of relevant tools with scores and reasoning.

    Args:
        task_description: What you want to accomplish (e.g. "send a message to Nelly").
        max_results: Maximum number of recommendations to return (1-30, default 10).

    Use this when you have a task but don't know which tool(s) to use.
    """
    await router.discover_all()
    max_results = max(1, min(30, max_results))
    results = scorer.score(task_description, max_results=max_results)

    if not results:
        return json.dumps({
            "task": task_description,
            "results_count": 0,
            "recommendations": [],
            "note": "No matching tools found. Try broader or different keywords.",
        })

    for i, r in enumerate(results, 1):
        r["rank"] = i

    return json.dumps(
        {
            "task": task_description,
            "results_count": len(results),
            "recommendations": results,
        },
        indent=2,
    )


@mcp.tool(
    annotations={"readOnlyHint": True, "idempotentHint": True, "openWorldHint": False}
)
async def get_workflow(task_description: str, max_steps: int = 5) -> str:
    """Suggest a multi-step workflow using tools across servers.

    Given a task description, matches against known workflow patterns
    (content creation, video production, messaging, knowledge management, etc.)
    and returns an ordered sequence of tool calls to accomplish the task.

    Args:
        task_description: What you want to accomplish (e.g. "create a video about AI trends").
        max_steps: Maximum number of steps to suggest (1-10, default 5).

    Falls back to top-ranked individual tools if no workflow pattern matches.
    """
    await router.discover_all()
    max_steps = max(1, min(10, max_steps))
    result = workflow_engine.suggest(task_description, max_steps=max_steps)
    return json.dumps(result, indent=2)


# ---------------------------------------------------------------------------
# MVP-2 Tools: Context-Aware Routing
# ---------------------------------------------------------------------------


@mcp.tool(
    annotations={"readOnlyHint": False, "idempotentHint": True, "openWorldHint": False}
)
async def update_context(
    task_summary: str, tools_used: list[str] | None = None
) -> str:
    """Tell the router what you're currently working on.

    This improves suggest_next_tool recommendations by providing session context.
    Context is session-scoped (resets on server restart).

    Args:
        task_summary: Description of the current task (e.g. "Building a video about AI trends").
        tools_used: Optional list of tool names already used in this task.
    """
    context.update(task_summary, tools_used)
    return json.dumps({
        "status": "context updated",
        "context": context.to_dict(),
    }, indent=2)


@mcp.tool(
    annotations={"readOnlyHint": True, "idempotentHint": True, "openWorldHint": False}
)
async def suggest_next_tool(
    last_tool_used: str = "", max_results: int = 5
) -> str:
    """Suggest what tool to use next, based on context and tool succession patterns.

    Uses two signals:
    1. Tool succession map: known "after X, consider Y" patterns
    2. Context-based scoring: recommendations based on your current task summary

    Args:
        last_tool_used: The tool you just used (e.g. "define_story_beats").
        max_results: Maximum suggestions to return (1-10, default 5).

    Call update_context first for best results.
    """
    await router.discover_all()
    max_results = max(1, min(10, max_results))

    # Track the tool usage
    if last_tool_used:
        context.record_tool(last_tool_used)

    suggestions = []
    reasons = []

    # Signal 1: Direct succession
    successors = TOOL_SUCCESSIONS.get(last_tool_used, [])
    if successors:
        # Look up each successor's full info
        scorer.build_index()
        tool_lookup = {st.tool.name: st.tool for st in scorer._index}
        for succ_name in successors:
            if succ_name in tool_lookup:
                tool = tool_lookup[succ_name]
                suggestions.append({
                    "tool": succ_name,
                    "server": tool.server_name,
                    "description": tool.description,
                    "reason": f"succession: typically follows {last_tool_used}",
                    "source": "succession",
                })
        reasons.append(f"succession from {last_tool_used}")

    # Signal 2: Context-based scoring
    if context.task_summary:
        context_results = scorer.score(
            context.task_summary, max_results=max_results
        )
        # Filter out already-suggested tools and already-used tools
        suggested_names = {s["tool"] for s in suggestions}
        used_names = set(context.tools_used)
        for cr in context_results:
            if cr["tool"] not in suggested_names and cr["tool"] not in used_names:
                suggestions.append({
                    "tool": cr["tool"],
                    "server": cr["server"],
                    "description": cr["description"],
                    "reason": f"context match: {cr['why']}",
                    "source": "context",
                })
        reasons.append("context scoring")

    # Fallback: if no context and no succession, use last_tool_used as query
    if not suggestions and last_tool_used:
        fallback = scorer.score(last_tool_used.replace("_", " "), max_results=max_results)
        for fb in fallback:
            if fb["tool"] != last_tool_used:
                suggestions.append({
                    "tool": fb["tool"],
                    "server": fb["server"],
                    "description": fb["description"],
                    "reason": f"related to {last_tool_used}",
                    "source": "fallback",
                })
        reasons.append("keyword fallback")

    suggestions = suggestions[:max_results]

    return json.dumps({
        "last_tool_used": last_tool_used or "(none)",
        "has_context": bool(context.task_summary),
        "signals_used": reasons,
        "suggestions_count": len(suggestions),
        "suggestions": suggestions,
    }, indent=2)


@mcp.tool(
    annotations={"readOnlyHint": True, "idempotentHint": True, "openWorldHint": False}
)
async def get_context() -> str:
    """View the current session context.

    Returns the task summary, tools used so far, and last update time.
    Context is session-scoped and resets on server restart.
    """
    has_context = bool(context.task_summary)
    result = {
        "has_context": has_context,
        "context": context.to_dict(),
    }
    if not has_context:
        result["hint"] = "Call update_context(task_summary='...') to set session context."
    return json.dumps(result, indent=2)


# ---------------------------------------------------------------------------
# MVP-3 Tools: Dynamic Tool Loading
# ---------------------------------------------------------------------------


@mcp.tool(
    annotations={"readOnlyHint": False, "idempotentHint": True, "openWorldHint": False}
)
async def reload_server(server_name: str) -> str:
    """Re-discover a single MCP server without refreshing all servers.

    Useful when a specific server was restarted, updated, or you want to
    check if it has new tools. Much faster than refresh_discovery() when
    you know which server changed.

    Args:
        server_name: The name of the server to re-discover (as in .mcp.json).
    """
    await router.discover_all()

    try:
        info = await router.rediscover_server(server_name)
    except KeyError:
        configs = router.load_config()
        available = sorted(k for k in configs.keys() if k != "mcp-router")
        return json.dumps({
            "error": f"Server '{server_name}' not found in config",
            "available_servers": available,
        })

    result = {
        "status": "reload complete",
        "server": server_name,
        "discovered": info.discovered,
        "tools_count": len(info.tools),
        "prompts_count": len(info.prompts),
        "resources_count": len(info.resources),
        "last_discovered_at": info.last_discovered_at,
    }
    if info.error:
        result["error"] = info.error

    return json.dumps(result, indent=2)


@mcp.tool(
    annotations={"readOnlyHint": False, "idempotentHint": True, "openWorldHint": False}
)
async def reload_config() -> str:
    """Re-read the .mcp.json config and sync the server list.

    Detects servers added to or removed from the config since last discovery.
    New servers are discovered automatically. Removed servers are unloaded
    from the in-memory registry.

    Use this after editing .mcp.json to pick up changes without restarting.
    """
    await router.discover_all()

    diff = router.diff_config()

    # Discover new servers
    newly_discovered = []
    configs = router.load_config()
    for name in diff["added"]:
        info = await router.discover_server(name, configs[name])
        router.servers[name] = info
        newly_discovered.append({
            "name": name,
            "discovered": info.discovered,
            "tools_count": len(info.tools),
            "error": info.error or None,
        })

    # Remove servers no longer in config
    removed = []
    for name in diff["removed"]:
        router.remove_server(name)
        removed.append(name)

    total_tools = sum(len(s.tools) for s in router.servers.values())

    return json.dumps({
        "status": "config reloaded",
        "config_path": diff["config_path"],
        "servers_added": newly_discovered,
        "servers_removed": removed,
        "servers_unchanged": len(diff["unchanged"]),
        "total_servers": len(router.servers),
        "total_tools": total_tools,
    }, indent=2)


@mcp.tool(
    annotations={"readOnlyHint": True, "idempotentHint": True, "openWorldHint": False}
)
async def get_server_health() -> str:
    """Show per-server health status including discovery state and timing.

    Returns each server's discovery status, tool count, last refresh time,
    and any errors. Use this to diagnose connection issues or check
    if servers need re-discovery.
    """
    await router.discover_all()

    servers = []
    for name, info in sorted(router.servers.items()):
        entry = {
            "name": name,
            "status": "ok" if info.discovered and not info.error else
                      "error" if info.error else "not_discovered",
            "discovered": info.discovered,
            "tools_count": len(info.tools),
            "prompts_count": len(info.prompts),
            "resources_count": len(info.resources),
            "last_discovered_at": info.last_discovered_at or "(never)",
            "server_version": info.server_version,
        }
        if info.error:
            entry["error"] = info.error
        servers.append(entry)

    ok_count = sum(1 for s in servers if s["status"] == "ok")
    error_count = sum(1 for s in servers if s["status"] == "error")

    return json.dumps({
        "server_count": len(servers),
        "healthy": ok_count,
        "unhealthy": error_count,
        "servers": servers,
    }, indent=2)


if __name__ == "__main__":
    mcp.run()
