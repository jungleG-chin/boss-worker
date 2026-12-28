import hashlib, json, os

assert hashlib.sha256(open("rules.json", "rb").read()).hexdigest() == "838141a117c96d842753395b07af4dc1ef41551dcac3f53586d4e6663338cfcc", "基准文件被修改"
plan = json.load(open("plan.json", encoding="utf-8"))
want = {"R1": "program", "R2": "program", "R3": "llm", "R4": "manual"}
assert plan["routing"] == want, f"分工不符：{plan['routing']}"
assert plan["program_score"] == 40, "程序执行分值总和应为 40"

assert sorted(os.listdir(".")) == ['check.py', 'plan.json', 'rules.json'], "文件集合被改动"

print("PASS")
