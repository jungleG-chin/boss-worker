"""
record_step.py — 给某一次 boss-worker 实例追加一条「过程步骤」。

与 record_instance.py 的分工：
  - record_instance.py：登记一次使用（结果层：谁参与、成没成、踩了什么坑）
  - record_step.py    ：记录这次工作是怎么一步步走下来的（过程层：轨迹）

过程数据才是优化架构的依据——能回答：平均几轮收敛？verifier 拦下过多少次
误判？失败集中在哪个阶段？一个坑从第几次尝试到第几次修好？

写入：data/process/<instance_id>.jsonl（append-only）

用法：
  python scripts/record_step.py --instance 1 --stage PLAN \
      --action "拆解为 3 个子任务" --result none --note "按技术维度拆"
  python scripts/record_step.py --instance 1 --stage VERIFIER \
      --action "pytest -q" --result fail --note "rc=2 SyntaxError，围栏未剥"
  python scripts/record_step.py --instance 1 --list      # 查看该实例轨迹
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROCESS_DIR = os.path.join(PROJECT_ROOT, "data", "process")

# 常用阶段（可自由扩展，不强制枚举）
STAGES = ["CLARIFY", "PLAN", "DELEGATE", "WORKER", "VERIFIER", "BOSS",
          "GRANT", "RETRY", "ERROR", "FIX", "DONE"]


def _path(instance_id: int) -> str:
    return os.path.join(PROCESS_DIR, f"{instance_id}.jsonl")


def _load_steps(instance_id: int) -> list[dict]:
    p = _path(instance_id)
    if not os.path.exists(p):
        return []
    rows = []
    with open(p, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return rows


def append_step(instance_id: int, stage: str, action: str,
                result: str = "none", note: str = "", ts: str | None = None) -> dict:
    os.makedirs(PROCESS_DIR, exist_ok=True)
    steps = _load_steps(instance_id)
    step = {
        "instance": instance_id,
        "seq": len(steps) + 1,
        "ts": ts or datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "stage": stage,
        "action": action,
        "result": result,          # pass / fail / none
        "note": note,
    }
    with open(_path(instance_id), "a", encoding="utf-8") as f:
        f.write(json.dumps(step, ensure_ascii=False) + "\n")
    return step


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="给 boss-worker 实例追加一条过程步骤")
    p.add_argument("--instance", type=int, required=True, help="实例 id")
    p.add_argument("--stage", help=f"阶段，常用：{'/'.join(STAGES)}（可自定义）")
    p.add_argument("--action", help="这一步做了什么")
    p.add_argument("--result", choices=["pass", "fail", "none"], default="none",
                   help="这一步的客观结果")
    p.add_argument("--note", default="", help="备注（坑/判断/原因）")
    p.add_argument("--ts", help="指定时间（回填历史用，YYYY-MM-DD HH:MM:SS）")
    p.add_argument("--list", action="store_true", help="列出该实例的过程轨迹")
    args = p.parse_args(argv)

    if args.list:
        steps = _load_steps(args.instance)
        if not steps:
            print(f"（实例 #{args.instance} 暂无过程步骤）")
            return 0
        for s in steps:
            print(f"  {s['seq']:>2}. [{s['stage']:<8}] {s['action']}"
                  f"  → {s['result']}" + (f"  | {s['note']}" if s["note"] else ""))
        print(f"\n共 {len(steps)} 步")
        return 0

    if not args.stage or not args.action:
        p.error("追加步骤需同时给 --stage 和 --action")
    step = append_step(args.instance, args.stage, args.action,
                       args.result, args.note, args.ts)
    print(f"✅ 实例 #{step['instance']} 追加第 {step['seq']} 步 → {_path(step['instance'])}")
    print(json.dumps(step, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
