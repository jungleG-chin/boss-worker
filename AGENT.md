# AGENT.md - boss-worker 协作原型

## 技术框架
- 纯 Python 3.13 标准库（**无第三方依赖**）：`urllib` 调 LLM、`subprocess` 跑 verifier、`re` 解析协议。
- 两个 agent 是**同一模型的两套 system prompt**（WORKER_SYS / BOSS_SYS，见 `prompts.py`），不是两个进程；编排器用函数互调实现"左脚踩右脚"。
- LLM 接口：OpenAI 兼容（`llm.py`），默认智谱 `glm-4-flash`，可换任意同接口模型。
- 工作区：一个共享目录，WORKER 写文件、BOSS 读文件 + 跑 verifier 看结果。

## 运行流程
1. `orchestrator.py` 解析 `--task/--workspace/--mock/--max-iter/--verify`。
2. **CLARIFY 阶段（默认开启，可用 `--skip-clarify` 跳过）**：
   - `clarify.run(task, cfg)` 判断任务是否足够清晰。
   - 若输出 `CLARIFY`，向用户打印追问问题，读取回答后追加到 task，再次判断（最多 2 轮）。
   - 若输出 `PROCEED`，进入迭代循环。
3. 循环 `for i in 1..max_iter`：
   - `worker.run(task, snapshot, boss_next, grants)` → 解析出文件 + `@@ACTIONS@@` + message → `apply_files` 写入工作区。
   - 编排器按当前 **grants 权限集**执行 Worker 请求的动作（如 `RUN: pytest -q`）。
   - `verifier.run(verify_cmd, workspace)`（可选）→ 客观校验结果。
   - `boss.run(task, worker_msg, snapshot2, vresult, grants, action_results)` → `CONTINUE` / `DONE`，并可通过 `@@GRANT@@ RUN_SHELL` 授予 Worker 新权限。
   - 若 `DONE` 且（无 verifier 或 verifier 通过）→ 停止；若 `DONE` 但 verifier 失败 → **覆盖为 CONTINUE**，把错误喂回 worker（客观闸门）。
4. 每轮写一条 JSON 到 `logs/run.log`；结束写 `AGENT_REPORT.md` 到工作区。

## 如何交互 / 新增内容
- **换任务**：改 `--task` 文本即可；首次运行会进入 CLARIFY 阶段追问澄清，可用 `--skip-clarify` 跳过。
- **加客观校验**：`--verify "pytest -q"` 或写个 `check.py` 然后 `--verify "python check.py"`。
- **接真实 LLM**：`config.json` 填 `llm.api_key` + `mock=false`。
- **授权 Worker 执行命令**：BOSS 可在回复里加 `@@GRANT@@ RUN_SHELL`；Worker 随后在 `@@ACTIONS@@` 输出 `RUN: <cmd>`，编排器校验权限后执行并反馈结果。权限一旦授予，后续轮次持续有效，模拟 WorkBuddy 子 agent 的 `bypassPermissions` 模式。

## 已知边界
- 仅单机、本地工作区；多 agent 同进程串行，非并发。
- BOSS 是 LLM，主观判断不可全信，verifier 是必须的客观底线。
- 上下文随迭代变长，大项目需改 `workspace.py` 只喂 diff/摘要。

## 真实跑通记录（2026-08-18，已接智谱真实 Key）
- 接真实 LLM 后踩了 4 个真实工程坑，全修后强模型(glm-4-plus) 1 轮即 DONE，弱模型(glm-4-flash) 8 轮仍在 markdown 围栏/语法错误打转：
  1. **BOSS 完美主义死循环**：纯主观评审永远 CONTINUE，到 max_iter 不停。→ 在 BOSS_SYS 加"收工标准+避免过度挑剔"；并让 **verifier 通过即强制 DONE**（客观闸门覆盖 boss 主观）。
  2. **verifier 解码崩溃**：中文 Windows 下子进程 stdout 是 GBK，verifier 外层 subprocess `text=True` 默认 utf-8 严格解码 → `UnicodeDecodeError` 整轮崩。→ verifier.py 的 subprocess 加 `encoding="utf-8", errors="replace"`。
  3. **WORKER 包 markdown 围栏**：WORKER 把 `todo.py` 写成 ```` ```python ... ``` ```` 而非裸代码 → 写入 .py 直接 SyntaxError。→ protocol.py 加 `_strip_fence()` 剥掉代码围栏；并在 WORKER_SYS 强调"不要用 markdown 包裹，直接写裸代码"。
  4. **verifier 路径风格 bug**：`--verify` 用 `/e/Code/...`（Git Bash 风格），但 verifier 走 `shell=True`→`cmd.exe`，cmd 不认 `/e/` → 脚本根本没被找到，verifier 永远 rc=1（报"系统找不到指定的路径"）。→ `--verify` 命令必须用 Windows 风格绝对路径（`E:/Code/...`、`C:/Users/...`）。
