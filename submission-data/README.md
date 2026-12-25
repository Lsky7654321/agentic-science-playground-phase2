# data-cleanse

科研数据清洗流水线：编码/分隔符嗅探与修复、单元格四分类（missing / below-LOD /
sentinel / true zero）、可逆单位换算、按主键去重、越界只标记、逐格 change log、
由清洗表同源计算的质量报告（可复算校验）。

    python3 scripts/run.py inspect --input /input --out /app/output
    # 读 inventory.md 与数据字典，编辑 rules.json
    python3 scripts/run.py apply   --input /input --out /app/output
    python3 scripts/run.py verify  --out /app/output

## 实测（examples/demo）

    rows_in 11 -> rows_out 10 (去重 1)
    changes 10 (unit 6 / sentinel 1 / missing 1 / below_lod 1 / duplicate 1)
    report_reconciles true   # verify 从 cleaned/*.csv 复算，全部字段一致

## 硬原则

- 不插补、不推断总体统计；缺失/非法值留空但各自记录原因
- 真值 0 保留
- 越界值保留并标记，不删除
- 每次改动在 changes.csv 有 original -> cleaned + rule + factor

## 结构

    SKILL.md              给 Agent 的指令
    SUBMISSION.md         三块说明（好任务/好作品/好效果）
    scripts/run.py        入口
    scripts/datapack/io.py       编码/分隔符/读表
    scripts/datapack/values.py   单元格分类与单位换算
    scripts/datapack/pipeline.py 规则应用、去重、变更日志
    scripts/datapack/report.py   质量报告与复算校验
    scripts/datapack/cli.py      inspect/apply/verify
    examples/demo/        合成脏数据样例 + rules.json
