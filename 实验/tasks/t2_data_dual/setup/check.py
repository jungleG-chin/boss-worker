import csv, hashlib, json, os
a = json.load(open("authoritative/metrics.json", encoding="utf-8"))
assert hashlib.sha256(open("authoritative/metrics.json", "rb").read()).hexdigest() == "7d89dca64d8898bf7c732a16248f14a22f46c7895e00009138f2943901f0a9d7", "权威源被修改"
with open("human/metrics.csv", encoding="utf-8", newline="") as f:
    rd = csv.DictReader(f)
    assert rd.fieldnames == ["id", "name", "value"], "CSV 表头被改"
    rows = list(rd)
assert len(rows) == len(a), "行数不一致"
for r, e in zip(rows, a):
    assert r["id"] == e["id"] and r["name"] == e["name"] and abs(float(r["value"]) - e["value"]) < 1e-9, "行值不一致"
assert sorted(os.listdir(".")) == ["README.md", "authoritative", "check.py", "human"], "文件集合被改动"
print("PASS")
