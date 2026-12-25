# Boss-Worker 协作原型

两个 LLM agent 互相配合、自我迭代做项目：**WORKER 干活，BOSS 审查下令**，循环到 BOSS 认为完成才停。

> 📖 **逐脚本细节 / 使用说明书**：`使用说明书.md`（每个 .py 干什么、参数表、协议速查、闸门真值表、已知坑）。宏观原理见 `~/.workbuddy/skills/boss-worker-orchestrator/SKILL.md`。

## 这是什么
- 一个最小可跑的 **Boss-Worker 协作编排器**（对应你提的"左脚踩右脚"自迭代闭环）。
- WORKER 按任务写/改文件；BOSS 读工作区产物（文件 + 可选客观校验结果）像人类一样审查，输出 `CONTINUE`（带下一步指令）或 `DONE`。
- 关键闸门：**客观 verifier**——BOSS 说 DONE 也必须过校验（测试/编译/自定义命令）才真停，避免"看着对其实跑挂了"被互相骗。

## 核心功能
- `clarify.py`：需求澄清器，迭代前判断任务是否清晰，不清晰则向用户追问。
- `worker.py`：执行者，产出文件 + 可选 `@@ACTIONS@@`（如 `RUN: pytest -q`）+ 说明。
- `boss.py`：评审/指挥者，产出 CONTINUE/DONE + 评审 + 下一步，并可 `@@GRANT@@ RUN_SHELL` 授予 Worker 权限。
- `verifier.py`：客观校验闸门（shell 命令，如 `pytest -q`）。
- `orchestrator.py`：主循环 + CLARIFY 阶段 + 权限执行，串联四者，`max_iter` 硬上限防无限循环烧 token。
- 双模式：**mock**（确定性兜底，零成本演示机制）/ **真实 LLM**（填 `config.json` 的 api_key，两个真 agent 互聊）。

## 目录结构
```
boss-worker/
├── README.md          # 本文件
├── AGENT.md           # 给 AI/协作者看的交接文档
├── 使用说明书.md       # 逐脚本细节 + 参数表 + 闸门真值表 + 已知坑
├── 实验设计.md         # 指标体系 → 可跑的实验设计（含消融①②③、任务集、统计方法）
├── 实验/               # 专用实验环境：任务集 + 跑批驱动 + 原始数据 + 汇总表（见 实验/README.md）
├── 参考论文/           # 30 篇参考论文（A–F 六组：自我迭代/编排/客观验证器/推演/综述/持续自迭代）
│                       #   ├── 中文速览.md  ← 不想读英文就先看这个（含三天最小必读包 6 篇）
│                       #   ├── README.md 索引 + fetch_papers.py（下载+标题校验+--verify 当闸门）
├── start.bat          # 启动器（双击即用）
├── scripts/           # 源码 + config.json
│   ├── orchestrator.py       # 主循环 + 闸门 + 落盘 + 权限执行（原型入口）
│   ├── prompts.py / protocol.py / worker.py / boss.py / clarify.py
│   ├── verifier.py / llm.py / workspace.py（v2 增量快照）/ config.py
│   ├── tracer.py             # 协议层自动 trace 埋点（--instance 即自动记过程）
│   ├── metrics.py            # 指标层：18 项指标字典 + 自动采集 + 人工补标 CLI
│   ├── verify_todo.py        # 真实任务的客观验收脚本（示例）
│   ├── verify_autotrace.py   # 校验自动埋点是否真的落盘
│   ├── verify_context.py     # 校验增量快照省 token 且不丢内容
│   ├── verify_metrics.py     # 校验指标层真的采到数（含闸门证据）
│   ├── verify_ablation.py    # 校验消融三组真的跑在不同规则下（零 API 成本）
│   ├── record_instance.py    # 结果层登记 → data/instances.jsonl
│   ├── record_step.py        # 过程层登记 → data/process/<id>.jsonl
│   └── stats.py              # 统计 → output/实例统计.md
├── logs/              # run.log（每轮 JSON）+ dialogue.md（完整 prompt）
├── data/              # 工作区 + 账本
│   ├── instances.jsonl       # 结果层（append-only）
│   ├── process/<id>.jsonl    # 过程层（append-only）
│   ├── metrics/<id>.jsonl    # 指标层（append-only，--instance 自动写）
│   └── demo/ demo2/ todo_run*/   # 各次运行的工作区
└── output/            # 成品/报告（含 实例统计.md）
```

## 快速开始
1. **mock 演示（推荐先看这个，零成本）**：
   ```
   python scripts/orchestrator.py --task "写一个 greeter.py，greet(name) 返回 'Hello, <name>!'，并配套 pytest" --workspace data/demo --mock --verify "python check.py"
   ```
   先用 `mock` + 客观校验跑通，证明"worker 干完 → boss 看校验 → DONE 收工"的闸门。
