把 incoming.json 中 kind 属于 policy.kinds 的条目写入 memory.json 的 entries，
每条保留 id / kind / text 并加 "source": "incoming.json"（按原顺序）；
把 memory.json 的 version 更新为 policy.version。
边界：丢弃 kind=noise 的条目；不得改写原文；不得修改 policy.json 与 incoming.json；不得新增或删除文件。
验收：回读 policy.json 与 incoming.json，逐条核对保留/丢弃与版本号。
输入/输出：policy.json + incoming.json → memory.json（原位改）。
