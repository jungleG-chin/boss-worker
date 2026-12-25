"""
record_instance.py — 登记一次「boss-worker 架构使用实例」。

用途：任何项目（本仓库原型 / 其他项目如 dsh-boss-worker）只要用了 boss-worker
架构，就登记一条实例，攒成样本库，供后续统计与改进分析。

写入：data/instances.jsonl（append-only，一行一条 JSON）。

用法：
  python scripts/record_instance.py --project dsh-boss-worker \
      --goal "对比三种长时 agent 技术" \
      --boss "WorkBuddy" --worker "dsh" --transport acp \
      --subtasks 3 --verifier "无" --verifier-passed na --outcome success \
      --issue "ACP 线缆方法名是 session/new 而非 newSession" \
      --improvement "协议名以线缆为准，不照抄 SDK 封装名" \
      --artifact "E:\\Code\\WorkBuddy\\dsh-boss-worker\\成品\\report.md"

  python scripts/record_instance.py --json instance.json   # 从 JSON 文件导入一条
  python scripts/record_instance.py --list                 # 列出已登记实例
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REGISTRY = os.path.join(PROJECT_ROOT, "data", "instances.jsonl")

# 一条实例的字段模板（缺字段一律补默认值，保证统计不会崩）
FIELDS = {
    "project": "",
    "goal": "",
    "boss": "",
    "worker": "",
    "transport": "",
    "subtasks": 0,
    "iterations": 0,
    "verifier": "",
    "verifier_passed": "na",   # yes / no / na
    "outcome": "success",      # success / partial / fail
    "issues": [],
    "improvements": [],
    "artifacts": [],
}


def _load_all() -> list[dict]:
    if not os.path.exists(REGISTRY):
        return []
    rows = []
    with open(REGISTRY, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue          # 脏行跳过，不拖垮统计
    return rows


def _next_id(rows: list[dict]) -> int:
    ids = [r.get("id", 0) for r in rows if isinstance(r.get("id"), int)]
    return (max(ids) + 1) if ids else 1


def _build(args) -> dict:
    rec = dict(FIELDS)
    rec["project"] = args.project or ""
    rec["goal"] = args.goal or ""
    rec["boss"] = args.boss or ""
    rec["worker"] = args.worker or ""
    rec["transport"] = args.transport or ""
    rec["subtasks"] = int(args.subtasks or 0)
    rec["iterations"] = int(args.iterations or 0)
    rec["verifier"] = args.verifier or ""
    rec["verifier_passed"] = args.verifier_passed or "na"
    rec["outcome"] = args.outcome or "success"
    rec["issues"] = list(args.issue or [])
    rec["improvements"] = list(args.improvement or [])
    rec["artifacts"] = list(args.artifact or [])
    return rec


def append_instance(rec: dict, ts: str | None = None) -> dict:
    rows = _load_all()
    rec = dict(rec)
    rec["id"] = _next_id(rows)
    # 回填历史样本时用 --ts 指定真实日期，避免时间线失真
    rec["ts"] = ts or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    os.makedirs(os.path.dirname(REGISTRY), exist_ok=True)
    with open(REGISTRY, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


def update_instance(inst_id: int, patch: dict) -> dict | None:
    """收工回填：原地更新已登记的实例（占位登记 → 补全结果）。

    背景：任务开始时往往先登记一条 outcome=partial 的占位，
    收工时需要回填 outcome/verifier_passed/issue/improvement/artifact。
    没有这个能力就只能再 append 一条重复记录，污染样本库。
    列表类字段（issues/improvements/artifacts）做去重合并，不覆盖。
    """
    rows = _load_all()
    hit = None
    for r in rows:
        if r.get("id") == inst_id:
            hit = r
            break
    if hit is None:
        return None
    for k, v in patch.items():
        if k in ("issues", "improvements", "artifacts"):
            old = list(hit.get(k) or [])
            merged = old + [x for x in (v or []) if x not in old]
            hit[k] = merged
        elif v not in (None, "", 0):
            hit[k] = v
    with open(REGISTRY, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return hit


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="登记一次 boss-worker 架构使用实例")
    p.add_argument("--project", help="使用该架构的项目名")
    p.add_argument("--goal", help="本次任务目标")
    p.add_argument("--boss", help="boss 是谁（如 WorkBuddy / glm-4-plus）")
    p.add_argument("--worker", help="worker 是谁（如 dsh / glm-4-plus）")
    p.add_argument("--transport", help="传输/协议（acp / headless / 同进程函数互调）")
    p.add_argument("--subtasks", type=int, help="拆解出的子任务数")
    p.add_argument("--iterations", type=int, help="迭代轮数")
    p.add_argument("--verifier", help="客观校验命令或说明（无则写 无）")
    p.add_argument("--verifier-passed", choices=["yes", "no", "na"], help="verifier 是否通过")
    p.add_argument("--outcome", choices=["success", "partial", "fail"], help="最终结果")
    p.add_argument("--issue", action="append", help="踩到的坑（可多次）")
    p.add_argument("--improvement", action="append", help="沉淀的改进点（可多次）")
    p.add_argument("--artifact", action="append", help="产物路径（可多次）")
    p.add_argument("--json", help="从 JSON 文件导入一条实例")
    p.add_argument("--ts", help="指定登记时间（回填历史样本用，格式 YYYY-MM-DD HH:MM:SS）")
    p.add_argument("--update-id", type=int,
                   help="收工回填：原地更新该 id 的实例（占位登记→补全结果），不新增行")
    p.add_argument("--list", action="store_true", help="列出已登记实例")
    args = p.parse_args(argv)

    if args.list:
        rows = _load_all()
        if not rows:
            print("（尚无登记实例）")
            return 0
        for r in rows:
            print(f"#{r.get('id')} [{r.get('ts')}] {r.get('project')} "
                  f"| worker={r.get('worker')} | outcome={r.get('outcome')} "
                  f"| verifier={r.get('verifier_passed')}")
        print(f"\n共 {len(rows)} 条")
        return 0

    if args.json:
        with open(args.json, "r", encoding="utf-8") as f:
            rec = json.load(f)
    else:
        # 回填模式（--update-id）允许只给要改的字段，不必重传 project
        if not args.project and not args.update_id:
            p.error("缺少 --project（或用 --json 导入）")
        rec = _build(args)

    if args.update_id:
        hit = update_instance(args.update_id, rec)
        if hit is None:
            p.error(f"未找到实例 #{args.update_id}")
        print(f"✅ 已回填实例 #{hit['id']} → {REGISTRY}")
        print(json.dumps(hit, ensure_ascii=False, indent=2))
        return 0

    saved = append_instance(rec, ts=args.ts)
    print(f"✅ 已登记实例 #{saved['id']} → {REGISTRY}")
    print(json.dumps(saved, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
