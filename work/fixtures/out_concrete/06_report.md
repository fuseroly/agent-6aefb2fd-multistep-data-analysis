# Concrete-like self-test report

_rendered by multistep-data-analysis 1.0.0 at 2026-12-26T11:23:42+00:00_

_由 multistep-data-analysis 自动渲染；本模板中的 {{…}} 占位符全部由引擎计算值回填，正文数字与结果文件同源。_

## 1. 数据与口径
- 原始数据行数：1034；列数：9
- 清洗后行数：1026；共移除行数：8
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
| cement | float64 | 1034 | 0 | 1030 | 100.20749766628221 | 499.76876368967515 | 0 |
| slag | float64 | 1034 | 0 | 1030 | 0.12846073997474505 | 199.88178507753426 | 0 |
| ash | float64 | 1034 | 0 | 1030 | 0.18522134628098375 | 199.94297021257856 | 0 |
| water | float64 | 1034 | 0 | 1030 | 120.0408745537313 | 249.85222125091877 | 0 |
| superplasticizer | float64 | 1034 | 8 | 1022 | 0.028660002704415932 | 29.985543305428482 | 0 |
| coarse | float64 | 1034 | 0 | 1030 | 600.6552445874052 | 1199.9862122506165 | 0 |
| fine | float64 | 1034 | 0 | 1030 | 500.93742393662643 | 999.3769028871064 | 0 |
| age | float64 | 1034 | 0 | 99 | 1.0 | 99.0 | 0 |
| strength | float64 | 1034 | 0 | 1028 | 15.380995700741966 | 120.0 | 4 |

## Correlation (pearson, n=1026)

| x | y | r | p |
|---|---|---|---|
| cement | age | -0.08126555033566173 | 0.009209679216410088 |
| cement | strength | 0.6924647833387967 | 2.291131268013493e-147 |
| age | strength | 0.31408975149258767 | 6.319942934695446e-25 |

## Regression: strength ~ cement + age (n=1026, R2=0.6175883360869785, adjR2=0.6168407082005405, RMSE=5.049804240928855)

| term | estimate | se | t | p |
|---|---|---|---|---|
| intercept | 20.77722348876318 | 0.53171101837179 | 39.0761574819107 | 4.156690168831481e-205 |
| cement | 0.050583748928412775 | 0.0013576314077704107 | 37.25882344714214 | 1.131683635158349e-192 |
| age | 0.1064094359711993 | 0.005536574497195953 | 19.21936316852438 | 1.5941510170885203e-70 |

## Cleaning ledger

| op | columns | before | after | removed | reason |
|---|---|---|---|---|---|
| drop_duplicates |  | 1034 | 1030 | 4 | exact duplicate mix records |
| impute | superplasticizer | 1030 | 1030 | 0 | task asks to fill missing admixture with column median, recorded in ledger |
| drop_outlier_iqr | strength | 1030 | 1026 | 4 | remove implausible strength measurements beyond IQR bounds |

## Quality checks

| check | result | expected | actual | reported | recomputed |
|---|---|---|---|---|---|
| row_accounting | PASS | 1026 | 1026 | null | null |
| duplicates_removed | PASS | null | null | null | null |

- naive-baseline comparison: baseline silently dropped 8 rows and tested 0 assumptions, while this run ledgered every removal and ran 0 assumption test(s) with 0 round-trip checks.