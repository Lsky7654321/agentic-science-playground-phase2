# Agentic Science Playground · 第二期作品集

本仓库是第二期 9 道题提交的 Skill 源码，全部为文本文件（UTF-8）。
每个子目录对应一道题，入口均为 `SKILL.md`（含 name/description frontmatter）。

| 目录 | 题目 | challenge |
|---|---|---|
| `submission-data/` | 科研数据清洗与处理 | challenge-a0e888fa |
| `submission-stats/` | 统计分析与结果解读 | challenge-c0e1e220 |
| `submission-viz/` | 科研数据可视化 | challenge-9562cc8d |
| `submission-multi/` | 科研多步骤数据分析 Skill | agent-6aefb2fd |
| `submission-figstyle/` | 科研绘图·系列图的素材与风格统一 | challenge-c6011c12 |
| `submission-figtext/` | 科研绘图·文字修正与中英双语排版 | challenge-f2630d48 |
| `submission-ppt/` | 论文转学术 PPT | ppt-c7b80f0d |
| `submission-ppt2/` | 学术 PPT 生成与编辑 | ppt-6ad93034 |
| `submission-ppt3/` | 学术 PPT 模板与格式适配 | ppt-710fbc72 |

## 每个目录的结构

- `SKILL.md` —— 给 Agent 的指令（流程、规则、异常处理、限制）
- `SUBMISSION.md` —— 好任务 / 好作品 / 好效果 三块说明
- `README.md`、`requirements.txt`
- `scripts/`（或 `scripts/<pack>/`）—— 纯标准库实现
- `src/reproduce.py` —— ARM 入口点（先写 result.json，异常落盘）
- `examples/`、`references/` —— 样例与 schema

## 许可

MIT。未包含任何账号、令牌或 API Key。