- **默认模型改 glm-4-plus**（智谱强文本模型，用户 Key 已授权）；`--model` 参数可临时覆盖（如 `--model glm-4-flash` 演示弱模型多轮挣扎）。
- **trace 模式**：真实模式默认把每轮完整 prompt(system+user+reply) dump 到 `logs/dialogue.md`，方便看两个 agent 怎么聊。
- 产物示例：`data/todo_run9/todo.py`（强模型 1 轮 DONE 的可用待办清单工具）。

## 设计演进路线图（用户 2026-08-18 提出，已确认方向）
> 以下为用户在本项目上的后续设想，落地前需用户拍板，未实现。对应其早期"一个 agent 调其他 agent 协作"的整体构想。

1. **Boss 主动追问澄清（CLARIFY 阶段）** ✅ 已实现：新增 `scripts/clarify.py`，编排器在迭代前调用；输出 `CLARIFY` 时向用户打印问题并把回答追加到 task；输出 `PROCEED` 后进入循环。参数 `--skip-clarify` 可跳过。
2. **权限模型（跑在 agent 环境内）** ✅ 已实现：BOSS 可通过 `@@GRANT@@ RUN_SHELL` 等授予 Worker 权限；Worker 在 `@@ACTIONS@@` 输出 `RUN: <cmd>`，编排器按权限集执行并反馈结果。权限授予后持续有效，模拟 WorkBuddy 子 agent 的 `bypassPermissions` 不中断执行。
3. **Verifier = 用户论文创新点（重要）**：用户认定"客观 verifier 闸门"是其本人研究贡献（verifier 通过强制收工 / DONE 但 verifier 失败强制回退）。已在 `~/.workbuddy/USER.md` 长期记录，AI 不得据为己有。本项目的 verifier 机制即该创新的可运行实现；对外文档/论文提及必须归因用户。

## 架构使用实例登记 + 过程记录（2026-09-28 新增，跨项目纪律）
用户要求：任何项目只要用了 boss-worker 架构，就把**这一次的工作过程**记录下来，为未来优化架构提供数据。

**两层数据**（缺一不可）：
- **结果层** `data/instances.jsonl`：`record_instance.py --project ... --goal ... --boss ... --worker ... --transport ... --subtasks N --iterations N --verifier ... --verifier-passed yes|no|na --outcome success|partial|fail [--issue ...] [--improvement ...] [--artifact ...] [--ts ...]`
  - `--list` 列已登记；`--ts` 回填历史样本真实日期。
- **过程层** `data/process/<id>.jsonl`：`record_step.py --instance <id> --stage <CLARIFY|PLAN|DELEGATE|WORKER|VERIFIER|BOSS|GRANT|RETRY|ERROR|FIX|DONE> --action "<做了什么>" --result pass|fail|none --note "<坑/原因>" [--ts ...]`
  - `--list` 看该实例轨迹；**失败、重试、修复每一步都要记**（不是只记成功路径）。

- **统计**：`scripts/stats.py` → 控制台摘要 + `output/实例统计.md`
  - 结果层：按项目/worker/transport、结果分布、verifier 命中率、高频问题、改进点。
  - 过程层：总步骤数、平均轮数、**verifier 过程失败次数=闸门拦截次数**、阶段分布、**失败集中在哪个阶段**、各实例轨迹明细。
- **纪律**：用 boss-worker 模式开工先登记拿 id，每个阶段追加一步；已同步写入 skill `boss-worker-orchestrator` 流程第 8 步。
- **已回填样本（3 条 / 23 步）**：#1 `dsh-boss-worker`(WorkBuddy→dsh, ACP, success, 10 步含 3 次 FIX)、#2 `boss-worker`(glm-4-plus, verifier 通过, 1轮DONE, success, 3 步)、#3 `boss-worker`(glm-4-flash 弱模型, verifier 连挂 3 轮, fail, 10 步)。
- 当前指标：平均 1.7 轮收敛；闸门拦截 3 次；失败集中在 VERIFIER/BOSS/RETRY 阶段。

## 待办
- [ ] 后续每次用该架构交付的项目，边做边记过程步骤（不只记结果）
- [ ] 攒够样本后按「失败集中阶段 + 高频问题」排改进优先级，回写 prompt/protocol/verifier
- [ ] 主对话里用该模式时，Buddy 需主动逐步追加 step（脚本不会自动感知）
