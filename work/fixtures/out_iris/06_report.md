# Iris-like self-test report

_rendered by multistep-data-analysis 1.0.0 at 2026-12-26T11:23:37+00:00_

_由 multistep-data-analysis 自动渲染；本模板中的 {{…}} 占位符全部由引擎计算值回填，正文数字与结果文件同源。_

## 1. 数据与口径
- 原始数据行数：153；列数：5
- 清洗后行数：150；共移除行数：3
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


## Data dictionary (post-import audit)

| column | dtype | n | missing | unique | min | max | outliers_iqr1.5 |
|---|---|---|---|---|---|---|---|
| species | str | 153 | 0 | 3 | null | null | null |
| sepal_length | float64 | 153 | 5 | 145 | 4.512241202836541 | 7.087753140031575 | 0 |
| sepal_width | float64 | 153 | 0 | 150 | 2.1583353897671755 | 3.8127319830578124 | 0 |
| petal_length | float64 | 153 | 0 | 149 | 0.9669884298171727 | 9.9 | 0 |
| petal_width | float64 | 153 | 0 | 150 | -0.11177811810577182 | 2.649418431648958 | 0 |

## Descriptive statistics by group

| group | column | n | mean | sd | median | q1 | q3 | min | max |
|---|---|---|---|---|---|---|---|---|---|
| setosa | sepal_length | 48 | 4.963580315102157 | 0.21056826506372756 | 4.96617683058588 | 4.829237769152527 | 5.115692023223634 | 4.512241202836541 | 5.394772814102609 |
| versicolor | sepal_length | 48 | 5.918369333087784 | 0.2801765066160046 | 5.914962645429634 | 5.751001796127378 | 6.037312597062469 | 5.327177622850475 | 6.626266792310102 |
| virginica | sepal_length | 49 | 6.587389656056675 | 0.26753166312246845 | 6.585804201401826 | 6.460106928487627 | 6.7767124102247625 | 5.858867790539587 | 7.087753140031575 |

## Group comparison: sepal_length

- groups: setosa, versicolor, virginica (n per group: {'setosa': 48, 'versicolor': 48, 'virginica': 49})

- method: one-way ANOVA; statistic=497.4110307449712; p=7.2161482220462145e-65

- decision rule: all groups normal and homoscedastic -> one-way ANOVA

- conclusion: significant difference (p<alpha)

  - pair setosa vs versicolor: p=9.766251454648902e-34 (adjusted 2.9298754363946707e-33) significant

  - pair setosa vs virginica: p=4.8859077695217555e-54 (adjusted 1.4657723308565265e-53) significant

  - pair versicolor vs virginica: p=8.429397241374281e-21 (adjusted 2.5288191724122844e-20) significant

## Cleaning ledger

| op | columns | before | after | removed | reason |
|---|---|---|---|---|---|
| drop_duplicates |  | 153 | 150 | 3 | exact duplicate rows must be removed before inference |
| drop_outlier_iqr | petal_length | 150 | 150 | 0 | remove implausible petal_length measurements beyond IQR bounds |

## Quality checks

| check | result | expected | actual | reported | recomputed |
|---|---|---|---|---|---|
| row_accounting | PASS | 150 | 150 | null | null |
| duplicates_removed | PASS | null | null | null | null |
| recompute:group_mean.species.setosa.sepal_length | PASS | null | null | 4.963580315102157 | 4.963580315102157 |
| recompute:group_mean.species.versicolor.sepal_length | PASS | null | null | 5.918369333087784 | 5.9183693330877825 |
| recompute:group_mean.species.virginica.sepal_length | PASS | null | null | 6.587389656056675 | 6.587389656056675 |
| group_columns_present | PASS | null | null | null | null |

- naive-baseline comparison: baseline silently dropped 5 rows and tested 0 assumptions, while this run ledgered every removal and ran 0 assumption test(s) with 0 round-trip checks.