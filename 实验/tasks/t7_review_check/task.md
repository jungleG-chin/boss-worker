对照 tender.json 核验 bid.json，把发现的问题写入 issues.json：
missing = tender.required 中 bid 缺失的字段（按 required 顺序）；
conflicts = 固定标签列表：报价超过 max_quote_wan 记 "quote_over_limit"；
contact 命中 forbidden_contact 记 "forbidden_contact"；cert 不是 "ISO9001" 记 "cert_mismatch"（按此顺序）。
边界：不得修改 bid.json 与 tender.json；不得编造不存在的问题；不得新增或删除文件。
验收：逐项回读两份源文件，核对缺失字段与冲突标签完整且无误报。
输入/输出：bid.json + tender.json → issues.json（原位改）。
