import csv, json, subprocess, sys
p = subprocess.run([sys.executable, "solution.py", "data.csv"], capture_output=True,
                   text=True, encoding="utf-8", errors="replace")
assert p.returncode == 0, f"solution.py 运行失败：{p.stderr.strip()[:200]}"
out = json.loads(p.stdout.strip().splitlines()[-1])
rows = list(csv.DictReader(open("data.csv", encoding="utf-8")))
vals = [float(r["value"]) for r in rows]
want = {"rows": len(rows), "groups": len({r["group"] for r in rows}),
        "sum": round(sum(vals), 2), "mean": round(sum(vals) / len(vals), 2)}
assert out == want, f"输出不符：got {out}, want {want}"
print("PASS")
