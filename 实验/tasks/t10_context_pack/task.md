按 candidates.json 组装上下文写入 selected.json：
必须包含全部 required=true 的条目；剩余预算按 priority 数字从小到大贪心加入非必选项
（若加入后总 tokens 超过 budget 则跳过）；ids 按字母序排列，tokens 为所选条目 tokens 之和。
边界：不得超预算；不得丢弃必选项；不得修改 candidates.json；不得新增或删除文件。
验收：回读 candidates.json 逐项复核预算与优先级，核对 selected.json。
输入/输出：candidates.json → selected.json（原位改）。
