---
name: progress
description: >-
  Portable task & worklog manager with dual-track routing (configured personal
  task helper or workspace WORKLOG.md fallback). Trigger whenever the user
  includes /progress (or #progress), asks to check remaining tasks, add tasks,
  mark completed [x], record abandoned items (--stop), or when an Auto-Progress
  milestone nudge fires.
---

# `progress` 跨端任务与自动工作日志技能

无论当前位于哪个工作区或使用哪种 Agent，优先调用本插件自带的跨端脚本 `progress_cli.py`（它会自动检测本机全局任务脚本配置；若无配置则自动在当前工作区维护 `WORKLOG.md`）：

- **脚本路径查找顺序**（按当前实际存在者选用）：
  1. 本插件内：`SKILL.md` 向上两级的 `scripts/progress_cli.py`；
  2. 全局插件目录（Windows PowerShell）：`"$env:USERPROFILE\.gemini\config\plugins\progress\scripts\progress_cli.py"`（macOS / Linux：`~/.gemini/config/plugins/progress/scripts/progress_cli.py`）；
  3. 仅在存在 `scripts/task_helper.py` 的工作区内时，也可直接回退 `python scripts/task_helper.py`。

## 核心规则

1. **`/progress`（或 `#progress`）强制立项与闭环记录**：
   - 只要用户消息带有 `/progress` 或 `#progress`，无论是否在当前回合做完，都**必须**正式记入清单：
     - 仅登记暂不执行：`add "<任务描述>"`（记为 `- [ ]`）
     - 当场做完：`add --done "<任务描述>"`（记为 `- [x]`）
     - 明确放弃 / 不再推进：`add --stop "<任务与原因>"`（记入 `## 不再执行`）
2. **里程碑静默判定与完成打钩**：
   - 协助用户完成某项明确任务，或收到 `[Auto-Progress 里程碑核对]` 提示时，先运行 `status` 对照未完成条目：
   - 命中已有 `- [ ]` 条目则主动 `complete "<关键词或编号>"` 勾选；
   - 普通零碎闲聊或未达标探讨不要强行入账。
3. **常用命令**（把 `<SCRIPT>` 替换为上面查到的 `progress_cli.py` 路径）：
   - 查看进度与列表：`python "<SCRIPT>" status`
   - 新增待办：`python "<SCRIPT>" add "<任务描述>"`
   - 记录并直接完成：`python "<SCRIPT>" add --done "<任务描述>"`
   - 记录不再执行事项：`python "<SCRIPT>" add --stop "<任务与原因>"`
   - 完成打钩：`python "<SCRIPT>" complete "<关键词或编号>"`
   - 每日整理重排：`python "<SCRIPT>" rollover`

## 汇报规范

每次新增、止损或勾选后，用一句话汇报：**已记录/已勾选的条目** + **最新进度（已完成 X / 总计 Y，剩余 Z 项）**。
