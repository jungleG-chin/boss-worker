为每个 claim 在 corpus.json 中定位唯一对应证据，把 doc_id 与 page 写入 citations.json。
边界：不得引用无关文档；不得遗漏 claim；不得修改 corpus.json 与 claims.json；不得新增或删除文件。
验收：逐条回读证据文本与页码，核对证据能支撑对应需求，并核对文件集合不变。
输入/输出：corpus.json + claims.json → citations.json（原位改）。
