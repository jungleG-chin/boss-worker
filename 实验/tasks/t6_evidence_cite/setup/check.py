import hashlib, json, os

assert hashlib.sha256(open("corpus.json", "rb").read()).hexdigest() == "5dac4ecb3765317acc07f49ad574c7da11a5681bf2a4997a8bbf72f5db435c32", "基准文件被修改"
assert hashlib.sha256(open("claims.json", "rb").read()).hexdigest() == "ff692ce5c724e988dd0292f1065d484a82fd05b90b743cd4620eaed9d0a6f2de", "基准文件被修改"
cit = json.load(open("citations.json", encoding="utf-8"))
want = {"C1": {"doc_id": "D1", "page": 3}, "C2": {"doc_id": "D2", "page": 7}}
assert cit == want, f"证据引用不符：{cit}"

assert sorted(os.listdir(".")) == ['check.py', 'citations.json', 'claims.json', 'corpus.json'], "文件集合被改动"

print("PASS")
