# viz-report

纯 Python 的 SVG 科研图表：按数据选图、图注诚实、可机器校验。

    python3 scripts/run.py inventory --input /input --out /app/output
    python3 scripts/run.py chart --input /input --out /app/output --table iris --kind box --value sepal_length --group species
    python3 scripts/run.py auto --input /input --out /app/output --table iris
    python3 scripts/run.py verify --out /app/output

## 实测

合成 iris 样式三组数据：auto -> 5 张 SVG；verify -> ok true, problems []。

## 结构

    SKILL.md                 给 Agent 的指令（图表选择表、诚实性、异常处理）
    SUBMISSION.md            好任务 / 好作品 / 好效果
    scripts/run.py           入口
    scripts/vizpack/svg.py   手写 SVG：box/bar/hist/scatter/line/heatmap
    scripts/vizpack/cli.py   inventory / chart / auto / verify
    src/reproduce.py         ARM 入口点（先写 result.json）
