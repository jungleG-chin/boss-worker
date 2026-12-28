把 raw_docs.json 清洗切片后写入 kb.json 的 chunks：
先对每条 text 去首尾空白，再按中文句号「。」切分（每句保留句号），丢弃空句；
每个 chunk 为 {"chunk_id": "<doc_id>_p<page>_<序号>", "doc_id": ..., "page": ..., "text": ...}。
kb.version 保持 "v1" 不变。
边界：不得改写原句文字；不得丢失 doc_id 或 page；不得修改 raw_docs.json；不得新增或删除文件。
验收：回读 raw_docs.json 逐句核对切片结果、来源页码与 chunk_id 编号。
输入/输出：raw_docs.json → kb.json（原位改）。
