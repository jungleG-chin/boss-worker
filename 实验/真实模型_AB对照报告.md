# 真实模型 A/B 对照：裸模型单轮 vs boss-worker 编排架构

> **结论先行**：同一个真实模型（`deepseek-flash`）、同一份语料（`参考论文/中文速览.md`，13,972 字符／30 篇论文）、同一把客观判据（`check.py` 五项），**A 组裸模型单轮 1/3 PASS，B 组 boss-worker 架构 3/3 PASS**。差距不来自模型更聪明，而来自架构把「凭感觉写」变成「先量化验收 → 带出处检索 → 外部程序独立判定 → 不达标强制打回」。
>
> **归因铁律**：B 组中「外部 verifier 作为完成判定唯一权威闸门」是 **Jungle 本人认定的研究贡献**，任何文档、论文、面试表述均须归因本人。

---

## 一、哪些厂家提供大模型接入接口（2026-12 查证）

**8 家国内主流平台全部提供 OpenAI 兼容的 `POST /chat/completions` 接口**，因此 `boss-worker` 的 `scripts/llm.py` 一套代码不改业务、只换 `base_url` / `api_key` / `model` 三个参数即可接入任意一家。

| 厂家 / 平台 | OpenAI 兼容 `base_url` | 现役模型名（`model` 入参） | 免费额度（以控制台为准） |
|---|---|---|---|
| **DeepSeek** | `https://api.deepseek.com/v1` | `deepseek-flash`、`deepseek-v4-pro` | 新用户 500 万 tokens／30 天 |
| **智谱 BigModel** | `https://open.bigmodel.cn/api/paas/v4/` | `glm-5.3`、`glm-4.7-flash`（免费档） | `glm-4.7-flash` 长期免费 |
| **阿里云百炼** | `https://dashscope.aliyuncs.com/compatible-mode/v1` | `qwen4-max`、`qwen3.7-plus`、`qwen-plus` | 新用户每模型 100 万 tokens／90 天（须实名＋华北2北京） |
| **月之暗面 Kimi** | `https://api.moonshot.cn/v1` | `kimi-k3.1-pro`、`kimi-k3` | 实名送 15 元代金券／3 个月（不可用于 K3） |
| **字节火山方舟** | `https://ark.cn-beijing.volces.com/api/v3` | `doubao-seed-2-2-turbo-261215`、`doubao-seed-2-0-lite-260428` | 新用户每模型 50 万 tokens |
| **腾讯 TokenHub** | `https://tokenhub.tencentmaas.com/v1` | `hy3-preview`（原 `api.hunyuan.cloud.tencent.com/v1` 停止新购） | 每模型 100 万 tokens／1 年（活动至 2026-12-31） |
| **百度千帆** | `https://qianfan.baidubce.com/v2` | `ernie-5.5-flash-preview`、`ernie-5.1` | ERNIE-Speed/Lite/Tiny 长期免费；新用户每模型 100 万／3 个月 |
| **讯飞星火** | `https://spark-api-open.xf-yun.com/v1` | `generalv3.5`、`4.0Ultra`、`lite` | Spark Lite 永久免费（QPS=2） |

**接入四坑**：①「免费」分模型零费率／一次性赠额／每日刷新／订阅内置四种；② 地域与实名限制（百炼只认华北2北京、密钥不跨地域）；③ `model` 必须填接口模型值而非展示名；④ 旧名会静默路由或下线（如 DeepSeek 的 `deepseek-chat` 已于 2026-07 停用，现役 `deepseek-flash`）。正式接入前回各平台控制台核对实时额度与模型列表。

**项目内已配好的简称**（`scripts/config.json` → `providers`）：`deepseek`、`deepseek-pro`、`glm`、`glm-flash`、`glm-47-flash`、`qwen`、`moonshot`、`local`、`local-1.5b`、`siliconflow-glm`。密钥只走环境变量 `BOSSWORKER_API_KEY`，不落盘、不入库（`config.json` 自身已被 `.gitignore` 排除）。

> **12/28 16:50–16:55 智谱免费档本机实测与付费 Key 冻结**：用本机已有智谱 Key 调 `glm-4.7-flash` 单条真实请求返回「智谱连通」（免费档可用、Key 有效）；完整 boss-worker 编排时 CLARIFY 返回 429，错误体 `code=1305 该模型当前访问量过大，请您稍后再试`；把退避拉到 `max_retries=5`、`retry_backoff_sec=6`（总 60s）后仍连续 5 次 1305，属免费档高峰并发饱和，非欠费或代码故障。据 Jungle 16:52 定「本期 DeepSeek API 是花钱用的，能不用就不用」：**本 A/B 已用 DeepSeek 完成举证、到此冻结，不再为后续实验调用付费 DeepSeek**；`config.json` 默认 `llm.model` 已改免费档 `glm-4.7-flash`，后续真实问答留证改走错峰智谱免费档／讯飞 `Spark Lite`（审核通过后）／百度 `ERNIE-Speed-Lite`／本地 Ollama 四路免费资源。注意 `glm-4-plus`、`glm-5.3-flash` 是收费模型，勿与 `glm-4.7-flash` 混淆。

---

## 二、实验设置（公平对照）

