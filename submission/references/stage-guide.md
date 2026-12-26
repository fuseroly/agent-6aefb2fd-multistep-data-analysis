# 阶段验收标准与产物清单

每个阶段只有满足其验收标准才算完成；未满足的项进入 anomalies 或 status
降级，不静默跳过。

## Phase 0 — Recon 验收

- [ ] task.md 与 case.json 已完整阅读；
- [ ] 数据文件路径、字段字典/数据字典、输出契约（output_contract）已定位；
- [ ] 任务问题清单已列出（每个问题对应后续某个统计/图型步骤）。

## Phase 1 — Plan 验收

- [ ] plan.json 按 SKILL.md 的 schema 书写，case_id 来自 case.json；
- [ ] 每条 cleaning 规则有 reason；不要求处理的缺失/异常有「保留并标注」
      的说明；
- [ ] 统计步骤与方法选择符合 statistics-guide.md 的阶梯；
- [ ] 每张图与结论意图匹配（figure-guide.md 矩阵）；
- [ ] output_contract 原样放入 plan（引擎会并入 result.json）。

## Phase 2 — Execute 验收

- [ ] 引擎正常结束并打印 `wrote result.json status=… case=…`；
- [ ] 产物齐全：02_audit.json、03_cleaned.csv、03_cleaning_ledger.json、
      03_removed_rows.csv、04_statistics.json、05_figures/、05_figure_meta.json、
      06_report.md、07_quality_checks.json、baseline_result.json、result.json、
      run.log；
- [ ] 失败时按 failure-taxonomy.md 处置（修复循环 ≤3 次）。

## Phase 3 — Verify 验收

- [ ] 07_quality_checks.json 全部通过（或失败的检查有明确解释与处理）；
- [ ] row_accounting：原始行数 − 台账移除行数 = 清洗后行数；
- [ ] 所有 recompute:* 校验通过（报告数字可由清洗表重新算出）；
- [ ] 每张图 meta.status=ok 且映射与统计一致；
- [ ] 任务问题逐个在 04_statistics.json / 报告中得到回答。

## Phase 4 — Deliver 验收

- [ ] /app/output 含 SKILL.md Phase 4 列出的全部产物；
- [ ] result.json：case_id 正确；status 如实；output_contract 字段齐全；
- [ ] 报告与 result.json 数字一致（同源）；partial/failed 时明确列出
      未完成项与限制。

## 产物与证据对应关系

| 评分关心的证据 | 产物 |
|---|---|
| 原始快照 | raw/ 副本 + input.sha256 |
| 字段字典 | 02_audit.json / result.json.data_dictionary |
| 清洗规则与行数影响 | 03_cleaning_ledger.json + 03_removed_rows.csv |
| 统计方法与假设 | 04_statistics.json（normality/levene/decision_rule） |
| 图表与底层数据一致 | 05_figure_meta.json（aggregation） |
| 数字可回算 | 07_quality_checks.json（recompute:*） |
| 失败与异常 | anomalies + run.log + status |
| 与朴素基线对照 | baseline_result.json + vs_naive_baseline 检查 |
