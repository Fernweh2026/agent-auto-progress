# agent-auto-progress

> **白话版介绍：这是一个能像“自动压缩”一样，每干一段活就自动提醒 AI 帮你写工作日志、给待办打钩的轻量插件。**

### 它解决什么痛点？

平时跟 AI 聊长对话、写代码或者折腾电脑配置时，经常会遇到两个烦人的事：
- **干完活忘了留痕**：明明解决了好几个问题、甚至明确决定“某个方案不做了”，聊完一关窗口，过两天全忘了。
- **只靠提示词 AI 照样会忘**：就算你在规则里写了“做完记得更新待办清单”，只要对话拉长，AI 很容易顾着干活把这事抛在脑后。

### 它怎么工作？（简单 3 句话）

1. **按固定“距离”自动提醒，不靠 AI 自觉**
   就像上下文快满时会自动触发压缩一样，只要对话往前推进了 **60 步**（普通闲聊几十句才凑满，正经干活很快就会到），或者刚经历过一次**上下文压缩**，插件会在后台悄悄拍一下 AI：“该对照进度表盘点一下了。”
   *(如果你中途已经手动用过 `/progress` 记过账，计数器会自动清零重算，不会重复唠叨。)*
2. **只记正事，不给你灌流水账**
   AI 收到提醒后，会在回答你当前问题的同时顺手扫一眼你的清单：
   - 对得上的待办干完了 → 自动勾成 `[x]`；
   - 刚刚明确拍板新开或放弃的事项 → 记入待办或“不再执行”列表；
   - 如果这一段纯属闲聊或普通问答 → 直接跳过，什么都不写。
3. **几乎不烧额外 Token，开箱就能用**
   平时零干扰，触发时只在同一轮里顺手完成、不破坏缓存前缀也不多跑一轮废话。默认直接在当前项目生成 `WORKLOG.md` 当工作日志；如果你想对接自己维护的全局任务脚本（比如多 Agent 共用的任务总表），填一行本地配置即可无缝接管。

### 举个形象的例子：对话结束时，你的工作日志长什么样？

假设你下午和 AI 一起折腾了一个多小时的项目——修了一个鉴权 Bug、顺嘴问了句“HTTP 401 和 403 有什么区别”、又调研了旧版导出兼容后决定放弃改造，最后还约定明天补一份单测。

你不需要刻意去整理复盘。每到关键节点或压缩后，插件会静默提醒 AI 帮你把这轮对话“去噪提纯”，最后留在你项目里的 `WORKLOG.md` 就是下面这样一份**零废话、可直接当日报/交接单**的清爽记录（中间闲聊问的那句“401 和 403 的区别”会被自动过滤掉）：

```markdown
# WORKLOG

## 进度概览

- 总任务数：3 | 已完成：2 | 待完成：1（67%） | 不再执行：1
- 最后更新：2026-12-15

## 今日待办（2026-12-15）

- [ ] 为导出模块补充异常边界单元测试

## 已完成

- [x] 修复登录接口 Token 过期未刷新导致的 401 偶发报错
- [x] 排查线上打包构建缓慢问题（已锁定为重复依赖引发，清理 lockfile 后恢复）

## 不再执行

- 旧版 Excel 宏导出兼容方案：维护成本过高且仅剩极少历史数据依赖，确认不再投入改造。
```

**三眼就能看出重点**：进度百分比自动算好；还剩什么事一目了然；已经做完的打好了钩；连“**为什么当初决定不做了**”的上下文决策理由也稳稳留了下来，过一个月翻开照样秒懂。

**适用范围**：支持 **Antigravity**（桌面版 / `agy` CLI / TaroBird）与 **Claude Code** 的全自动刻度触发；同时附带标准 `SKILL.md` 与零依赖 Python 脚本，复制给 **DeepSeek Harness (DSH)**、**Codex**、**OpenCode** 等其他 Agent 也能直接手动 `/progress` 调用。

---

## 核心技术特性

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