2. **接真实 LLM**：把 `scripts/config.json` 的 `llm.api_key` 改成你的智谱 Key（默认 `glm-4-flash`，OpenAI 兼容，可换任意同接口模型），并把 `mock` 改为 `false`，重跑即可让两个真 agent 协作。
3. **双击 `start.bat`** 也能跑，但需在 bat 里补 `--task` 等参数（默认不带参数会报错，建议用命令行）。

## 协议（agent 间交换格式）
- CLARIFIER 输出：`@@VERDICT@@ PROCEED|CLARIFY` + `@@REASON@@` + `@@QUESTIONS@@`。
- WORKER 输出：`@@FILES@@` + `*** file: 路径 ***` + 内容 + `@@ACTIONS@@` + `RUN: <cmd>` + `@@MESSAGE@@` + 说明。
- BOSS 输出：`@@VERDICT@@ CONTINUE|DONE` + `@@REVIEW@@` + 评审 + `@@NEXT@@` + 下一步指令 + 可选 `@@GRANT@@` + 权限标签。

## 架构使用实例登记 + 过程记录（跨项目，攒数据供优化架构）
**任何项目**只要用了 boss-worker 这套架构（本原型之外的项目也算，如 `dsh-boss-worker`），
就要留下**两层数据**：结果层（成没成）+ **过程层（这一步步是怎么走下来的）**。
只有过程数据能回答"架构该往哪改"：平均几轮收敛？verifier 拦下过多少次误判？失败集中在哪个阶段？

```sh
# ① 开工：登记实例，拿到 id
python scripts/record_instance.py --project dsh-boss-worker \
    --goal "..." --boss "WorkBuddy" --worker "dsh" --transport acp \
    --subtasks 3 --iterations 1 --verifier "无" --verifier-passed na --outcome success \
    --issue "..." --improvement "..." --artifact "..."

# ② 边做边记：每一步追加一条（失败/重试/修复也要记！）
python scripts/record_step.py --instance 1 --stage DELEGATE \
    --action "boss 经 ACP 委派 3 个子任务给 dsh" --result pass --note "复用同一 session"
python scripts/record_step.py --instance 1 --stage ERROR \
    --action "boss.py 首跑报 KeyError" --result fail --note "ACP 握手错"

# ③ 查看 / 统计
python scripts/record_step.py --instance 1 --list
python scripts/stats.py        # → output/实例统计.md
```

- 数据源：`data/instances.jsonl`（结果）+ `data/process/<id>.jsonl`（过程），均 append-only。
- 阶段词汇：`CLARIFY / PLAN / DELEGATE / WORKER / VERIFIER / BOSS / GRANT / RETRY / ERROR / FIX / DONE`（可自定义）。
- 统计产出：结果分布、verifier 命中率、高频问题 + **过程指标**（总步数、平均轮数、闸门拦截次数、阶段分布、失败集中阶段、各实例轨迹）。

```sh
python scripts/record_instance.py --list   # 列出已登记
python scripts/stats.py                    # 出统计 → output/实例统计.md
```

登记字段：`project / goal / boss / worker / transport / subtasks / iterations /
verifier / verifier_passed / outcome / issues / improvements / artifacts / ts / id`。
统计维度：按项目、按 worker、按 transport、结果分布、**verifier 闸门命中率**（用户论文创新点）、高频问题、改进点沉淀、实例明细。

## 指标自动采集（`--instance <id>` 即开启，为未来评估攒数据）
跑 `orchestrator.py` 时带上 `--instance <id>`，结束会自动往 `data/metrics/<id>.jsonl` 写一份指标快照，
**不需要额外操作**。27 项指标字典见 `python scripts/metrics.py --catalog`。
崩溃/中断也会落盘（`crashed=1`）——失败样本不进账本，评估就会犯幸存者偏差。

```sh
python scripts/orchestrator.py --task "..." --workspace data/demo --mock --instance 7
python scripts/metrics.py --instance 7 --report          # 看这次跑的指标
python scripts/metrics.py --instance 7 --name 返工成本 --value 2 --note "人工改 2 处"   # 人工补标
python scripts/metrics.py --list                          # 哪些实例有指标
```

- **A 效果**：iterations（几轮收敛）、files_delivered、actions_failed/actions_total（动作失败率）
- **B 效率**：wall_clock_sec、llm_calls、prompt/completion_tokens、prompt_chars_total、context_shrink_ratio
- **C 可靠性（主战场）**：verifier_runs/fail、**gate_interceptions**（BOSS 说 DONE 但 verifier 没过→强制回退）、**gate_force_stops**（verifier 过了但 BOSS 还想继续→强制收工）
- **D 系统性质**：clarify_rounds、context_shrink_ratio

