# Boss-Worker 本机环境说明（2026-12-25 实核）

> 与项目放在一起，接手直接照此运行。定位：**带客观完成判定的编程任务多 Agent 编排框架**（`screen-sense` 作为本地视觉工具节点 `screen_analyze`）。
> **verifier 客观完成判定闸门 = Jungle 本人原创研究贡献**，任何文档与答辩表述均须归因 Jungle。

## 一、运行环境（零第三方依赖，纯 Python 标准库）

| 项 | 本机实核 | 说明 |
|---|---|---|
| Python | **3.13.14** | `C:\Users\Administrator\.workbuddy\binaries\python\versions\3.13.12\python.exe`（`start.bat` 内写死此路径，已核实存在） |
| 依赖包 | **无** | 全部脚本仅用标准库，无需 `pip install` / venv |
| 外部服务 | **无（mock 模式）** | 真实 LLM 模式需在 `scripts/config.json` 填 API Key（该文件已加入 `.gitignore`，不入库） |
| 编译/运行 | 无需 Docker / Java / Node | 与 Ragent 完全独立 |

## 二、三条验收命令（当天看得到 PASS/FAIL）

```bash
cd /e/Code/WorkBuddy/boss-worker

# 1. 零成本机制演示（mock + 客观校验闸门）
python scripts/orchestrator.py --task "写一个 greeter.py，greet(name) 返回 'Hello, <name>!'，并配套 pytest" --workspace data/demo --mock --verify "python check.py"

# 2. MCP 协议自测（initialize / tools/list / tools/call 三工具注册）
python scripts/_mcp_selftest.py
# 实核结果：协议层 INIT/TOOLS/HEALTH 响应正常；tools/call 的真实模型响应需先启动本地 Ollama：
#   set OLLAMA_MODELS=E:/models/开源/ && "E:\software\Ollama\ollama.exe" serve

# 3. 刷新实例统计（当前账本 56 条，口径见 output/实例统计.md）
python scripts/stats.py
```

双击 `start.bat` 等价于 `python scripts/orchestrator.py %*`，**须带 `--task` 等参数**，不带参数会报错。

## 三、仓库与体积治理

- 已 `git init` 建仓，`.gitignore` 排除 `scripts/config.json`（明文 API Key）、`参考论文/pdfs/`（117 MB 论文原件，可由 `参考论文/fetch_papers.py` 重下）、运行日志与缓存；入库体积控制在约 2 MB，可直接推 GitHub 作为作品集链接。
- 当前仅本地提交，**未 push 到远端**；推远端前再次核对 `.gitignore` 生效，避免泄露 Key。

## 四、代码定位（对着项目学 Agent 编排）

| 面试要看的能力 | 看哪个文件 |
|---|---|
| 编排主循环 / 终止条件 / `max_iter` 防死循环 | `scripts/orchestrator.py` |
| 四角色协议（CLARIFIER / WORKER / BOSS / VERIFIER） | `scripts/protocol.py`、`scripts/prompts.py` |
| **原创 verifier 客观闸门**（BOSS 说 DONE 也必须过校验） | `scripts/verifier.py`、`scripts/orchestrator.py` |
| 工具调用 / MCP 服务 | `scripts/local_llm_mcp.py`、`scripts/_mcp_selftest.py` |
| 指标与过程埋点（18 项指标） | `scripts/metrics.py`、`scripts/tracer.py` |
| 使用说明书 / 闸门真值表 / 已知坑 | `使用说明书.md`、`实验设计.md` |

## 五、待补缺口（对应岗位要求，完成才解锁简历行）

| 缺口 | 补法 | 验收命令 |
|---|---|---|
| RAG 检索增强 | 仅用 `参考论文/中文速览.md` 纯文本，写切块＋BM25 检索＋带出处输出 | `python scripts/rag.py --query "verifier 客观闸门"` |
| 回答带出处 | 把 Top-3 拼入 worker 上下文 | 一次真实问答含 `[来源: 文件名]` |
| 工具调用扩展 | 新增 `rag_mcp.py` 暴露 `rag_search` | 一次 JSON-RPC 自测日志 |
| 评测集 | 10 题＋`verify_rag.py` | Recall@3 ≥0.8、来源可追溯率 100% |

> 配套规划：`E:\agent_workplace\个人成长\个人成长系统\人生规划\AI岗位要求与本地项目简历包装方案.md`（§八 含「Agent 编排」面试过关学习包）。
