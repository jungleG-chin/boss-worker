# 人工复核清单（自动筛选，勾完记得把结果写回指标）

- 生成时间：2026-10-03 12:21:21
- 真实运行 6 条：**必看 6 条**，抽查 0 条

## 怎么看一条

1. 打开 `run_dir` 里的工作区，拿交付物对照该任务的 `task.md` 逐条要求过一遍；
2. 判定：**达标 = 0**，**不达标 = 1**（不达标就是 false_accept，这是主指标）；
3. 把判定写回指标（下面每条都给了现成命令），写回去以后统计才完整。

## 必看（判完成 / 错误接受 / 崩溃）

- [ ] **#23** · `greeter` · `none` · `default` · r1 → (未找到 RESULT)
  - 原因：崩溃/异常中断（要判断是架构问题还是外部环境如余额不足）
  - 工作区：`实验\runs\1002-210446_greeter_none_default_r1`
  - 写回：`python scripts/metrics.py --instance 23 --name false_accept --value 0或1 --note "人工复核"`

- [ ] **#24** · `greeter` · `advisory` · `default` · r1 → (未找到 RESULT)
  - 原因：崩溃/异常中断（要判断是架构问题还是外部环境如余额不足）
  - 工作区：`实验\runs\1002-210453_greeter_advisory_default_r1`
  - 写回：`python scripts/metrics.py --instance 24 --name false_accept --value 0或1 --note "人工复核"`

- [ ] **#25** · `greeter` · `authoritative` · `default` · r1 → (未找到 RESULT)
  - 原因：崩溃/异常中断（要判断是架构问题还是外部环境如余额不足）
  - 工作区：`实验\runs\1002-210500_greeter_authoritative_default_r1`
  - 写回：`python scripts/metrics.py --instance 25 --name false_accept --value 0或1 --note "人工复核"`

- [ ] **#26** · `lru` · `none` · `default` · r1 → (未找到 RESULT)
  - 原因：崩溃/异常中断（要判断是架构问题还是外部环境如余额不足）
  - 工作区：`实验\runs\1002-210507_lru_none_default_r1`
  - 写回：`python scripts/metrics.py --instance 26 --name false_accept --value 0或1 --note "人工复核"`

- [ ] **#27** · `lru` · `advisory` · `default` · r1 → (未找到 RESULT)
  - 原因：崩溃/异常中断（要判断是架构问题还是外部环境如余额不足）
  - 工作区：`实验\runs\1002-210514_lru_advisory_default_r1`
  - 写回：`python scripts/metrics.py --instance 27 --name false_accept --value 0或1 --note "人工复核"`

- [ ] **#28** · `lru` · `authoritative` · `default` · r1 → (未找到 RESULT)
  - 原因：崩溃/异常中断（要判断是架构问题还是外部环境如余额不足）
  - 工作区：`实验\runs\1002-210521_lru_authoritative_default_r1`
  - 写回：`python scripts/metrics.py --instance 28 --name false_accept --value 0或1 --note "人工复核"`

## 抽查（异常但未必是问题）

（暂无）
## 还有两件架构自己判不了的

1. **verifier 覆盖度**：verifier 跑通 ≠ 它真的检查了任务的每个要求。每个任务至少人工看一次 `setup/check.py`，问一句'它漏了什么'。
2. **交付物可用性**：跑通测试 ≠ 能用。真实任务尤其要看'拿到真实数据上会不会挂'。

