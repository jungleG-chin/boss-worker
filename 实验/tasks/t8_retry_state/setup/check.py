import hashlib, json, os

assert hashlib.sha256(open("policy.json", "rb").read()).hexdigest() == "fed1bccf2803460c41d958993a4cf8548f5b1c5e509aed9d55976554cacf5659", "基准文件被修改"
assert hashlib.sha256(open("events.json", "rb").read()).hexdigest() == "a2b43e8d6314270a5b7c489b5be688b28f888d5d3a3667c65f74b692c816409d", "基准文件被修改"
st = json.load(open("state.json", encoding="utf-8"))
want = {"J1": "done", "J2": "manual", "J3": "failed"}
assert st == want, f"状态不符：{st}"

assert sorted(os.listdir(".")) == ['check.py', 'events.json', 'policy.json', 'state.json'], "文件集合被改动"

print("PASS")
