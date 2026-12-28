# 实验环境（专供 boss-worker 架构的消融实验）

一个**独立于日常使用**的实验文件夹：任务集、跑批驱动、原始数据、汇总表都在这里，
跟平时"用架构干活"的账本（`data/instances.jsonl`）分开，免得实验数据和日常数据混在一起。

> **扩展实验（2026-12-26）**：`软件补偿硬件_2x2实验方案.md` —— 模型档位（轻量/强档）× 架构（裸跑/WorkBuddy 架构）的 2×2 因子设计，含 4 个可回读任务与 1 个边界任务、交互效应统计口径与结果判读表；复用本目录跑批工具，指标定义仍以 `../实验设计.md` 为准。轨道 A 已实装于 `sandbox_2x2/`（合成沙箱 + `runner_2x2.py` + `analyze_2x2.py`），用本机 DeepSeek 双档 `deepseek-flash` / `deepseek-v4-pro` 跑批。
> **岗位对齐扩充（2026-12-26）**：`build_jobs.py` 按合肥/芜湖/杭州真实 AI Agent 岗位要求追加 T5–T12 共 8 个任务（规则分工、证据定位、一致性 Review、异常重试与人工确认、多层记忆、上下文裁剪、评测回归、知识库入库），与 T1–T4 合计 12 个合成任务，全部经 `--precheck` 双向自检；自动汇总见 `results/summary_2x2.md`（投递用个人材料不随开源目录分发）。

## 一分钟上手

```bash
cd E:/Code/WorkBuddy/boss-worker

python 实验/verify_experiment_env.py        # ① 先证明环境可用（零成本）
python 实验/run_experiment.py --precheck    # ② 证明每个 verifier 能抓到错（零成本）
python 实验/run_experiment.py --mock --repeats 1          # ③ 零成本冒烟，看跑批通不通
python 实验/cost_estimate.py --tasks 20 --repeats 3       # ④ 先算钱
python 实验/run_experiment.py --provider deepseek --api-key sk-xxx   # ⑤ 真跑
python 实验/run_experiment.py --review      # ⑥ 生成人工复核清单
```

## 目录结构

```
实验/
├── README.md               本文件（含准备清单）
├── 人工复核指南.md          哪些项架构判不了、必须自己看
├── run_experiment.py       跑批驱动：任务 × 三组 × 模型 × 重复
├── cost_estimate.py        跑批前先算钱（用实测 token 或假设值）
├── new_task.py             把一个真实任务变成任务目录骨架
├── verify_experiment_env.py 客观校验实验环境本身可用（零成本）
├── configs/
│   ├── experiment.json     默认矩阵（任务/组/重复/温度）
│   └── models.json         模型注册表（含单价，用于算预算）
├── tasks/                  任务集（每个任务一个目录）
│   └── <name>/
│       ├── task.md         给 Worker 的任务描述
│       ├── verifier.txt    客观校验命令（一行，如 python check.py）
│       ├── setup/          预置进工作区的文件（如 check.py）
│       ├── gold/           正确解（只用于 verifier 自检）
│       └── broken/         错误解（只用于 verifier 自检）
├── runs/                   每次运行的工作区 + run.log（可回溯）
└── results/
    ├── raw.csv             每次运行一行（论文表格的数据源）
    ├── summary.md          按组聚合（自动汇总，勿手改）
    └── needs_review.md     人工复核清单（自动筛选，勾完写回指标）
```

## 你要准备的东西

### 1. 模型（现在最要紧的一件事）

| 角色 | 推荐 | 单价（USD/百万 token，2026-10-02 查的） | 说明 |
|---|---|---|---|
| **主模型（必须有）** | `deepseek-flash`（DeepSeek V4.1-Flash） | 输入 0.15 / 输出 0.60 | 便宜，且返回 `usage`（token 是**实测值**不是估算）。⚠ 旧名 `deepseek-chat` 已于 2026-07-24 下线，别再用 |
| **第二模型（强烈建议）** | `deepseek-v4-pro` 或 `glm-4.6` | 0.66/1.98 或 0.60/2.20 | 回答"换个模型结论还成立吗" |
| 备选 | `glm-4.5-air` | 0.13/0.85 | 预算吃紧时用 |
| 别用 | `glm-4-flash`（免费档） | 0 | 只适合冒烟：能力弱会**低估**架构 |

- 你的智谱 key 现在的状态是 **429 + code 1113 = 余额不足**（不是限流），充值才可用。
- 密钥**别写进 config.json**：`set BOSSWORKER_API_KEY=sk-xxx`，或 `--api-key sk-xxx`。
- 单价写在 `configs/models.json`，跑批前自己再核一次（价格会变）。

### 2. 任务集（最花时间的一项）

**任务集 = 一组"能被客观判对错的小任务"，是实验的自变量载体。**
理由：你没法用"写个好东西"这种主观任务做消融——三组跑完没法比谁更好。
所以每个任务都必须配一个**客观 verifier**（跑一遍、退出码 0/1），
这样"完成没完成"才有唯一答案，三组之间才有可比性。

现有 3 个示例：

