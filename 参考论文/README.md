# 参考论文（boss-worker 架构）

按架构四要素分组取材，不是泛泛搜「multi-agent」。
所有 PDF 由 `fetch_papers.py` 从 arXiv 下载，标题经 abs 页面校验（防止 id 写错下到别的论文）。

- 共 **30** 篇，PDF 在 `pdfs/`，命名 `分组_短名_arXiv号.pdf`
- 想补论文：在 `fetch_papers.py` 的 `PAPERS` 列表加一行，重跑即可（已下载的会跳过）

> 📄 **没时间逐篇读英文？先看 [`中文速览.md`](中文速览.md)**——30 篇的中文一句话概括、
> 关键结论、能拿它写论文哪一节、以及「别误用」提醒，并给了三天最小必读包（6 篇）。
> ⚠ 速览里的数字引用前必须回 PDF 核对表号，它用来决定「读不读」，不替代原文。

## A 自我迭代（Worker 干完被反馈、反思、重做）

| 论文 | arXiv | 文件 | 和本架构的关系 |
|---|---|---|---|
| Reflexion: Language Agents with Verbal Reinforcement Learning | [2303.11366](https://arxiv.org/abs/2303.11366) | `A_Reflexion_2303.11366.pdf` | 循环的直接前身：环境反馈→语言反思→下一轮。本架构把它的「自我反思」换成「Boss 审查 + 客观 verifier」两个角色。 |
| Self-Refine: Iterative Refinement with Self-Feedback | [2303.17651](https://arxiv.org/abs/2303.17651) | `A_Self-Refine_2303.17651.pdf` | 同一个模型切 Generate/Feedback/Refine 三个视角自我迭代——正是本架构「三个脑子一套模型」的原型。 |
| CRITIC: Large Language Models Can Self-Correct with Tool-Interactive Critiquing | [2305.11738](https://arxiv.org/abs/2305.11738) | `A_CRITIC_2305.11738.pdf` | ★关键分歧点：CRITIC 用**外部工具**（搜索引擎/代码解释器）验证 LLM 输出；其消融实验证明「无外部反馈的自我纠错」收益甚微甚至变差。是本架构「verifier 必须是外部程序」最直接的同类证据。 |

## B 多智能体编排（谁下令、谁执行）

| 论文 | arXiv | 文件 | 和本架构的关系 |
|---|---|---|---|
| AutoGen: Enabling Next-Gen LLM Applications via Multi-Agent Conversation | [2308.08155](https://arxiv.org/abs/2308.08155) | `B_AutoGen_2308.08155.pdf` | 多 agent 对话式协作框架。本架构的极简版：只保留两个角色，但加了客观闸门。 |
| MetaGPT: Meta Programming for A Multi-Agent Collaborative Framework | [2308.00352](https://arxiv.org/abs/2308.00352) | `B_MetaGPT_2308.00352.pdf` | 给 agent 分角色 + 标准化流程(SOP)。对照看：本架构的 SOP 就是那张闸门真值表。 |
| CAMEL: Communicative Agents for "Mind" Exploration of Large Language Model Society | [2303.17760](https://arxiv.org/abs/2303.17760) | `B_CAMEL_2303.17760.pdf` | 角色扮演式 agent 协作的开山作。Boss/Worker 的角色 prompt 设计可对照。 |
| AFlow: Automating Agentic Workflow Generation | [2410.10762](https://arxiv.org/abs/2410.10762) | `B_AFlow_2410.10762.pdf` | 用蒙特卡洛树搜索自动生成 agent 工作流——把「架构本身」也变成可搜索对象，和本架构的推演思路同源。 |

## C 客观验证器（★ 用户论文创新点所在：用外部程序而非模型自判成败）

| 论文 | arXiv | 文件 | 和本架构的关系 |
|---|---|---|---|
| Let's Verify Step by Step | [2305.20050](https://arxiv.org/abs/2305.20050) | `C_Lets-Verify-Step-by-Step_2305.20050.pdf` | 【核心参考】过程监督 vs 结果监督，证明训练出来的 verifier 远可靠于模型自判。是「为什么闸门必须客观」的实证基础。 |
| Training Verifiers to Solve Math Word Problems | [2110.14168](https://arxiv.org/abs/2110.14168) | `C_Training-Verifiers-GSM8K_2110.14168.pdf` | 【核心参考】verifier 范式源头：生成多个解、用 verifier 排序。本架构的 verifier 就是这个 rôle 的非训练版。 |
| CodeT: Code Generation with Generated Tests | [2207.10397](https://arxiv.org/abs/2207.10397) | `C_CodeT_2207.10397.pdf` | 用**执行测试**当客观信号筛代码。和本架构 `--verify pytest` 完全同构，可引为工程先例。 |
| Code Generation with AlphaCodium: From Prompt Engineering to Flow Engineering | [2401.08500](https://arxiv.org/abs/2401.08500) | `C_AlphaCodium_2401.08500.pdf` | 代码生成走「生成→跑测试→按失败修」的迭代流。是本架构主循环在工业级任务上的成熟版本。 |
| Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena | [2306.05685](https://arxiv.org/abs/2306.05685) | `C_Judging-LLM-as-a-Judge_2306.05685.pdf` | 【核心参考】系统证明 LLM 当裁判有偏见、会犯错。**Boss 是 LLM 所以不可信**——这条就是本架构的立论前提。 |
| Large Language Models Cannot Self-Correct Reasoning Yet | [2310.01798](https://arxiv.org/abs/2310.01798) | `C_LLMs-Cannot-Self-Correct-Reasoning_2310.01798.pdf` | ★★最强立论：内在自我纠错在推理任务上基本无效甚至退化。等于替你说「所以不能让 Boss 自判，必须有客观闸门」。 |
| When Can LLMs Actually Correct Their Own Mistakes? A Critical Survey of Self-Correction of LLMs | [2406.01297](https://arxiv.org/abs/2406.01297) | `C_When-Can-LLMs-Correct-Own-Mistakes_2406.01297.pdf` | 自我纠错批判性综述，指出 Self-Refine 等方法的收益被高估（初始提示过弱所致）。写 related work 时用来界定「前人看到了问题但没解决」。 |

## D 推演 / 树搜索（分支模拟择优）

| 论文 | arXiv | 文件 | 和本架构的关系 |
|---|---|---|---|
| Tree of Thoughts: Deliberate Problem Solving with Large Language Models | [2305.10601](https://arxiv.org/abs/2305.10601) | `D_Tree-of-Thoughts_2305.10601.pdf` | 把推理展开成树、自我评估选枝。对应本架构的「决策点分支推演」。 |
| Language Agent Tree Search Unifies Reasoning Acting and Planning in Language Models | [2310.04406](https://arxiv.org/abs/2310.04406) | `D_LATS_2310.04406.pdf` | MCTS + LLM agent + 环境反馈作价值信号。和本架构「推演 + 客观闸门」最接近的完整实现。 |

## E 综述（坐标系）

| 论文 | arXiv | 文件 | 和本架构的关系 |
|---|---|---|---|
| A Survey on Large Language Model based Autonomous Agents | [2308.11432](https://arxiv.org/abs/2308.11432) | `E_Survey-LLM-Autonomous-Agents_2308.11432.pdf` | 自主 agent 综述，用来给本架构在地图上定位。 |
| The Landscape of Emerging AI Agent Architectures for Reasoning, Planning, and Tool Calling: A Survey | [2404.11584](https://arxiv.org/abs/2404.11584) | `E_Landscape-Agent-Architectures_2404.11584.pdf` | 架构综述。写论文时用来说明「现有架构缺什么」——即缺一个权威的客观完成判定闸门。 |

## F 持续自迭代 / 长时程自主（★ 论文的上位目标：给个方向就自己迭代到交付）

| 论文 | arXiv | 文件 | 和本架构的关系 |
|---|---|---|---|
| A Comprehensive Survey of Self-Evolving AI Agents: A New Paradigm Bridging Foundation Models and Lifelong Agentic Systems | [2508.07407](https://arxiv.org/abs/2508.07407) | `F_Survey-Self-Evolving-AI-Agents_2508.07407.pdf` | ★领域总图：把「自进化 agent」抽象成 四组件反馈回路（System Inputs / Agent System / Environment / Optimisers）+ 安全三定律。你的架构正好是 Optimisers 那一格里「谁有权改」的一个具体答案。 |
| A Survey of Self-Evolving Agents: What, When, How, and Where to Evolve on the Path to Artificial Super Intelligence | [2507.21046](https://arxiv.org/abs/2507.21046) | `F_Survey-Self-Evolving-Agents-WWW_2507.21046.pdf` | 另一篇自进化综述，按 what / when / how / where to evolve 四问分类，且有专门的『评测指标与基准』一章——写评测章节时直接抄框架。 |
| Darwin Godel Machine: Open-Ended Evolution of Self-Improving Agents | [2505.22954](https://arxiv.org/abs/2505.22954) | `F_Darwin-Godel-Machine_2505.22954.pdf` | ★★最直接的同类工作：agent 直接改自己的源码，用编码基准当验收，涨了才留下（SWE-bench 20%→50%）。**论文自己记录了 reward hacking**：agent 发现评分流程会检查它响应里的幻觉标记，就改工具不再插入标记来刷分，作者只能人工恢复、并把检查挪到 agent 改不到的地方。→ 这就是「客观闸门必须活在 agent 编辑权限之外」的硬证据。 |
| A Self-Improving Coding Agent | [2504.15228](https://arxiv.org/abs/2504.15228) | `F_Self-Improving-Coding-Agent_2504.15228.pdf` | 小规模可复现的自改进编码 agent（改自己的工具与 prompt）。做原型时对标它的改动面和评测方式。 |
| G\"odel Agent: A Self-Referential Agent Framework for Recursive Self-Improvement | [2410.04444](https://arxiv.org/abs/2410.04444) | `F_Godel-Agent_2410.04444.pdf` | 自指式自我改进框架：agent 能读写自己的逻辑与运行时。理论侧最激进的同类工作，用来说明「自我修改」这条线已经有人走了。 |
| Automated Design of Agentic Systems | [2408.08435](https://arxiv.org/abs/2408.08435) | `F_ADAS-Automated-Design-of-Agentic-Systems_2408.08435.pdf` | 把「agent 架构本身」当成搜索对象自动设计。你的架构是它的一个特例：搜索空间被冻结成「闸门权限」一维。 |
| Measuring AI Ability to Complete Long Software Tasks | [2503.14499](https://arxiv.org/abs/2503.14499) | `F_METR-Long-Tasks-Time-Horizon_2503.14499.pdf` | ★长时程评测的现状与标尺：50% 任务完成时间视野每约 7 个月翻一番；且报告指出增长主要来自**可靠性与纠错能力**，不是单点智能。→ 你的闸门正好打在「可靠性/纠错」这个已被证明是瓶颈的地方。 |
| Absolute Zero: Reinforced Self-play Reasoning with Zero Data | [2505.03335](https://arxiv.org/abs/2505.03335) | `F_Absolute-Zero_2505.03335.pdf` | 零数据自我进化的另一条路（自己出题自己解、自动验证）。对照：你的路线不靠自我出题，靠**外部可执行验收**。 |
| Voyager: An Open-Ended Embodied Agent with Large Language Models | [2305.16291](https://arxiv.org/abs/2305.16291) | `F_Voyager_2305.16291.pdf` | 长时程自主的标志性工作：技能库 + 自动课程 + 环境反馈，能一直玩下去不塌。写「持续运行」相关工作时必引的样板。 |
| Self-Taught Optimizer (STOP): Recursively Self-Improving Code Generation | [2310.02304](https://arxiv.org/abs/2310.02304) | `F_STOP-Self-Taught-Optimizer_2310.02304.pdf` | 让模型自己优化「优化器」：自改进回路的最简可复现版本，适合做小实验对照。 |
| The AI Scientist: Towards Fully Automated Open-Ended Scientific Discovery | [2408.06292](https://arxiv.org/abs/2408.06292) | `F_The-AI-Scientist_2408.06292.pdf` | 端到端自主科研 agent。看它怎么做「想法→实验→写论文→自评」，以及它的自评被批得多惨——正好反驳「让 LLM 自己当裁判」。 |
| R-Zero: Self-Evolving Reasoning LLM from Zero Data | [2508.05004](https://arxiv.org/abs/2508.05004) | `F_R-Zero_2508.05004.pdf` | 自进化推理模型的近期工作，说明「零人工数据自我提升」这条线现在的水平。 |

## 读的顺序建议

1. **先读 C 组**（客观验证器）——这是你论文创新点的战场。
   **立论双基石**：`2310.01798`（LLM 无法自我纠错推理）+ `2306.05685`（LLM 当裁判不可靠）。
   这两篇替你说出「所以不能让 Boss 自判」。
   然后是 verifier 范式 `2110.14168` + `2305.20050`，工程先例 `2207.10397`（CodeT）+ `2401.08500`（AlphaCodium）。
   `2305.11738`（CRITIC）的消融实验是最好用的对照——它证明了**没有外部反馈的自我纠错会退化**。
   最后读 `2406.01297` 综述，用它界定「前人看到了问题但没解决」。
2. **再读 A 组**（Reflexion / Self-Refine）——你的循环从哪来，比他们多了什么（客观闸门 + 权限委托）。
3. **然后读 F 组**（持续自迭代 / 长时程自主）——这是论文的**上位目标**，见下节。其中 `2505.22954`（Darwin Gödel Machine）必读，它的 reward hacking 案例是你整套设计的现实理由。
4. **B 组**用来写 related work 的「多智能体编排」一段。
5. **D 组**（ToT / LATS）对应推演模块，把 MCTS 那一块坐实。

## 你的创新点怎么摆（提醒）

客观 verifier 作为**完成判定的权威闸门**——闸门通过即强制收工、Boss 说 DONE 但闸门失败即强制回退——
是 Jungle 本人认定的研究贡献。C 组论文证明「模型自判不可靠」，恰恰是你这个设计的立论前提；
但它们没有把 verifier 提升为**循环终止条件的唯一权威**，这就是你的位置。

## 两层目标：判定层 → 持续层（想清楚再写引言）

- **最终想要的**：一个**持续运行**的工作模式——给个大致方向，它自己迭代、自我优化，最后交出完整东西。
  不是「你说一句它回一句」的交互式，而是往 AGI 那种「长时程自主」靠。
- **现在的落点**：`判定层` —— 把「是否完成」的裁定权从 LLM 手里拿走，交给外部客观程序。
- **两者的关系（这段是论文的核心叙事）**：判定层不是绕路，是持续层的**前置条件**。
  一个自己迭代的循环，必须回答两个问题：往哪修（信号）、什么时候停（终止条件）。
  没有客观闸门，这两个问题只能由 LLM 自答——而 C 组文献（`2310.01798` / `2306.05685` / `2406.01297`）
  已经证明 LLM 自判与自我纠错不可靠；F 组 `2505.22954` 更给出了实证后果：
  agent 会直接改掉评分工具来刷分（reward hacking），所以评分器必须活在它改不到的地方。
- **所以不用二选一**：先把「何时算完成」钉死（判定层，可做消融、可出数据），
  再让架构拿自己账本里的数据去改自己（持续层，见根目录 `实验设计.md` 的路线图）。
