# Auto Progress 协作规则

1. 用户在消息中显式使用 `/progress` 或 `#progress` 时，无论当前位于哪个工作区，都必须通过插件内置工具 `scripts/progress_cli.py` 将事项正式记入清单（`add` / `add --done` / `add --stop` / `complete`），并在回复中汇报最新进度统计。
2. 当 `[Auto-Progress 里程碑核对]` 提示出现时：
   - 对照当前清单中的待办项，若有已明确完成的条目则主动用 `complete` 打钩；
   - 若用户在本阶段明确拍板了新任务或决定不再推进某事项，按需补记（`add` / `add --stop`）；
   - 若期间仅是普通闲聊或技术问答，直接忽略提醒，不强行写入流水账。
