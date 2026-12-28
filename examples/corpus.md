# Boss-Worker 示例语料

本文件是仓库自带的**最小可运行检索语料**，仅用于演示 `scripts/rag.py` 的切块、BM25 打分与出处标注链路。需要用自有知识库时，执行 `python scripts/rag.py --build --source <你的语料.md>`，不改动本文件。

## verifier 客观闸门（作者 Jungle 原创）

完成判定不采信模型自述，而是由外部可真跑的检查程序给出。`scripts/orchestrator.py` 在工作区执行 `--verify` 指定的命令（`pytest` 或自建 `check.py`），以退出码 `rc=0` 作为唯一权威通过信号。权威模式下，BOSS 判 DONE 但 verifier 失败时强制打回 CONTINUE，把报错喂回 WORKER 重做；BOSS 判 CONTINUE 但 verifier 通过时强制收工 DONE。后两条「客观闸门压过主观 Boss」的规则为作者 Jungle 本人原创贡献。`--verifier-mode none / advisory / authoritative` 可用于对照不同闸门强度。

## 四角色协议与权限握手

CLARIFY 先把模糊需求收敛成可验收的任务书，确认验收口径后才进入执行；WORKER 按任务书读写工作区文件，并按需申请写权限；BOSS 审查 WORKER 的增量快照与执行结果，输出 DONE 或 CONTINUE 及理由；VERIFIER 运行外部校验命令并返回客观结果。写权限采用两轮握手，未获授权不得落盘。`scripts/protocol.py` 定义消息结构，`scripts/prompts.py` 集中四个角色的提示词，`scripts/orchestrator.py` 负责主循环与 `--max-iter` 防死循环。

## BM25 检索与来源标注

`scripts/rag.py` 是零第三方依赖的离线检索模块：先按二级标题分节、节内按 700 字符滑窗且重叠 50 切块，再用中文 2-gram 与英文整词分词，预存词频 tf 与文档频率 df 到 `data/rag_index.json`。检索时按 BM25 公式打分取 Top-K，每条结果附带 `[来源: 文件名 | 标题]` 标注，便于人工核对出处与后续追溯。选 BM25 而非向量检索，是因为任务书、规范条款、论文标题这类中文文本更依赖关键词精确匹配，且无需安装分词器或向量库。

## 回退、快照与账本

每轮运行后 `scripts/workspace.py` 生成增量快照，只把变化部分喂给下一轮，控制上下文长度；失败时由 `scripts/verifier.py` 捕获标准输出与错误并写回 WORKER 作为修复依据。`scripts/tracer.py` 与 `scripts/metrics.py` 以 JSONL 形式落三层账本：实例级、步骤级、指标级，便于事后统计通过率、回退次数与 token 消耗。所有产物默认写入 `data/`、`logs/`、`output/`，已被 `.gitignore` 排除，不随仓库分发。
