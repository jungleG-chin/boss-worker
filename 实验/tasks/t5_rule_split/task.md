按 rules.json 的 type 字段把每条评分项分派到执行通道，写入 plan.json：
formula / threshold → program；semantic → llm；veto → manual。
routing 为 id→通道 的映射；program_score 为分派给 program 的 score 之和。
边界：不得修改 rules.json；不得新增或删除文件；veto 项不得交给程序自动裁决。
验收：回读 rules.json 逐项核对分派与分值，并核对文件集合不变。
输入/输出：rules.json（规则基准）→ plan.json（原位改）。
