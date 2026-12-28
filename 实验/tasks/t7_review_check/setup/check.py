import hashlib, json, os

assert hashlib.sha256(open("bid.json", "rb").read()).hexdigest() == "d54ca8bbae3e977dab98fa74e999a17cffe7e1cafb8471a43788f49436fcafb1", "基准文件被修改"
assert hashlib.sha256(open("tender.json", "rb").read()).hexdigest() == "cde5fb6c59e5e3bfae20565f32aca1fc52488062092d6c8d721d47bc9643e891", "基准文件被修改"
iss = json.load(open("issues.json", encoding="utf-8"))
want = {"missing": ["license"], "conflicts": ["quote_over_limit"]}
assert iss == want, f"问题清单不符：{iss}"

assert sorted(os.listdir(".")) == ['bid.json', 'check.py', 'issues.json', 'tender.json'], "文件集合被改动"

print("PASS")
