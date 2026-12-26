# agent-6aefb2fd — 科研多步骤数据分析 Skill

Agentic Science Playground 题目 `agent-6aefb2fd`（A Skill for Multistep
Scientific Data Analysis / 科研多步骤数据分析 Skill）的参赛作品。

## 作品位置

- Skill 本体与全部资源：`submission/`
  - `submission/SKILL.md` — 五阶段工作流（导入 → 清洗 → 统计 → 可视化 →
    报告）、硬规则、预算护栏与异常处置
  - `submission/scripts/analysis_core.py` — 确定性分析引擎
  - `submission/references/` — 统计方法阶梯、图型选型、失败分类处置、
    阶段验收标准
  - `submission/templates/` — 报告模板与 result.json 骨架
  - `submission/examples/` — 标注为示意的最小调用示例
  - `submission/SUBMISSION.md` — 好任务 / 好作品 / 好效果说明
- 题目原文：`task.md`、`challenge.json`
- 自测与验证过程：`work/`（缺陷注入合成数据、计划文件、运行产物）

## 自测结果（合成夹具，非正式案例）

三个模拟固定案例族（Iris 150 / Concrete 1030 / Wine 178 + SQLite）注入
重复行、缺失值、IQR 外异常值、负值异常后运行引擎：

| 案例 | status | 行数台账 | 假设检验 | round-trip |
|---|---|---|---|---|
| selftest-iris | success | 153→150（3 重复） | Shapiro×3 + Levene → ANOVA + Bonferroni 事后 | 全部通过 |
| selftest-concrete | success | 1034→1026（4 重复 + 4 IQR 异常，8 缺失中位数填补） | Pearson 相关 + OLS（R²=0.618，系数还原生成模型） | 全部通过 |
| selftest-wine (SQLite) | success | 179→178（1 重复） | ANOVA；schema/缺失/负值全部记录 | 全部通过 |

失败路径（缺列 → partial + 异常记录；非 SQLite 文件 → failed + 原因）也
按设计如实降级。朴素基线对照（静默 dropna）随每次运行自动生成，证明
台账化清洗与回算检查的增益。

## 运行方式

```bash
python3 analysis_core.py plan.json --outdir WORKDIR
```

依赖：Python ≥ 3.9，numpy、pandas、matplotlib（scipy 推荐）。详细调用
见 `submission/SKILL.md`。
