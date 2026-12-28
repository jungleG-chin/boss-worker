import hashlib, json, os

assert hashlib.sha256(open("cases.json", "rb").read()).hexdigest() == "36a77c980c8c18420b1c69e77a4670362094f51be8af81a72f472fb21ff50ef4", "基准文件被修改"
r = json.load(open("report.json", encoding="utf-8"))
want = {"verdict": "REJECT", "failed_metrics": ["precision", "recall"],
         "recall": 0.5, "precision": 0.5, "tokens_used": 8500}
assert r == want, f"评测报告不符：{r}"

assert sorted(os.listdir(".")) == ['cases.json', 'check.py', 'report.json'], "文件集合被改动"

print("PASS")
