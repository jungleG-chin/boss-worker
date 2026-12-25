"""cost_estimate.py — 跑批前先把钱算清楚。

为什么要有这个脚本：
    "100 块够不够"这种问题，靠拍脑袋回答一定会翻车。真实成本取决于
    （任务数 × 组数 × 模型 × 重复）× 每次运行实际烧多少 token，
    而后者只有跑过才知道。所以这个脚本分两档：
      1. 有 results/raw.csv 的真实样本 → 用实测 token 平均值算（准）
      2. 还没有 → 用假设值算，并把假设值明确印出来（知道自己是在猜）

用法：
    python 实验/cost_estimate.py --tasks 20 --repeats 3 --models deepseek-flash
    python 实验/cost_estimate.py --tasks 20 --repeats 3 --models deepseek-flash,deepseek-v4-pro --budget 100
    python 实验/cost_estimate.py --assume-calls 8 --assume-prompt 3000 --assume-out 800
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
RESULTS = os.path.join(HERE, "results")
RAW_CSV = os.path.join(RESULTS, "raw.csv")
MODELS_JSON = os.path.join(HERE, "configs", "models.json")

DEFAULT_ASSUME = {"calls": 6, "prompt": 2000, "out": 600}


def load_models() -> dict:
    return json.load(open(MODELS_JSON, encoding="utf-8"))


def measured_per_run() -> dict | None:
    """从 raw.csv 算每次运行的平均 token。

    两道过滤，缺一不可：
      - 崩溃行（crashed=1 / token=0）混进来会把平均值拉成 0，算出来"免费"；
      - mock 行的 token 是估算值，只能当数量级参考，不能冒充实测。
    """
    if not os.path.exists(RAW_CSV):
        return None
    all_rows = list(csv.DictReader(open(RAW_CSV, encoding="utf-8")))

    def f(r, k):
        try:
            return float(r.get(k) or 0)
        except ValueError:
            return 0.0

    def avg(rows, tag):
        n = len(rows)
        return {
            "calls": sum(f(r, "llm_calls") for r in rows) / n,
            "prompt": sum(f(r, "prompt_tokens") for r in rows) / n,
            "out": sum(f(r, "completion_tokens") for r in rows) / n,
            "n_runs": n, "tag": tag,
        }

    real = [r for r in all_rows if r.get("real") == "1"
            and f(r, "prompt_tokens") > 0 and r.get("crashed") != "1"]
    if len(real) >= 3:
        return avg(real, "实测")
    mock = [r for r in all_rows if r.get("real") == "0" and f(r, "prompt_tokens") > 0]
    if len(mock) >= 3:
        return avg(mock, "mock 估算")
    return None


def cost_per_run(m: dict, per: dict) -> float:
    """单次运行成本（USD）。per = 每次运行的调用数 / prompt token / output token。"""
    return (per["prompt"] * m["input_per_mtok"]
            + per["out"] * m["output_per_mtok"]) / 1_000_000


def main() -> int:
    p = argparse.ArgumentParser(description="跑批成本估算")
    p.add_argument("--tasks", type=int, default=20, help="任务数")
    p.add_argument("--modes", type=int, default=3, help="消融组数（默认 3）")
    p.add_argument("--models", default="deepseek-flash", help="模型，逗号分隔（models.json 里的 key）")
    p.add_argument("--repeats", type=int, default=3, help="每组重复次数")
    p.add_argument("--secondary-repeats", type=int, default=1,
                   help="第二个模型只跑几次（省钱：只为回答'换模型还成立吗'）")
    p.add_argument("--budget", type=float, default=100.0, help="预算（人民币）")
    p.add_argument("--assume-calls", type=int, default=None)
    p.add_argument("--assume-prompt", type=int, default=None)
    p.add_argument("--assume-out", type=int, default=None)
    args = p.parse_args()

    cfg = load_models()
    usd_cny = cfg.get("usd_cny", 7.1)
    models = cfg["models"]

    meas = measured_per_run()
    if meas:
        per = {"calls": meas["calls"], "prompt": meas["prompt"], "out": meas["out"]}
        src = f"{meas['tag']}（raw.csv 里 {meas['n_runs']} 条有效运行，已排除崩溃行）"
    else:
        per = {
            "calls": args.assume_calls or DEFAULT_ASSUME["calls"],
            "prompt": args.assume_prompt or DEFAULT_ASSUME["prompt"],
            "out": args.assume_out or DEFAULT_ASSUME["out"],
        }
        src = "假设值（还没有真实样本，跑一批小的就能换成实测）"

    print(f"每次运行：{per['calls']:.1f} 次调用 · {per['prompt']:.0f} prompt token · "
          f"{per['out']:.0f} output token    [{src}]")
    print(f"汇率：1 USD ≈ {usd_cny} CNY\n")

    names = [x for x in args.models.split(",") if x]
    total_cny = 0.0
    print(f"{'模型':<18}{'次数':>6}{'单价(¥/次)':>14}{'小计(¥)':>12}")
    print("-" * 52)
    for i, name in enumerate(names):
        m = models.get(name)
        if not m:
            print(f"  [warn] models.json 里没有 {name}，跳过")
            continue
        if m.get("input_per_mtok") is None:
            print(f"{name:<18}{'—':>6}{'单价未填':>14}{'—':>12}   ← 去 models.json 补单价")
            continue
        rep = args.repeats if i == 0 else args.secondary_repeats
        runs = args.tasks * args.modes * rep
        unit_usd = cost_per_run(m, per)
        sub = unit_usd * runs * usd_cny
        total_cny += sub
        print(f"{name:<18}{runs:>6}{unit_usd * usd_cny:>14.4f}{sub:>12.2f}"
              f"{'' if i == 0 else f'  （第二模型 ×{rep} 次，不重复降方差）'}")

    total_runs = sum(args.tasks * args.modes * (args.repeats if i == 0 else args.secondary_repeats)
                     for i in range(len(names)))
    print("-" * 52)
    print(f"{'合计':<18}{total_runs:>6}{'':>14}{total_cny:>12.2f}")
    print()
    print(f"预算 ¥{args.budget:.0f} → {'够' if total_cny <= args.budget else '不够'}"
          f"（预计花 ¥{total_cny:.2f}，"
          f"{'剩余 ¥%.2f' % (args.budget - total_cny) if total_cny <= args.budget else '超支 ¥%.2f' % (total_cny - args.budget)}）")
    if total_cny > args.budget:
        shrink = int(args.tasks * args.budget / total_cny)
        print(f"  省钱办法（任选）：任务数降到 {shrink} 个 / 重复降到 1 次 / "
              f"第二模型不跑 / 只用 deepseek-flash")
    print("\n⚠ 这是估算：真实成本随平均轮数和快照长度涨。第一次先跑 2 任务 × 3 组 × 1 次，")
    print("  再把 raw.csv 喂回来重算，数字就会准。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