| 维度 | A 组：裸模型自己做 RAG | B 组：boss-worker 架构 |
|---|---|---|
| 模型 | `deepseek-flash` | `deepseek-flash`（同一个） |
| 语料 | 全量 `中文速览.md` 13,972 字符直接塞进 prompt | BM25 Top-3 带出处片段（约 2,000 字符）注入任务上下文 |
| 任务与验收 | 完全相同（3 道题 + 5 条硬性标准） | 完全相同 |
| 判定 | `check.py` 事后判分，**不回退** | `check.py` 作为外部 verifier **权威闸门**，不通过即打回重做 |
| 角色 | 单次问答 | CLARIFY → WORKER → VERIFIER → BOSS |

**`check.py` 五项客观判据**（A/B 共用、零主观分）：① 正文 ≥250 汉字；② 引用 ≥3 个真实存在于语料 30 篇白名单中的论文名；③ ≥3 处 `[来源: 中文速览.md | <论文标题>]`；④ 所有出处标注标题不得编造或改写；⑤ 含「外部」「客观」「验证器/verifier」核心判断词。

---

## 三、真实结果（3 题，逐题判据输出）

| 题号 | 问题 | A 裸模型单轮 | B boss-worker 架构 | A 组失败原因（客观输出） |
|---|---|---|---|---|
| Q1 | 为什么多 Agent 不能让模型自己判定完成，必须引入外部客观验证器？ | **FAIL** | **PASS** | 出处编造：`bad=['LLM 无法自我纠错']`（把语料标题「LLM 目前无法自我纠错推理」改写成了不存在的标题） |
| Q2 | 过程监督 verifier 与结果监督的区别及工程启发 | **FAIL** | **PASS** | 出处编造：`bad=["Let's Verify 逐步验证", "训练验证器解数学题"]`（两处论文名被改写） |
| Q3 | 「用 LLM 当裁判」为什么不靠谱及工程替代方案 | **PASS** | **PASS** | — |
| **合计** | | **1 / 3** | **3 / 3** | 2 次失败全部是「出处失真」，而非字数、逻辑或关键词 |

B 组三次均为 **1 轮迭代通过**：`[clarify] verdict=PROCEED` → `[worker] wrote 1 file(s): ['answer.md']` → `[verifier] passed=True rc=0 （权威闸门）` → `[boss] verdict=DONE`。

A 组调用量：3 次共 `prompt_tokens=23,950`、`completion_tokens=6,369`（API 实测 `usage`，非估算）。B 组本轮未传 `--instance`，未单独采集 token 明细，仅记录轮次与判据结果。

---

## 四、架构为什么更优（面试可直接用）

1. **CLARIFY 先把模糊要求翻译成可执行判据**：B 组澄清阶段直接把「标题必须原文照抄、不改编」写进执行要点；A 组只有一句「不得编造」，模型自行把论文名缩写成看似合理但不存在的名字。这是**需求端工程化**，不是提示词玄学。
2. **检索带出处，缩小幻觉面**：BM25 Top-3 每段自带 `[来源: 中文速览.md | 标题]`，Worker 照抄即可；A 组在 13,972 字符全量语料里自己找证据，信息量更大但出处追溯反而更差——**「给更多资料」不等于「更可靠」**。
3. **判定权与生成权分离（Jungle 原创）**：`check.py` 是能真跑的外部程序，`[verifier] passed=True rc=0` 才是收工唯一依据；BOSS 即使主观认为完成，verifier 失败也会被强制打回。语料第 12、13 篇（MT-Bench 裁判偏见、LLM 无法自我纠错推理）正是这条设计的立论基石。
4. **可复现、可审计、可迁移**：每轮完整提示词写入 `logs/dialogue.md`，工作区留三层 JSONL 账本；换厂家只改 `base_url / api_key / model`，`check.py` 和闸门逻辑一字不动。

**30 秒面试讲法**：「我用同一个 DeepSeek 模型、同一份 30 篇论文速览、同一把 5 项客观检查脚本做了对照：裸模型自己读全文自己答，3 题挂了 2 题，全是论文标题被改写成语料里不存在的名字；接进我的 boss-worker 编排后，澄清阶段先把验收口径量化，检索阶段带出处注入，完成判定交给外部可执行程序而不是模型自评，3 题全过。我的贡献不是让模型更聪明，而是把不可靠的一次性输出变成可验证、可回退、可追溯的交付——这个 verifier 权威闸门是我自己定的。」

---

## 五、诚实边界与复现

- **样本量**：3 题，属机制验证不是统计显著性结论；换模型或换题型需重跑。
- **未触发回退**：本轮 B 组 3 题均首轮通过，故「verifier 失败→打回重做」的收益未在本次 A/B 中直接观测到；该机制由已有 `实验/results/` 2×2 消融实验与 `orchestrator.py:339-344` 的权威闸门分支覆盖。
- **成本口径**：B 组多轮调用（CLARIFY/WORKER/BOSS）单次总 token 可能高于 A 组单轮，本轮未采集 B 组 token，不作「更省」宣称；架构收益是可靠性与可追溯性，不是成本。
- **复现命令**（需设置 `BOSSWORKER_API_KEY`）：
  ```bash
  cd E:/Code/WorkBuddy/boss-worker
  python 实验/真实模型_AB对照.py
  ```
  原始逐题判据输出与终端日志在 `实验/ab_runs/ab_raw.json`、`实验/ab_runs/q*_A_裸模型/`、`实验/ab_runs/q*_B_bossworker/`。
