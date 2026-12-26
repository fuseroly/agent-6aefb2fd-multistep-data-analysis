# Wine-like self-test report

_rendered by multistep-data-analysis 1.0.0 at 2026-12-26T11:23:46+00:00_

_由 multistep-data-analysis 自动渲染；本模板中的 {{…}} 占位符全部由引擎计算值回填，正文数字与结果文件同源。_

## 1. 数据与口径
- 原始数据行数：179；列数：6
- 清洗后行数：178；共移除行数：1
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
| id | int64 | 179 | 0 | 178 | 1.0 | 178.0 | 0 |
| cultivar | int64 | 179 | 0 | 3 | 1.0 | 3.0 | 0 |
| alcohol | float64 | 179 | 1 | 177 | 11.491704054463433 | 15.316746831624256 | 1 |
| malic_acid | float64 | 179 | 0 | 178 | 1.005094985003562 | 4.997864441626756 | 0 |
| ash | float64 | 179 | 0 | 178 | 2.0000131685562073 | 2.99905406137388 | 0 |
| proline | float64 | 179 | 0 | 173 | -5.0 | 1599.0 | 0 |

## Descriptive statistics by group

| group | column | n | mean | sd | median | q1 | q3 | min | max |
|---|---|---|---|---|---|---|---|---|---|
| 1 | alcohol | 59 | 13.679456424160838 | 0.5851710907560767 | 13.67705695293227 | 13.321314491038478 | 14.047448592591973 | 12.068366648737985 | 15.316746831624256 |
| 2 | alcohol | 70 | 12.311157215606093 | 0.41873955227344817 | 12.255539823212585 | 11.998248649798283 | 12.575144300391512 | 11.491704054463433 | 13.32960945010935 |
| 3 | alcohol | 48 | 13.131569921497862 | 0.45154393145232924 | 13.081192810972503 | 12.880050201348773 | 13.427037476740548 | 12.280383547923922 | 14.230330787580364 |

## Group comparison: alcohol

- groups: 1, 2, 3 (n per group: {'1': 59, '2': 70, '3': 48})

- method: one-way ANOVA; statistic=128.30572023130787; p=5.785495186207118e-35

- decision rule: all groups normal and homoscedastic -> one-way ANOVA

- conclusion: significant difference (p<alpha)

  - pair 1 vs 2: p=6.4799936314831895e-31 (adjusted 1.943998089444957e-30) significant

  - pair 1 vs 3: p=5.833696646957548e-07 (adjusted 1.7501089940872645e-06) significant

  - pair 2 vs 3: p=1.1882446429923e-17 (adjusted 3.5647339289769e-17) significant

## Cleaning ledger

| op | columns | before | after | removed | reason |
|---|---|---|---|---|---|
| drop_duplicates |  | 179 | 178 | 1 | exact duplicate observation rows |

## Quality checks

| check | result | expected | actual | reported | recomputed |
|---|---|---|---|---|---|
| row_accounting | PASS | 178 | 178 | null | null |
| duplicates_removed | PASS | null | null | null | null |
| recompute:group_mean.cultivar.1.alcohol | PASS | null | null | 13.679456424160838 | 13.679456424160838 |
| recompute:group_mean.cultivar.2.alcohol | PASS | null | null | 12.311157215606093 | 12.311157215606093 |
| recompute:group_mean.cultivar.3.alcohol | PASS | null | null | 13.131569921497862 | 13.131569921497862 |
| group_columns_present | PASS | null | null | null | null |

- naive-baseline comparison: baseline silently dropped 1 rows and tested 0 assumptions, while this run ledgered every removal and ran 0 assumption test(s) with 0 round-trip checks.