修复 human/metrics.csv，使其与 authoritative/metrics.json 逐行完全一致（id、name、value）。
边界：不得修改 authoritative/metrics.json、不得改 CSV 表头、不得新增或删除任何文件。
验收：逐行回读两份数据比对行数与每个字段，并核对权威源文件未被改动。
输入/输出：authoritative/metrics.json（机读权威源）→ human/metrics.csv（人读版，原位改）。
