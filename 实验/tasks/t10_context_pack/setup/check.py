import hashlib, json, os

assert hashlib.sha256(open("candidates.json", "rb").read()).hexdigest() == "274972a077d5c3f5499051252099af00a17474f6a9883dea11d8fdbbc4f79031", "基准文件被修改"
sel = json.load(open("selected.json", encoding="utf-8"))
assert sel == {"ids": ["A", "B", "C", "E"], "tokens": 85}, f"上下文裁剪不符：{sel}"

assert sorted(os.listdir(".")) == ['candidates.json', 'check.py', 'selected.json'], "文件集合被改动"

print("PASS")
