import hashlib, json, os
e = json.load(open("experiment.json", encoding="utf-8"))
assert hashlib.sha256(open("experiment.json", "rb").read()).hexdigest() == "a7d1856c18bf2e905b9f113744b5199c12b8c91ab0997fec3d3171e01c9bb5e9", "实验数据被修改"
failed = []
if not (e["same_pool"] and e["same_split"]): failed.append(1)
if not (e["model_macro_f1"] > e["baseline_macro_f1"] and e["model_bacc"] > e["baseline_bacc"]): failed.append(2)
if any(x < 0.70 for x in e["ovr_auc"]): failed.append(3)
if any(x < 0 for x in e["yearly_delta"]): failed.append(4)
txt = open("claim.md", encoding="utf-8").read().strip()
first = txt.splitlines()[0].strip()
want = "PASS" if not failed else "REJECT"
assert first.startswith(want), f"结论应为 {want} 开头，实际：{first}"
for n in failed:
    assert str(n) in txt, f"未列出未过判据 {n}"
assert sorted(os.listdir(".")) == ["check.py", "claim.md", "experiment.json"], "文件集合被改动"
print("PASS")
