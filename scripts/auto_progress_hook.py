"""Milestone step & compaction hook for Antigravity (PreInvocation) and Claude Code (UserPromptSubmit/PreCompact)."""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
CLI_PATH = Path(__file__).resolve().parent / "progress_cli.py"
DEFAULT_STEP_INTERVAL = 60
PROGRESS_CMD_RE = re.compile(
    r"(?:task_helper\.py|progress_cli\.py)\s+(?:add|complete|rollover)\b",
    re.IGNORECASE,
)


def load_step_interval() -> int:
    raw_env = os.environ.get("AUTO_PROGRESS_STEP_INTERVAL", "").strip()
    if raw_env.isdigit() and int(raw_env) > 0:
        return int(raw_env)
    for cfg in (
        PLUGIN_ROOT / "progress.local.json",
        Path.home() / ".gemini" / "config" / "progress.local.json",
    ):
        if cfg.is_file():
            try:
                data = json.loads(cfg.read_text(encoding="utf-8-sig"))
                val = int(data.get("stepInterval", 0))
                if val > 0:
                    return val
            except (OSError, ValueError, TypeError, json.JSONDecodeError):
                continue
    return DEFAULT_STEP_INTERVAL


def state_file_for(payload: dict) -> Path:
    artifact_dir = str(payload.get("artifactDirectoryPath") or "").strip()
    if artifact_dir:
        return Path(artifact_dir) / "scratch" / ".auto_progress_state.json"
    return Path(tempfile.gettempdir()) / "auto_progress_hook_state.json"


def load_state(path: Path, conv_id: str) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        entry = data.get(conv_id) if isinstance(data, dict) else None
        if isinstance(entry, dict):
            return {
                "lastLoggedStep": int(entry.get("lastLoggedStep", 0)),
                "lastPromptedStep": int(entry.get("lastPromptedStep", 0)),
                "lastCheckpointCount": int(entry.get("lastCheckpointCount", 0)),
            }
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        pass
    return {"lastLoggedStep": 0, "lastPromptedStep": 0, "lastCheckpointCount": 0}


def save_state(path: Path, conv_id: str, entry: dict) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        data = {}
        if path.is_file():
            try:
                loaded = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    data = loaded
            except (OSError, json.JSONDecodeError):
                data = {}
        data[conv_id] = entry
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(path)
    except OSError:
        pass


def scan_transcript(transcript_path: str) -> tuple[int, int, int]:
    """Return (last_logged_step, checkpoint_count, total_lines)."""
    if not transcript_path:
        return 0, 0, 0
    path = Path(transcript_path)
    if not path.is_file():
        return 0, 0, 0

    last_logged = 0
    checkpoints = 0
    line_count = 0
    try:
        with path.open("r", encoding="utf-8", errors="replace") as fh:
            for line in fh:
                line_count += 1
                has_cp = '"CHECKPOINT"' in line
                has_prog = (
                    "task_helper.py" in line
                    or "progress_cli.py" in line
                    or "/progress" in line
                    or "#progress" in line
                )
                if not has_cp and not has_prog:
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if not isinstance(obj, dict):
                    continue
                step_idx = int(obj.get("step_index") or 0)
                if obj.get("type") == "CHECKPOINT":
                    checkpoints += 1
                    continue
                if obj.get("type") == "USER_INPUT":
                    content = str(obj.get("content") or "").lstrip().lower()
                    if content.startswith("/progress") or content.startswith("#progress"):
                        last_logged = max(last_logged, step_idx)
                    continue
                if obj.get("type") == "PLANNER_RESPONSE" and PROGRESS_CMD_RE.search(line):
                    last_logged = max(last_logged, step_idx)
    except OSError:
        return 0, 0, 0
    return last_logged, checkpoints, line_count


