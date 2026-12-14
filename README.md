# agent-auto-progress

跨 Agent 的**自动化进度管理 & 里程碑工作日志插件**（支持 Antigravity 桌面版 / CLI、Claude Code，以及任意支持 `SKILL.md` 的 Agent 如 DeepSeek Harness / Codex / OpenCode）。

像“自动压缩（Auto-Compact）”一样，每当长对话推进固定步数（默认 **60 步**）或刚触发一次上下文压缩后，通过轻量钩子静默提醒 Agent 对照任务清单打钩或沉淀关键结论——零多余轮次、几乎零额外 Token 消耗、普通闲聊自动跳过不记流水账。

## 核心特性

1. **确定性里程碑刻度钩子（Antigravity & Claude Code）**
   - **Antigravity (`PreInvocation`)**：在每轮首调（`invocationNum == 0`）检查当前步数 `initialNumSteps` 与压缩 `CHECKPOINT` 计数；跨过步数间隔或刚压缩完时通过 `injectSteps` 静默注入简短 `systemMessage`，不破坏缓存前缀。
   - **Claude Code (`UserPromptSubmit` / `PreCompact`)**：内置 `.claude-plugin/plugin.json` 与 `hooks/hooks.json` 兼容入口。
   - **防重与清零**：中途只要执行过 `/progress` 或写日志命令，距离计数器自动重置。
2. **双轨自适应落盘（可移植、不泄漏个人配置）**
   - **回退模式（开箱即用）**：默认在当前项目根目录自动创建并维护 `WORKLOG.md`（支持 `## 今日待办`、`## 已完成`、`## 不再执行` 统计）。
   - **全局对接模式（本机增强）**：支持通过环境变量 `AUTO_PROGRESS_HELPER` 或不入库的 `progress.local.json` 挂载你自己的全局任务脚本（例如共享的 `task_helper.py`）。
3. **纯标准库 Python 实现**
   - 零第三方依赖，Windows / macOS / Linux 通用。

## 目录结构

```text
progress/
├── plugin.json                # Antigravity 原生插件清单
├── hooks.json                 # Antigravity 根级钩子 (PreInvocation)
├── .claude-plugin/plugin.json # Claude Code 插件清单
├── hooks/hooks.json           # Claude Code 钩子 (UserPromptSubmit / PreCompact)
├── rules/AGENTS.md            # 协作规范
├── skills/progress/SKILL.md   # 通用 /progress 技能说明书
└── scripts/
    ├── auto_progress_hook.py  # 步数/压缩里程碑检测钩子
    └── progress_cli.py        # 双轨任务与 WORKLOG.md 管理脚本
```

## 安装与使用

### 1. Antigravity（桌面版 / `agy` CLI）
直接将本仓库放入 `~/.gemini/config/plugins/progress/`，或使用 CLI 安装：
```bash
agy plugin install https://github.com/Fernweh2026/agent-auto-progress
```

### 2. Claude Code
```bash
claude plugin add https://github.com/Fernweh2026/agent-auto-progress
```

### 3. 其他支持 `SKILL.md` 的 Agent（DSH / Codex / OpenCode 等）
复制 `skills/progress/` 与 `scripts/progress_cli.py` 到对应 Agent 的技能目录即可手动调用 `/progress`（注：无 `hooks.json` 生命周期的引擎仅走手动与规则触发）。

## 自定义配置

可在插件目录旁创建 `progress.local.json`（已 `.gitignore`）或设置 `~/.gemini/config/progress.local.json`：

```json
{
  "taskHelperPath": "/path/to/your/task_helper.py",
  "stepInterval": 60
}
```

也支持环境变量覆盖：
- `AUTO_PROGRESS_STEP_INTERVAL`：自定义触发步数间隔（默认 `60`）
- `AUTO_PROGRESS_HELPER`：自定义外部任务管理脚本路径
- `AUTO_PROGRESS_WORKLOG`：自定义回退日志文件名/路径（默认当前仓库 `WORKLOG.md`）
