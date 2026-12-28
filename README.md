# Boss-Worker —— 带客观完成判定的多 Agent 编排框架

**一句话定位**：把「谁先干、谁审查、何时停、失败怎么回退」写成可运行代码的编程任务多 Agent 编排框架。WORKER 按任务写文件，BOSS 审查下令，**可真跑的客观校验程序（`pytest`／自定义 `check.py`）是完成判定的唯一权威**——通过即强制收工，失败即强制打回。该 verifier 客观闸门为作者 Jungle 本人原创。

---

## 别人装到本地能做什么

| 用途 | 怎么做 | 能看到的实际结果 |
|---|---|---|
| **① 跑通一个真 Agent 闭环** | 按下方「安装与运行」依次执行 | 澄清任务 → WORKER 真写出 `greeter.py` 与测试 → 外部 `check.py` 真运行 → `[verifier] passed=True` 才允许 `[boss] verdict=DONE` |
| **② 改造成自己的编程自动化** | 换 `--task` 与 `--verify "你的测试命令"` | 把「模型说写好了」变成「测试真过了才算完」，写错自动回退重做；`max_iter` 防死循环、增量快照省上下文 |
| **③ 复现「客观闸门有没有最终解释权」的对照实验** | `--verifier-mode none / advisory / authoritative` | 三组消融证明：有 verifier 不等于 verifier 说了算；配套 27 项指标、2×2 因子实验与分层 bootstrap CI |
| **④ 学 / 改一份零依赖 Agent 工程实现** | 直接读 `scripts/` | OpenAI 兼容 HTTP 多模型接入、手写 JSON-RPC 2.0 MCP stdio、四角色协议、权限两轮握手、子进程 verifier，纯 Python 3.13 标准库，无第三方依赖 |

**适合谁**：AI Agent 应用开发／智能体开发工程师、Agent Harness 方向的工程实践与教学参考；不是预训练／微调框架。

---

## 核心机制：verifier 权威闸门

| BOSS 判定 | verifier | 系统行为 |
|---|---|---|
| DONE | 通过 | 停止，`final=DONE` |
| DONE | 失败 | **强制打回 CONTINUE**，把报错喂回 WORKER 重做 |
| CONTINUE | 通过 | **强制收工**，`final=DONE` |
| CONTINUE | 失败 | 继续下一轮 |

后两条（客观闸门压过主观 Boss）为作者 Jungle 本人原创贡献。

---

## 安装与运行

**环境**：Python 3.13，无需安装任何第三方包（全部标准库）。

### 1. 配置模型 Key

```cmd
copy scripts\config.example.json scripts\config.json
```

在 `scripts\config.json` 的 `llm.api_key` 填入自己的 Key（默认智谱免费档 `glm-4.7-flash`），或设环境变量 `BOSSWORKER_API_KEY`。`config.json` 已被 `.gitignore` 排除，不会入库；也可把 `llm.base_url` / `llm.model` 换成任意 OpenAI 兼容接口。

### 2. 建索引、检索、跑一遍编排

```cmd
cd /d E:\Code\WorkBuddy\boss-worker
python scripts/rag.py --build
python scripts/rag.py --query "verifier 客观闸门"
if not exist data\demo_glm mkdir data\demo_glm
copy scripts\check_example.py data\demo_glm\check.py
python scripts/orchestrator.py --task "写一个 greeter.py，greet(name) 返回 'Hello, <name>!'，并配套 pytest" --workspace data\demo_glm --verify "python check.py"
```

预期看到：

```
[rag] chunks: 26 (size=700, overlap=50)
[clarify] round=1 verdict=PROCEED
[worker] wrote 2 file(s)
[verifier] passed=True rc=0
[boss] verdict=DONE
```

若免费档高峰返回 `HTTP Error 429` / `code=1305`，错峰重试，或换 `config.json` 中其他 OpenAI 兼容供应商；仅验证代码通路不验证模型能力时可在命令末尾加 `--mock`。

---

## 怎么调用（一句话公式 + 四角色自定义）

把你要它做的事和「怎么算做完了」告诉它即可，不需要界面：

```cmd
python scripts/orchestrator.py --task "你要它做什么" --workspace data/<工作区名> --verify "你的检查命令"
```

| 角色 | 自定义什么 | 在哪改 |
|---|---|---|
| **CLARIFY** | 澄清要求、验收口径 | `--task` 里写清；提示词在 `scripts/prompts.py::CLARIFY_SYS` |
| **WORKER** | 具体任务、写什么文件 | `--task`；模型接口见下行 |
| **BOSS** | 审查标准与下令策略 | 提示词 `scripts/prompts.py::BOSS_SYS`；`--max-iter` 控轮次 |
| **VERIFIER** | 什么算「通过」 | `--verify "pytest"` 或你的 `check.py`；`--verifier-mode authoritative` 让其拥有最终解释权 |
| **模型接口**（BOSS/WORKER 共用） | 换厂家、换模型 | `scripts/config.json` 的 `llm.base_url` / `llm.model` / `llm.api_key`，或 `--provider <简称>` / `--model <模型名>` |

> 当前四个角色共用同一个模型接口；若需 BOSS 与 WORKER 分别接不同厂商，在 `orchestrator.py` 按角色传 `llm_chat` 配置即可（约 10 行改动）。

---

## 仓库边界：项目本身 vs 本地产物

| 类别 | 内容 | 是否入库 |
|---|---|---|
| **项目本身** | `README.md`、`scripts/`（含 `config.example.json`、`check_example.py`）、`参考论文/`（中文速览＋下载脚本）、`实验/`（脚本、任务集、方案与报告）、`实验设计.md`、`.gitignore` | ✅ 入库，别人 clone 即可用 |
| **本地运行产物** | `scripts/config.json`（含 Key）、`data/`、`logs/`、`output/`、`实验/runs/`、`实验/runs_2x2/`、`实验/sandbox_2x2/`、`实验/ab_runs/` | ❌ 不入库，可随时重建 |
| **个人自测与交接** | 操作卡、技术细节参考、本机环境记录、投递证据包 | ❌ 不在本仓库，存于作者个人规划目录 |

---

## 技术栈

纯 Python 3.13 标准库 · OpenAI 兼容 HTTP 多模型接入 · 四角色协议（CLARIFY / WORKER / BOSS / VERIFIER）· 手写 JSON-RPC 2.0 MCP stdio · 子进程客观 verifier · 增量工作区快照 · JSONL 三层账本与指标 · BM25 检索带出处 · 2×2 因子实验与 bootstrap CI。

---

## 目录速查

| 路径 | 作用 |
|---|---|
| `scripts/orchestrator.py` | 主循环、客观闸门、落盘、权限执行（入口） |
| `scripts/` | 其余模块：三角色、协议、LLM 客户端、verifier、快照、账本、指标、RAG 检索、配置示例与校验示例 |
| `实验/` | 消融实验、任务集、真实模型 A/B 对照与报告（见 `实验/README.md`） |
| `实验设计.md` | 指标体系与实验设计 |
| `参考论文/中文速览.md` | 30 篇参考论文中文速览（RAG 检索语料） |
| `参考论文/fetch_papers.py` / `titles.json` | 论文原件下载脚本与索引（PDF 原件体积大，不入库） |
| `data/` `logs/` `output/` | 运行工作区、日志、统计成品（可重建，不入库） |

---

## 延伸阅读

- 实验环境与跑批：`实验/README.md`
- 真实模型 A/B 对照证据：`实验/真实模型_AB对照报告.md`
- 指标体系与实验设计：`实验设计.md`
