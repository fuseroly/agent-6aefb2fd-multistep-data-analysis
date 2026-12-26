# 最小调用示例（仅供示意，非正式案例）

> 本节全部内容为**示意性示例**：数据是本地构造的合成样本，不冒充任何
> 正式案例的结果。目的仅是演示接口与完整调用流程。

## 1. 输入

构造一个 24 行的合成样本 `/tmp/iris_sample.csv`（示意）：

```csv
species,sepal_length
setosa,5.1
setosa,4.9
versicolor,7.0
versicolor,6.4
virginica,6.3
virginica,5.8
...
```

（示例省略其余 18 行；真实运行时按实际文件执行。）

## 2. 计划文件 `/app/work/plan.json`

```json
{
  "case_id": "example-iris",
  "input": {"kind": "file", "file": "/tmp/iris_sample.csv"},
  "clean": [
    {"op": "drop_duplicates", "reason": "remove exact duplicate rows"}
  ],
  "stats": {
    "group_compare": {"group_col": "species", "value_cols": ["sepal_length"],
                      "alpha": 0.05, "describe": true}
  },
  "figures": [
    {"kind": "box", "x": "species", "y": "sepal_length",
     "title": "Sepal length by species", "xlabel": "Species",
     "ylabel": "Sepal length (cm)"}
  ],
  "report": {"template": "/skills/weekly-skill/templates/report_template.md",
             "title": "Example analysis report"},
  "output_contract": {},
  "uncertainty": "synthetic illustrative sample; results are demonstration only"
}
```

## 3. 调用

```bash
cp /skills/weekly-skill/scripts/analysis_core.py /app/work/
python3 /app/work/analysis_core.py /app/work/plan.json --outdir /app/work/case_out
```

## 4. 示意输出

```
[2026-..] analysis_core 1.0.0 start case=example-iris
[2026-..] import ok rows=24 cols=2
[2026-..] clean ok removed=0
[2026-..] stats ok
[2026-..] report ok /app/work/case_out/06_report.md
[2026-..] analysis_core end status=success
wrote result.json status=success case=example-iris
```

`case_out/result.json` 的 `statistics.group_compare[0]` 示意结构（数值为
示意，非真实结果）：

```json
{
  "group_col": "species", "value_col": "sepal_length", "alpha": 0.05,
  "n_groups": 3, "groups": ["setosa", "versicolor", "virginica"],
  "normality": {"setosa": {"method": "shapiro-wilk", "p": 0.41, "normal": true}},
  "test": {"method": "one-way ANOVA", "statistic": 12.3, "p": 0.0002,
           "effect_size": null},
  "decision_rule": "all groups normal and homoscedastic -> one-way ANOVA",
  "conclusion": "significant difference (p<alpha)",
  "status": "ok"
}
```

## 5. 复核方式

- 行数台账：`03_cleaning_ledger.json` 各行 before/after 与
  `03_removed_rows.csv` 一一对应；
- 数字回算：`07_quality_checks.json` 中 `recompute:*` 全部 PASS；
- 图与数据一致：`05_figure_meta.json` 记录每张图的聚合与样本量。
