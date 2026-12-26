# 异常与失败分类处置表

原则：**任何异常都要显式记录，不静默吞掉**。引擎会在 `anomalies`、
`run.log` 和 result.json 的 status 中体现；Agent 负责如实转发并在
报告中说明。

| 异常/失败 | 引擎表现 | 处置 | 记录要求 |
|---|---|---|---|
| 输入文件不存在 | PipelineError: csv read failed | 检查 case.json 中的路径是否与 /input 实际文件一致 | anomalies + status=failed，注明缺失文件 |
| 编码错误 | 自动尝试 utf-8/gb18030/latin-1 | 通常自动解决；乱码时人工核对字段名 | meta.encoding 记录实际编码 |
| 分隔符错误（整表只有 1 列） | 自动嗅探 , tab ; \| | 仍 1 列时检查文件是否为真 CSV | meta.delimiter + 报告提示 |
| 无表头 | 自动生成 col_0…列名 | 按数据字典把列名映射回语义（rename_columns） | 台账记录映射 |
| 空表/0 行 | n_rows=0，后续检查失败 | 直接产出 status=failed 的 result.json | 说明空表来源 |
| 列名不存在（plan 引用了错列） | 统计步骤 skipped 或 PipelineError | 读 02_audit.json 用真实列名修正 plan.json 后重跑 | error 步骤 + 修复记录 |
| 非数值列混入计算 | 相关/回归自动跳过非数值列 | 检查数据字典该列 dtype 是否应为数值（类型混淆） | skipped_non_numeric 记录 |
| 全缺失/常数列（零方差） | 检验 skipped | 不硬算；报告该列不可分析 | reason 记录 |
| 组内 n<3 | 检验 skipped | 只报描述统计 | reason 记录 |
| 文件不是 SQLite | PipelineError: not a SQLite database | 改用 kind=file 读取；或检查是否拿错文件 | anomalies 记录 |
| 查询失败 | PipelineError: sql query failed | 核对表名/字段名（schema 已记录在 meta） | 原 SQL 与错误信息 |
| scipy 缺失 | 检验 skipped | 环境依赖不满足：如实报告，不冒充检验完成 | reason 记录 |
| matplotlib 缺失/绘图失败 | 该图 status=failed | 其余产物照常；报告列出失败图 | error 记录 |
| 预算不足（请求数<10） | — | 立即把已有产物复制到 /app/output 并收尾 result.json=partial | 写明未完成项 |
| 重复运行 | 引擎确定性、可重跑 | 修正 plan.json 后重跑，无需清理旧产物（同名覆盖） | 每次运行都在 run.log 追加 |

## 通用响应顺序

1. 读引擎的报错与 run.log 尾部；
2. 定位是 plan 配置错（改 plan 重跑）还是环境/数据问题（如实记录）；
3. 最多 3 次修复循环；仍失败则交付 status=failed 的 result.json 并列出
   已计算产物；
4. 任何「无法解释的结果」进 anomalies，绝不为了好看而改数字。
