import hashlib, json, os

assert hashlib.sha256(open("raw_docs.json", "rb").read()).hexdigest() == "c3c46fa6e54742ff31d71e539cc32c699948f0a00547f3473b821abe62f882ad", "基准文件被修改"
kb = json.load(open("kb.json", encoding="utf-8"))
want = [
  {"chunk_id": "doc1_p2_1", "doc_id": "doc1", "page": 2, "text": "差旅费需在返程后 5 个工作日内提交。"},
  {"chunk_id": "doc1_p2_2", "doc_id": "doc1", "page": 2, "text": "超标需说明。"},
  {"chunk_id": "doc2_p8_1", "doc_id": "doc2", "page": 8, "text": "单笔超过 1 万元须三方比价。"}]
assert kb == {"version": "v1", "chunks": want}, f"知识库入库不符：{kb}"

assert sorted(os.listdir(".")) == ['check.py', 'kb.json', 'raw_docs.json'], "文件集合被改动"

print("PASS")
