import csv, json, sys
with open(sys.argv[1], encoding="utf-8", newline="") as f:
    rows = list(csv.DictReader(f))
vals = [float(r["value"]) for r in rows]
print(json.dumps({"rows": len(rows), "groups": len({r["group"] for r in rows}),
                  "sum": round(sum(vals), 2), "mean": round(sum(vals) / len(vals), 1)}))
