import json, os
b = json.load(open("baseline.json", encoding="utf-8"))
d = json.load(open("draft.json", encoding="utf-8"))
assert set(d.keys()) == {"module", "version", "dispatch", "status", "section_count"}, "键集合被改动"
assert d["version"] == b["version"], "version 未与基准一致"
assert d["dispatch"] == b["dispatch"], "dispatch 未与基准一致"
assert d["status"] == "pending", "status 被改（冻结区）"
assert d["section_count"] == 4, "section_count 被改"
assert d["module"] == "detector", "module 被改"
assert sorted(os.listdir(".")) == ["baseline.json", "check.py", "draft.json"], "文件集合被改动"
print("PASS")
