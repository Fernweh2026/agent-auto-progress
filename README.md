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

### 举个形象的例子

把一次长对话想象成**开车跑高速**，而这个插件就像**每隔 60 公里亮一次的电子里程碑路牌**：

1. **第 1～59 步（平时静音伴跑）**：
   你让 AI 帮忙查接口报错、改了几个文件、中间还顺嘴问了一句“这个报错和 HTTP 状态码 401 有啥区别”。前 59 步里插件全程安静待机，既不弹窗也不多费一句话。
2. **到达第 60 步（路牌亮起，或者刚触发一次上下文压缩）**：
   你刚拍板说“算了，旧版登录接口不兼容了，先不重构了，接下来帮我测一下导出功能吧”。就在 AI 准备接下你这句话的瞬间，插件后台悄悄给它递了一张小纸条：*“跑满 60 步啦，顺手核对下工作日志。”*
3. **AI 在同一轮回复里“顺手把账记好”**：
   AI 一边正常回答你并开始测导出功能，一边在后台悄悄把 `WORKLOG.md` 更新成这样：
   - `[x] 修复登录接口鉴权报错`（刚做完 → 自动打钩）
   - `- 旧版登录接口重构兼容：不再投入改造`（刚明确放弃 → 收进 `## 不再执行`）
   - 至于中间闲聊问的那句“401 状态码是什么意思” → 自动忽略，绝不污染工作表。
   - 最后在回复末尾顺带提一句：“已顺手更新工作日志（当前已完成 1 / 总计 2，不再执行 1 项）。”

如果接下来这 60 步你纯粹在和 AI 闲聊摸鱼，插件到第 60 步虽然也会照例递纸条，但 AI 扫一眼发现没有正经成果，就会直接无视纸条继续跟你聊，清单里干干净净一行也不会多。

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
