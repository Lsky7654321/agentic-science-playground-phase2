# stat-report

假设驱动的统计分析：描述统计 → 正态/方差齐性检查 → 自动选检验 → 效应量 → 置信区间 → 解释。

    python3 scripts/run.py inventory --input /input --out /app/output
    python3 scripts/run.py describe  --input /input --table T --value Y --group G --out /app/output
    python3 scripts/run.py compare   --input /input --table T --value Y --group G --out /app/output
    python3 scripts/run.py sql       --input /input --db x.sqlite --query "SELECT ..." --out /app/output

## 实测（合成数据）

- 两组：Shapiro p=0.78/0.37, Levene p=0.53 -> Student t; t=-2.40, df=45, p=0.0207,
  Cohen d=-0.70, mean-diff bootstrap CI [-2.59, -0.24]
- 三组：One-way ANOVA F=60.84 (df=2,52), p<0.001, eta^2=0.70

## 结构

    SKILL.md                 给 Agent 的指令
    SUBMISSION.md            好任务 / 好作品 / 好效果
    scripts/run.py           入口
    scripts/statpack/pdist.py  t/F/chi2 分布（纯 Python）
    scripts/statpack/core.py   描述、假设、检验、效应量、bootstrap CI
    scripts/statpack/cli.py    inventory / describe / compare / sql
    src/reproduce.py          ARM 入口点（先写 result.json）