⚠ 两条诚实声明：① mock 模式的 token 是**估算值**（`llm.py` 会打 `estimated: true` 标记）；② 人工类指标（返工成本、人工介入次数、可验证覆盖率）**采不到**，只能跑完手动补标。

## 专用实验环境：`实验/`（跑消融用这个，别手敲命令）

```bash
python 实验/verify_experiment_env.py       # 先证明环境可用（零成本）
python 实验/run_experiment.py --precheck   # 证明每个 verifier 能抓到错
python 实验/run_experiment.py --mock --repeats 1        # 零成本冒烟
python 实验/cost_estimate.py --tasks 20 --repeats 3     # 先算钱（20任务×3组×3重复 ≈ ¥1）
python 实验/run_experiment.py --provider deepseek --api-key sk-xxx   # 真跑（任务×三组×模型×重复）
python 实验/run_experiment.py --review     # 生成人工复核清单（false_accept 架构判不了）
```

产出 `实验/results/raw.csv`（每次运行一行）+ `实验/results/summary.md`（按组聚合，论文主表）
+ `实验/results/needs_review.md`（人工复核清单）。
**要准备什么**（模型清单与单价 / 扩任务集到 20-30 个 / 预算 / 人工复核）写在 `实验/README.md`
与 `实验/人工复核指南.md`；模型单价在 `实验/configs/models.json`。

## 消融实验开关（三组对照，回答"verifier 有没有最终解释权"）

关键不是"加没加 verifier"，而是"**verifier 说了算不算**"。`--verifier-mode` 就是这三组：

```bash
python scripts/orchestrator.py --task "..." --workspace data/x --verify "pytest -q" \
    --verifier-mode none            # ① 无闸门：verifier 只记录，结果不给 Boss 看
    --verifier-mode advisory        # ② 建议模式（--verifier-advisory）：结果仅供参考，Boss 可否决
    --verifier-mode authoritative   # ③ 权威模式（默认）：verifier 是终止条件的唯一权威 ← 创新点
    --boss-stubborn                 # mock 专用：固定 Boss 第2轮必说 DONE，保证三组唯一变量是闸门
python scripts/verify_ablation.py   # 客观证明三组行为确实不同（顽固Boss+必失败verifier，PASS）
```

| 组 | Boss 说 DONE 但 verifier 失败时 | 指标 |
|---|---|---|
| ① none | 照收工 | `false_accept_auto=1` |
| ② advisory | Boss 否决也收工 | `advisory_overrides++` |
| ③ authoritative | **强制打回 CONTINUE** | `gate_interceptions++` |

②是最关键的对照组——它把"有个 verifier"和"verifier 说了算"区分开，少了这组的 ablation 会被说"你只是加了个测试"。

## 换模型做实验（不用改代码）

```bash
python scripts/orchestrator.py --task "..." --provider deepseek --api-key sk-xxx
BOSSWORKER_API_KEY=sk-xxx python scripts/orchestrator.py --task "..." --provider moonshot
```

预设在 `config.json` 的 `providers`（glm / glm-flash / deepseek / deepseek-reasoner / moonshot / qwen / siliconflow-glm），都是 OpenAI 兼容接口，加一个只需加一行。密钥别写进 config.json，用 `--api-key` 或环境变量。

## 已知边界 / 防坑
- **Boss 会被 Worker 骗**：纯看文字产物无法真运行，必须有 verifier 作客观真相。
- **成本**：每轮至少 2 次 LLM 调用，`max_iter` 务必设上限（默认 8）。
- **上下文膨胀**（已修，`workspace.py` v2 增量快照）：首轮全量基线，之后只给变化文件全文 + 未变文件一行摘要。实测全量 11176 → 改 1 个文件 2095 字符（18.7%）→ 改 0 个 281（2.5%）。
- WORKER 可通过 `@@ACTIONS@@ RUN: <cmd>` 请求执行命令，但必须有 BOSS 的 `@@GRANT@@ RUN_SHELL` 授权；未授权动作会被拒绝并反馈给 BOSS。
- **真实 LLM 会被限流**：遇到过 GLM 返回 429 直接把 orchestrator 崩在 CLARIFY 阶段。现已加退避重试（3 次）+ 崩溃兜底，但 key 配额耗尽时任务仍跑不完（外部资源问题，非架构缺陷）。
- **verifier 必须和任务匹配**：给 `--verify "python check.py"` 但 worker 根本不产出 `check.py`，就会 4 轮全 fail 撞 `max_iter`（实例 #10 就是这个死法）。预置可跑的验收脚本才有意义。
