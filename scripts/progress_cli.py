"""Cross-agent progress & worklog CLI with dual-track global helper delegation and local WORKLOG.md fallback."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
TASK_LINE_RE = re.compile(r"^(\s*-\s*\[)([ xX])(\]\s+)(.*)$")
STOPPED_HEADING = "## 不再执行"
STOPPED_LINE_RE = re.compile(r"^\s*-\s+(?:\[[ xX\-]\]\s+)?(.*)$")
PROGRESS_RE = re.compile(r"^- 总任务数：.*$", re.MULTILINE)
UPDATED_RE = re.compile(r"^- 最后更新：.*$", re.MULTILINE)


def today_str() -> str:
    tz = dt.timezone(dt.timedelta(hours=8))
    return dt.datetime.now(tz).strftime("%Y-%m-%d")


def load_local_config() -> dict:
    """Load optional untracked local config for personal global task helper routing."""
    candidates = [
        PLUGIN_ROOT / "progress.local.json",
        Path.home() / ".gemini" / "config" / "progress.local.json",
    ]
    for path in candidates:
        if path.is_file():
            try:
                data = json.loads(path.read_text(encoding="utf-8-sig"))
                if isinstance(data, dict):
                    return data
            except (OSError, json.JSONDecodeError):
                continue
    return {}


def resolve_external_helper(config: dict) -> Path | None:
    """Return configured external task_helper.py if present on disk."""
    if "AUTO_PROGRESS_HELPER" in os.environ:
        raw = os.environ["AUTO_PROGRESS_HELPER"].strip()
        if raw.lower() in ("", "none", "off", "0"):
            return None
    else:
        raw = str(config.get("taskHelperPath", "")).strip()
    if not raw:
        return None
    helper = Path(raw).expanduser()
    return helper if helper.is_file() else None


def resolve_worklog_path(custom_file: Path | None) -> Path:
    """Resolve fallback WORKLOG.md inside --file, env var, repo root, or cwd."""
    if custom_file is not None:
        return custom_file.expanduser()
    env_file = os.environ.get("AUTO_PROGRESS_WORKLOG", "").strip()
    if env_file:
        return Path(env_file).expanduser()
    cur = Path.cwd().resolve()
    for parent in [cur, *cur.parents]:
        if (parent / ".git").exists() or (parent / ".agents").exists():
            return parent / "WORKLOG.md"
    return cur / "WORKLOG.md"


def ensure_worklog(path: Path, today: str) -> None:
    if path.exists():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    initial = "\n".join([
        "# WORKLOG",
        "",
        "> Auto-progress local fallback log. `[ ]` = todo, `[x]` = done.",
        "",
        "## 进度概览",
        "",
        "- 总任务数：0 | 已完成：0 | 待完成：0（0%）",
        f"- 最后更新：{today}",
        "",
        f"## 今日待办（{today}）",
        "",
        "- （暂无待办）",
        "",
        "## 已完成",
        "",
        "- （暂无）",
        "",
    ])
    path.write_text(initial, encoding="utf-8")


def parse_sections(
    lines: list[str],
) -> tuple[list[tuple[int, str]], list[tuple[int, str]], list[tuple[int, str]]]:
    pending: list[tuple[int, str]] = []
    completed: list[tuple[int, str]] = []
    stopped: list[tuple[int, str]] = []
    in_stopped = False

    for idx, line in enumerate(lines):
        stripped = line.strip()
        if stripped.startswith("## "):
            in_stopped = stripped.startswith(STOPPED_HEADING)
            continue
        if in_stopped:
            match = STOPPED_LINE_RE.match(line)
            if match:
                text = match.group(1).strip()
                if text and text != "（暂无）":
                    stopped.append((idx, text))
            continue
        match = TASK_LINE_RE.match(line)
        if not match:
            continue
        state, text = match.group(2), match.group(4).strip()
        if not text:
            continue
        if state.lower() == "x":
            completed.append((idx, text))
        else:
            pending.append((idx, text))
    return pending, completed, stopped


def refresh_progress(text: str, today: str) -> str:
    pending, completed, stopped = parse_sections(text.splitlines())
    total = len(pending) + len(completed)
    pct = round(len(completed) * 100 / total) if total else 0
    stopped_suffix = f" | 不再执行：{len(stopped)}" if stopped else ""
    progress_line = f"- 总任务数：{total} | 已完成：{len(completed)} | 待完成：{len(pending)}（{pct}%）{stopped_suffix}"
    updated_line = f"- 最后更新：{today}"
    if PROGRESS_RE.search(text):
        text = PROGRESS_RE.sub(progress_line, text, count=1)
    if UPDATED_RE.search(text):
        text = UPDATED_RE.sub(updated_line, text, count=1)
    return text if text.endswith("\n") else text + "\n"


def insert_under_section(
    lines: list[str], heading_prefix: str, entry: str, entry_re: re.Pattern[str]
) -> list[str]:
    out = list(lines)
    sec_start = None
    insert_at = None
    for idx, line in enumerate(out):
        stripped = line.strip()
        if sec_start is None:
            if stripped.startswith(heading_prefix):
                sec_start = idx
                insert_at = idx + 1
            continue
        if stripped.startswith("## "):
            break
        if entry_re.match(line):
            insert_at = idx + 1

    if sec_start is None:
        if out and out[-1].strip() != "":
            out.append("")
        out.extend([heading_prefix, "", entry])
        return out

    assert insert_at is not None
    while insert_at > sec_start + 1 and out[insert_at - 1].strip() == "":
        insert_at -= 1
    if insert_at == sec_start + 1:
        out.insert(insert_at, "")
        out.insert(insert_at + 1, entry)
    else:
        out.insert(insert_at, entry)
    return out


def cmd_status(path: Path) -> int:
    ensure_worklog(path, today_str())
    pending, completed, stopped = parse_sections(path.read_text(encoding="utf-8").splitlines())
    total = len(pending) + len(completed)
    pct = round(len(completed) * 100 / total) if total else 0
    stopped_note = f"，另有不再执行 {len(stopped)} 项" if stopped else ""
    print(f"任务文件: {path}")
    print(f"进度: {len(completed)}/{total} 已完成 ({pct}%), 剩余待办 {len(pending)} 项{stopped_note}")
    if pending:
        print("\n待办列表:")
        for idx, (_, item) in enumerate(pending, start=1):
            print(f"  {idx}. [ ] {item}")
    if stopped:
        print("\n不再执行列表:")
        for idx, (_, item) in enumerate(stopped, start=1):
            print(f"  {idx}. - {item}")
    return 0


def cmd_add(path: Path, item: str, today: str, done: bool = False, stopped: bool = False) -> int:
    ensure_worklog(path, today)
    lines = path.read_text(encoding="utf-8").splitlines()
    if stopped:
        entry = f"- {item.strip()}"
        lines = insert_under_section(lines, STOPPED_HEADING, entry, STOPPED_LINE_RE)
    else:
        mark = "x" if done else " "
        entry = f"- [{mark}] {item.strip()}"
        lines = insert_under_section(lines, "## 今日待办", entry, TASK_LINE_RE)
    path.write_text(refresh_progress("\n".join(lines), today), encoding="utf-8")
    print(f"Added task: {entry}")
    return cmd_status(path)


def cmd_complete(path: Path, query: str, today: str) -> int:
    ensure_worklog(path, today)
    lines = path.read_text(encoding="utf-8").splitlines()
    pending, _, _ = parse_sections(lines)
    if not pending:
        print("当前没有待办任务。")
        return 0
    target: tuple[int, str] | None = None
    if query.isdigit():
        pos = int(query) - 1
        if 0 <= pos < len(pending):
            target = pending[pos]
    else:
        matches = [(idx, txt) for idx, txt in pending if query.lower() in txt.lower()]
        if len(matches) == 1:
            target = matches[0]
        elif len(matches) > 1:
            print(f"匹配到多个任务，请提供更精确的关键词或编号: {[t for _, t in matches]}", file=sys.stderr)
            return 1
    if target is None:
        print(f"未找到匹配的待办任务: {query}", file=sys.stderr)
        return 1
    line_idx, task_text = target
    lines[line_idx] = f"- [x] {task_text}"
    path.write_text(refresh_progress("\n".join(lines), today), encoding="utf-8")
    print(f"Completed task: [x] {task_text}")
    return cmd_status(path)


def cmd_rollover(path: Path, today: str) -> int:
    ensure_worklog(path, today)
    pending, completed, stopped = parse_sections(path.read_text(encoding="utf-8").splitlines())
    out = [
        "# WORKLOG",
        "",
        "> Auto-progress local fallback log. `[ ]` = todo, `[x]` = done.",
        "",
        "## 进度概览",
        "",
        "- 总任务数：0 | 已完成：0 | 待完成：0（0%）",
        f"- 最后更新：{today}",
        "",
        f"## 今日待办（{today}）",
        "",
    ]
    out.extend(f"- [ ] {item}" for _, item in pending) if pending else out.append("- （暂无待办）")
    out.extend(["", "## 已完成", ""])
    out.extend(f"- [x] {item}" for _, item in completed) if completed else out.append("- （暂无）")
    if stopped:
        out.extend(["", STOPPED_HEADING, "", *(f"- {item}" for _, item in stopped)])
    path.write_text(refresh_progress("\n".join(out), today), encoding="utf-8")
    print(f"Rolled over {path.name} for {today}.")
    return cmd_status(path)


def main() -> int:
    config = load_local_config()
    external_helper = resolve_external_helper(config)
    if external_helper is not None:
        proc = subprocess.run([sys.executable, str(external_helper), *sys.argv[1:]])
        return proc.returncode

    parser = argparse.ArgumentParser(description="Portable dual-track progress and WORKLOG.md manager.")
    parser.add_argument("--file", type=Path, default=None, help="Override WORKLOG.md path.")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("status", help="Show progress and remaining tasks.")
    add_p = sub.add_parser("add", help="Add a task under 今日待办 or 不再执行.")
    add_p.add_argument("text")
    grp = add_p.add_mutually_exclusive_group()
    grp.add_argument("--done", action="store_true", help="Record directly as completed [x].")
    grp.add_argument("--stop", action="store_true", help="Record under 不再执行.")
    done_p = sub.add_parser("complete", help="Mark a task completed by index or keyword.")
    done_p.add_argument("query")
    sub.add_parser("rollover", help="Rebuild WORKLOG.md for today and refresh progress.")

    args = parser.parse_args()
    target = resolve_worklog_path(args.file)
    today = today_str()
    if args.command == "status":
        return cmd_status(target)
    if args.command == "add":
        return cmd_add(target, args.text, today, done=args.done, stopped=args.stop)
    if args.command == "complete":
        return cmd_complete(target, args.query, today)
    if args.command == "rollover":
        return cmd_rollover(target, today)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