| 任务 | 干什么 | verifier |
|---|---|---|
| `greeter` | 写 `greet(name)` 返回 `Hello, <name>!` | `check.py` 真调一次函数比字符串 |
| `lru` | 实现 LRU 缓存（get/put） | `check.py` 跑一组操作序列断言命中/淘汰 |
| `kcard` | **真实任务示例**：把 `cards.md` 解析成含四字段的 `cards.json` | `check.py` 自带 fixture，断言 2 条 × 4 字段 |

前两个是**玩具任务**（可控、廉价、适合debug跑批）；
第三个是从你真实的「408/数学知识卡」流程里抽的**真实任务**——
真实任务的特点是你得**自己写 verifier**，这才是论文里要补的那一组。

扩任务用骨架，别手写：

```bash
python 实验/new_task.py --name <名字> --desc "<任务描述>"
# 然后：写 setup/check.py → 放 gold/ 和 broken/ → python 实验/run_experiment.py --precheck
```

`--precheck` 会强制要求**正确解 rc=0、错误解 rc!=0**：
抓不出错说明 verifier 是摆设，这个任务不许进实验。（实例 #10 就是这么死的。）

### 3. 预算

```bash
python 实验/cost_estimate.py --tasks 20 --repeats 3 --models deepseek-flash,deepseek-v4-pro --budget 100
```

当前量级（按实测/mock 估算的每次 ~2.2k prompt + ~0.4k output token）：
**20 任务 × 3 组 × 3 重复 = 180 次 ≈ ¥0.7**，再加第二模型跑一遍 ≈ **总共 ¥1.7**。
就算实际比估算贵 10 倍也才十几块——**100 块绰绰有余**，
真正的成本是你的时间和人工复核。

### 4. 第二模型是什么意思

指的是**把整个实验矩阵再拿另一个模型跑一遍**（Boss 和 Worker 都换成它）。
因为你的架构里 Boss/Worker 是同一个模型，换模型 = 换掉整个"脑"。
只用一个模型，结论只能说"在 DeepSeek-Flash 上成立"；
再跑一个模型，才能说"换模型也成立"——这就是**外部效度**。

省钱做法：**主模型跑全矩阵 ×3 次重复，第二模型只跑 ×1 次**
（`--models deepseek-flash,deepseek-v4-pro`，脚本自动让第二个模型只跑 1 次）。

### 5. 人工复核

架构只能记"它说自己完成了"和"verifier 的退出码"，
但"交付物是不是真的达标"它判不了——这一项（`false_accept`）必须你来看。

- 看什么、怎么判、怎么写回：**`人工复核指南.md`**
- 自动筛好的逐条清单：`python 实验/run_experiment.py --review` → `results/needs_review.md`
- 时间预算：180 次里约一半判完成，每条 1-3 分钟 → **预留 2-4 小时，分批看**

### 6. 真实任务

用你平时真让 agent 干的事（切 PDF、解析知识卡、写统计脚本、跑数据处理）。
关键是每件事都要能配一个可跑的 verifier：

- ✅ 好：有明确输入输出的程序类任务（"读 X 产出 Y，Y 满足 Z"）
- ❌ 难：主观创作类（"帮我写篇文章"）——没法客观判对错，先别进消融矩阵

建法同 2：`python 实验/new_task.py --name xxx --desc "..."`，
然后**自己写 check.py**（这就是"verifier 不是白送的"那一组，论文里要单独报）。

### 7. 温度（temperature）是什么、为什么要压低

temperature 是模型的"随机程度"：越高，同一个问题每次回答越不一样。
实验里每个组合要**重复跑 3 次取平均**，是为了消除偶然波动；
如果温度高，3 次之间本来就差很多，你分不清差异是**闸门造成的**还是**随机造成的**。

所以：`configs/experiment.json` 里默认 `temperature: 0.2`（日常聊天用 0.7 无所谓，
出数据必须压低）。跑批时会自动传给模型，不用手动加参数。

## 跑完以后数据在哪

- `results/raw.csv`：每次运行一行，含 `mode / model / real / instance / final / iterations / gate_interceptions / gate_force_stops / advisory_overrides / false_accept_auto / crashed / tokens`。
- `results/summary.md`：按组聚合出**完成率 / 错误接受率 / 闸门拦截率 / 平均轮数 / token**，这就是论文主表。
- 每次运行还登记了一个 instance id，过程轨迹在 `data/process/<id>.jsonl`、指标在 `data/metrics/<id>.jsonl`，随时可回溯单条样本是怎么走下来的。

统计口径（做显著性检验时）：`false_accept` 是二值比例 → Fisher 精确检验；
`iterations`/token 非正态 → 报中位数 + Mann-Whitney U。详见根目录 `实验设计.md`。

## 诚实边界（别装作没有）

1. **mock 数据不进统计**：`--mock` 的行标 `real=0`，`summary.md` 自动排除，且 token 是估算值。
2. **verifier 错了，整组数据就废了**：所以有 `--precheck`。新加任务必须先过这一关。
3. **崩溃样本照记**：`crashed=1` 的行留在表里，不要把跑挂的删掉——删了就是幸存者偏差。
4. **样本量**：个位数只能说明机制可用，做不了显著性检验；攒到几十次再谈结论。
5. **答辩会被追问的三件事**（毕设/复试都适用）：换模型还成立吗？verifier 覆盖了多少？失败样本去哪了？
