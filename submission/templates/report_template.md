_由 multistep-data-analysis 自动渲染；本模板中的 {{…}} 占位符全部由引擎计算值回填，正文数字与结果文件同源。_

## 1. 数据与口径
- 原始数据行数：{{rows_raw}}；列数：{{columns_raw}}
- 清洗后行数：{{rows_cleaned}}；共移除行数：{{rows_removed_total}}
- 数据快照、字段字典、清洗规则与行数台账见随附的 `02_audit.json`、
  `03_cleaning_ledger.json`、`03_removed_rows.csv`。
- 本次运行状态以 `result.json` 的 `status` 字段为准（success / partial /
  failed）；partial 与 failed 时以「异常与不确定性」一节为准。

## 2. 分析结果

（本节的描述统计、组间比较、相关与回归表格由引擎根据计算结果自动生成，
见下方「Descriptive statistics by group」「Group comparison」「Correlation」
「Regression」各节。）

## 3. 图表

图表文件位于 `05_figures/`，每张图的数据映射、聚合方式与样本量记录在
`05_figure_meta.json`；图内数值与「分析结果」表格同源。

## 4. 质量检查

下方「Quality checks」给出逐项复核结果：行数台账是否平衡、去重是否完成、
报告数字是否可由清洗后数据重新算出（round-trip），以及与朴素基线
（直接 dropna + describe）的对照。

## 5. 异常与不确定性

缺失值、异常值、失败查询与无法解释的结果一律显式列出，不静默修改；
推断结论的适用条件（检验前提、样本量、多重比较）在「Group comparison」
各节中给出。

## 6. 复现信息

- 引擎：scripts/analysis_core.py（确定性运行，无随机状态）
- 计划：plan.json（所有规则与方法的唯一来源）
- 日志：run.log；原始快照与哈希见 result.json 的 input 字段