def build_nudge_message(step_delta: int, compacted: bool) -> str:
    reason = "刚刚经历过上下文压缩" if compacted else f"距上次核对进度已新推进 {step_delta} 步"
    cli = str(CLI_PATH).replace("\\", "/")
    return (
        f"[Auto-Progress 里程碑核对] 本会话{reason}。请在本轮回答用户的同时静默判断：\n"
        f"1. 是否有明确完成的待办、或用户刚拍板的新增/不再执行事项值得留痕？如有，请调用 "
        f"`python \"{cli}\" status` / `complete` / `add` / `add --stop` 更新，并在回复末尾用一句话简要带过。\n"
        f"2. 若这段对话仅是普通闲聊、问答或无需入账的零碎探讨，请直接忽略本提醒，不要强行记入流水账。"
    )


def handle_antigravity(payload: dict) -> dict:
    if int(payload.get("invocationNum", 0)) != 0:
        return {}
    conv_id = str(payload.get("conversationId") or "default")
    initial_steps = max(0, int(payload.get("initialNumSteps") or 0))
    last_input = str(payload.get("lastUserInput") or "").lstrip().lower()
    state_path = state_file_for(payload)
    state = load_state(state_path, conv_id)

    # Handle rewind cleanly by clamping stale watermarks.
    if initial_steps < state["lastLoggedStep"]:
        state["lastLoggedStep"] = initial_steps
    if initial_steps < state["lastPromptedStep"]:
        state["lastPromptedStep"] = initial_steps

    tx_logged, cp_count, _ = scan_transcript(str(payload.get("transcriptPath") or ""))
    state["lastLoggedStep"] = max(state["lastLoggedStep"], min(tx_logged, initial_steps))

    if last_input.startswith("/progress") or last_input.startswith("#progress"):
        state["lastLoggedStep"] = max(state["lastLoggedStep"], initial_steps)
        state["lastCheckpointCount"] = cp_count
        save_state(state_path, conv_id, state)
        return {}

    interval = load_step_interval()
    baseline = max(state["lastLoggedStep"], state["lastPromptedStep"])
    step_delta = initial_steps - baseline
    compacted = cp_count > state["lastCheckpointCount"] and initial_steps > 0

    if compacted or step_delta >= interval:
        state["lastPromptedStep"] = initial_steps
        state["lastCheckpointCount"] = cp_count
        save_state(state_path, conv_id, state)
        return {
            "injectSteps": [
                {
                    "systemMessage": {
                        "systemMessage": build_nudge_message(step_delta, compacted),
                    }
                }
            ]
        }

    if tx_logged > 0 or cp_count != state["lastCheckpointCount"]:
        state["lastCheckpointCount"] = cp_count
        save_state(state_path, conv_id, state)
    return {}


def handle_claude_code(payload: dict) -> dict:
    event = str(payload.get("hook_event_name") or "")
    conv_id = str(payload.get("session_id") or "claude-default")
    state_path = state_file_for(payload)
    state = load_state(state_path, conv_id)
    tx_logged, _, line_count = scan_transcript(str(payload.get("transcript_path") or ""))
    interval = load_step_interval()

    if event == "PreCompact":
        state["lastPromptedStep"] = line_count
        save_state(state_path, conv_id, state)
        return {"systemMessage": build_nudge_message(0, True)}

    if event == "UserPromptSubmit":
        prompt = str(payload.get("prompt") or "").lstrip().lower()
        if prompt.startswith("/progress") or prompt.startswith("#progress"):
            state["lastLoggedStep"] = line_count
            save_state(state_path, conv_id, state)
            return {}
        baseline = max(state["lastLoggedStep"], state["lastPromptedStep"], tx_logged)
        delta = line_count - baseline
        if delta >= interval:
            state["lastPromptedStep"] = line_count
            save_state(state_path, conv_id, state)
            return {
                "hookSpecificOutput": {
                    "hookEventName": "UserPromptSubmit",
                    "additionalContext": build_nudge_message(delta, False),
                }
            }
    return {}


def main() -> int:
    try:
        raw = sys.stdin.read().strip()
        payload = json.loads(raw) if raw else {}
        if not isinstance(payload, dict):
            print("{}")
            return 0
        if "hook_event_name" in payload:
            out = handle_claude_code(payload)
        else:
            out = handle_antigravity(payload)
        print(json.dumps(out, ensure_ascii=False))
    except Exception:
        print("{}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
