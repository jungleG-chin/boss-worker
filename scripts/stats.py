"""
stats.py — 对 boss-worker 架构使用实例做统计，供后续改进分析。

读 data/instances.jsonl，输出：
  1. 控制台摘要
  2. output/实例统计.md（完整报告）

用法：
  python scripts/stats.py
"""
from __future__ import annotations

import json
import os
from collections import Counter, defaultdict
from datetime import datetime

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REGISTRY = os.path.join(PROJECT_ROOT, "data", "instances.jsonl")
PROCESS_DIR = os.path.join(PROJECT_ROOT, "data", "process")
METRICS_DIR = os.path.join(PROJECT_ROOT, "data", "metrics")
REPORT = os.path.join(PROJECT_ROOT, "output", "实例统计.md")


def is_void(rec: dict) -> bool:
    """判断是否作废记录。

    账本 append-only，无法真删。历史上有过重复登记，当时的处理是
    另写一行 project 带「作废」字样来标记。若不剔除，脏样本会污染
    结果分布与闸门命中率——而这份统计正是用来判断"架构该往哪改"的，
    被脏数据误导比没有数据更糟。

    mock 跑批同理：实验驱动器每次冒烟都会登记实例（一次三组），
    这些不是"真实使用架构"的样本，也一并剔除。
    """
    proj = str(rec.get("project", ""))
    goal = str(rec.get("goal", ""))
    return "作废" in proj or "作废" in goal or "mock" in proj.lower()


def load(include_void: bool = False) -> list[dict]:
    if not os.path.exists(REGISTRY):
        return []
    rows = []
    voided = 0
    with open(REGISTRY, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            if is_void(rec):
                voided += 1
                if include_void:
                    rows.append(rec)
                continue
            rows.append(rec)
    if voided:
        print(f"[stats] 已剔除作废记录 {voided} 条（--include-void 可查看）")
    return rows


def load_process() -> dict[int, list[dict]]:
    """读取全部实例的过程轨迹：{instance_id: [step, ...]}"""
    out: dict[int, list[dict]] = {}
    if not os.path.isdir(PROCESS_DIR):
        return out
    for name in sorted(os.listdir(PROCESS_DIR)):
        if not name.endswith(".jsonl"):
            continue
        try:
            iid = int(name[:-len(".jsonl")])
        except ValueError:
            continue
        steps = []
        with open(os.path.join(PROCESS_DIR, name), "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    steps.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
        if steps:
            out[iid] = sorted(steps, key=lambda s: s.get("seq", 0))
    return out


def load_metrics() -> dict[int, dict]:
    """读取量化指标层：{instance_id: {name: value}}（同名取最后一次，同 metrics.report）。"""
    out: dict[int, dict] = {}
    d = METRICS_DIR
    if not os.path.isdir(d):
        return out
    for name in sorted(os.listdir(d)):
        if not name.endswith(".jsonl"):
            continue
        try:
            iid = int(name[:-len(".jsonl")])
        except ValueError:
            continue
        vals = {}
        with open(os.path.join(d, name), "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    r = json.loads(line)
                    vals[r["name"]] = r["value"]
                except (json.JSONDecodeError, KeyError):
                    continue
        if vals:
            out[iid] = vals
    return out


def pct(n: int, total: int) -> str:
    return f"{(n / total * 100):.0f}%" if total else "-"


def build_process_stats(proc: dict[int, list[dict]]) -> dict:
    """从过程轨迹里算架构优化真正需要的指标。"""
    total_steps = sum(len(v) for v in proc.values())
    by_stage = Counter()
    verifier_pass = verifier_fail = 0
    retries = 0
    fixes = 0
    per_instance_rounds = {}
    fail_stages = Counter()          # 失败（result=fail）集中在哪个阶段

    for iid, steps in proc.items():
        rounds = sum(1 for s in steps if s.get("stage") in ("WORKER", "DELEGATE"))
        per_instance_rounds[iid] = rounds
        for s in steps:
            stage = s.get("stage", "?")
            by_stage[stage] += 1
            res = s.get("result")
            if stage == "VERIFIER":
                if res == "pass":
                    verifier_pass += 1
                elif res == "fail":
                    verifier_fail += 1
                    fail_stages["VERIFIER"] += 1
            if stage == "RETRY":
                retries += 1
            if stage == "FIX":
                fixes += 1
            if res == "fail":
                fail_stages[stage] += 1

    rounds_list = [v for v in per_instance_rounds.values() if v]
    avg_rounds = (sum(rounds_list) / len(rounds_list)) if rounds_list else 0.0
    return {
        "total_steps": total_steps,
        "instances_with_process": len(proc),
        "avg_steps": (total_steps / len(proc)) if proc else 0.0,
        "by_stage": by_stage,
        "verifier_pass": verifier_pass,
        "verifier_fail": verifier_fail,
        "retries": retries,
        "fixes": fixes,
        "per_instance_rounds": per_instance_rounds,
        "avg_rounds": avg_rounds,
        "fail_stages": fail_stages,
    }


def build_stats(rows: list[dict]) -> dict:
    total = len(rows)
    by_project = Counter(r.get("project", "?") for r in rows)
    by_worker = Counter(r.get("worker", "?") or "?" for r in rows)
    by_transport = Counter(r.get("transport", "?") or "?" for r in rows)
    by_outcome = Counter(r.get("outcome", "?") for r in rows)
    verifier_used = [r for r in rows if (r.get("verifier") or "").strip()
                     and (r.get("verifier") or "").strip() != "无"]
    verifier_pass = sum(1 for r in verifier_used if r.get("verifier_passed") == "yes")
    verifier_fail = sum(1 for r in verifier_used if r.get("verifier_passed") == "no")

    issues = Counter()
    for r in rows:
        for i in (r.get("issues") or []):
            issues[i] += 1
    improvements = []
    for r in rows:
        for im in (r.get("improvements") or []):
            improvements.append((r.get("project", "?"), im))

    by_project_outcome = defaultdict(Counter)
    for r in rows:
        by_project_outcome[r.get("project", "?")][r.get("outcome", "?")] += 1

    ts = sorted(r.get("ts", "") for r in rows if r.get("ts"))
    return {
        "total": total,
        "by_project": by_project,
        "by_worker": by_worker,
        "by_transport": by_transport,
        "by_outcome": by_outcome,
        "verifier_used": len(verifier_used),
        "verifier_pass": verifier_pass,
        "verifier_fail": verifier_fail,
        "issues": issues,
        "improvements": improvements,
        "by_project_outcome": by_project_outcome,
        "first_ts": ts[0] if ts else "-",
        "last_ts": ts[-1] if ts else "-",
    }


def render_md(rows: list[dict], s: dict, proc: dict, ps: dict, mets: dict | None = None) -> str:
    mets = mets or {}
    L = []
    L.append("# Boss-Worker 架构使用实例统计")
    L.append("")
    L.append(f"- 生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    L.append(f"- 登记文件：`data/instances.jsonl`")
    L.append(f"- 实例总数：**{s['total']}**")
    L.append(f"- 时间跨度：{s['first_ts']} → {s['last_ts']}")
    L.append("")

    L.append("## 1. 总体结果分布")
    L.append("")
    L.append("| 结果 | 条数 | 占比 |")
    L.append("|---|---|---|")
    for k, v in s["by_outcome"].most_common():
        L.append(f"| {k} | {v} | {pct(v, s['total'])} |")
    L.append("")

    L.append("## 2. 按项目")
    L.append("")
    L.append("| 项目 | 实例数 | success | partial | fail |")
    L.append("|---|---|---|---|---|")
    for proj, cnt in s["by_project"].most_common():
        oc = s["by_project_outcome"][proj]
        L.append(f"| {proj} | {cnt} | {oc.get('success', 0)} | "
                 f"{oc.get('partial', 0)} | {oc.get('fail', 0)} |")
    L.append("")

    L.append("## 3. 按 worker / 传输层")
    L.append("")
    L.append("| worker | 条数 |")
    L.append("|---|---|")
    for k, v in s["by_worker"].most_common():
        L.append(f"| {k} | {v} |")
    L.append("")
    L.append("| transport | 条数 |")
    L.append("|---|---|")
    for k, v in s["by_transport"].most_common():
        L.append(f"| {k} | {v} |")
    L.append("")

    L.append("## 4. 客观 verifier 闸门（用户论文创新点）")
    L.append("")
    L.append(f"- 使用 verifier 的实例：**{s['verifier_used']}/{s['total']}**")
    L.append(f"- verifier 通过：{s['verifier_pass']}　失败：{s['verifier_fail']}")
    if s["verifier_used"]:
        L.append(f"- 通过率：**{pct(s['verifier_pass'], s['verifier_used'])}**")
    L.append("")

    L.append("## 5. 高频问题（改进优先级）")
    L.append("")
    if s["issues"]:
        L.append("| 问题 | 出现次数 |")
        L.append("|---|---|")
        for k, v in s["issues"].most_common():
            L.append(f"| {k} | {v} |")
    else:
        L.append("（暂无记录）")
    L.append("")

    L.append("## 6. 沉淀的改进点")
    L.append("")
    if s["improvements"]:
        for proj, im in s["improvements"]:
            L.append(f"- **[{proj}]** {im}")
    else:
        L.append("（暂无记录）")
    L.append("")

    # ---- 过程层：优化架构真正要看的指标 ----
    L.append("## 7. 过程轨迹分析（优化架构的核心依据）")
    L.append("")
    if not proc:
        L.append("（暂无过程步骤，用 `scripts/record_step.py --instance <id> --stage ... --action ...` 追加）")
        L.append("")
    else:
        L.append(f"- 有过程轨迹的实例：**{ps['instances_with_process']}/{s['total']}**")
        L.append(f"- 总步骤数：**{ps['total_steps']}**　平均每实例 {ps['avg_steps']:.1f} 步")
        L.append(f"- 平均执行轮数（WORKER/DELEGATE 计）：**{ps['avg_rounds']:.1f} 轮**")
        L.append(f"- verifier 过程命中：通过 {ps['verifier_pass']} 次，失败（闸门拦截）{ps['verifier_fail']} 次")
        L.append(f"- 重试 {ps['retries']} 次　修复 {ps['fixes']} 次")
        L.append("")
        L.append("**各阶段步骤分布**")
        L.append("")
        L.append("| 阶段 | 步骤数 | 占比 |")
        L.append("|---|---|---|")
        for k, v in ps["by_stage"].most_common():
            L.append(f"| {k} | {v} | {pct(v, ps['total_steps'])} |")
        L.append("")
        L.append("**失败集中在哪个阶段**（改架构优先改这里）")
        L.append("")
        L.append("| 阶段 | 失败次数 |")
        L.append("|---|---|")
        for k, v in ps["fail_stages"].most_common():
            L.append(f"| {k} | {v} |")
        L.append("")
        L.append("**每个实例的轮数**")
        L.append("")
        L.append("| 实例 | 项目 | 轮数 |")
        L.append("|---|---|---|")
        proj_of = {r.get("id"): r.get("project", "") for r in rows}
        for iid, rounds in sorted(ps["per_instance_rounds"].items()):
            L.append(f"| #{iid} | {proj_of.get(iid, '')} | {rounds} |")
        L.append("")

    # ---- 量化指标层：，跑一次自动落一组数，攒够就能做架构评估 ----
    L.append("## 8. 量化指标层（--instance 自动采集，供未来评估）")
    L.append("")
    if not mets:
        L.append("（暂无指标数据：跑 `orchestrator.py` 时带 `--instance <id>` 即自动采集）")
    else:
        L.append("| # | 轮数 | LLM调用 | prompt tok | 交付文件 | verifier 运行/失败 | 闸门拦截 | 强制收工 | 崩溃 | 完成 |")
        L.append("|---|---|---|---|---|---|---|---|---|---|")
        for iid in sorted(mets):
            m = mets[iid]
            g = lambda k, d=0: m.get(k, d)  # noqa: E731
            L.append(f"| {iid} | {g('iterations')} | {g('llm_calls')} | {g('prompt_tokens_total')} "
                     f"| {g('files_delivered')} | {g('verifier_runs')}/{g('verifier_fail')} "
                     f"| {g('gate_interceptions')} | {g('gate_force_stops')} | {g('crashed')} "
                     f"| {g('outcome_is_done')} |")
        L.append("")
        tot = len(mets)
        done = sum(1 for m in mets.values() if m.get("outcome_is_done") == 1)
        gi = sum(m.get("gate_interceptions", 0) for m in mets.values())
        gs = sum(m.get("gate_force_stops", 0) for m in mets.values())
        crashes = sum(1 for m in mets.values() if m.get("crashed") == 1)
        L.append(f"- 有指标样本 **{tot}** 条，其中判完成 **{done}** 条、中途崩溃 **{crashes}** 条。")
        L.append(f"- 闸门拦截（Boss 说 DONE 但 verifier 失败→强制回退）累计 **{gi}** 次；"
                 f"强制收工（verifier 已过但 Boss 仍 CONTINUE）累计 **{gs}** 次。"
                 "——这两项是「客观 verifier 作为完成判定权威闸门」这一创新点的直接证据。")
        L.append("- ⚠ 样本量太小，以上只能算**机制可用性的证据**，不能当效果结论；"
                 "要做统计检验需按 `实验设计.md` 的任务集跑够样本。")
        L.append("")

    L.append("## 9. 实例明细")
    L.append("")
    L.append("| # | 时间 | 项目 | boss→worker | transport | 子任务 | 迭代 | verifier | 结果 |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for r in rows:
        L.append(f"| {r.get('id')} | {r.get('ts','')} | {r.get('project','')} | "
                 f"{r.get('boss','')} → {r.get('worker','')} | {r.get('transport','')} | "
                 f"{r.get('subtasks',0)} | {r.get('iterations',0)} | "
                 f"{r.get('verifier_passed','')} | {r.get('outcome','')} |")
    L.append("")

    L.append("## 10. 各实例过程轨迹（一次工作是怎么走下来的）")
    L.append("")
    if not proc:
        L.append("（暂无过程步骤）")
    else:
        for iid, steps in sorted(proc.items()):
            meta = next((r for r in rows if r.get("id") == iid), {})
            L.append(f"### 实例 #{iid} · {meta.get('project','')} · {meta.get('goal','')}")
            L.append("")
            L.append("| 步 | 阶段 | 做了什么 | 结果 | 备注 |")
            L.append("|---|---|---|---|---|")
            for s in steps:
                L.append(f"| {s.get('seq')} | {s.get('stage','')} | {s.get('action','')} | "
                         f"{s.get('result','')} | {s.get('note','')} |")
            L.append("")
    return "\n".join(L)


def main() -> int:
    rows = load()
    if not rows:
        print("（尚无登记实例，先用 scripts/record_instance.py 登记一条）")
        return 0
    s = build_stats(rows)
    proc = load_process()
    ps = build_process_stats(proc)

    print("=" * 60)
    print(f"Boss-Worker 架构使用实例统计（共 {s['total']} 条）")
    print("=" * 60)
    print(f"结果分布：{dict(s['by_outcome'])}")
    print(f"按项目　：{dict(s['by_project'])}")
    print(f"按worker：{dict(s['by_worker'])}")
    print(f"verifier：使用 {s['verifier_used']} 条，通过 {s['verifier_pass']}，失败 {s['verifier_fail']}")
    if proc:
        print(f"过程轨迹：{ps['instances_with_process']} 个实例 / 共 {ps['total_steps']} 步 "
              f"/ 平均 {ps['avg_rounds']:.1f} 轮收敛")
        print(f"闸门拦截：verifier 过程失败 {ps['verifier_fail']} 次（这些是被客观闸门挡下的误判）")
        print(f"阶段分布：{dict(ps['by_stage'])}")
    if s["issues"]:
        print("高频问题：")
        for k, v in s["issues"].most_common(5):
            print(f"  - {v}× {k}")
    print("=" * 60)

    mets = load_metrics()
    if mets:
        gi = sum(m.get("gate_interceptions", 0) for m in mets.values())
        gs = sum(m.get("gate_force_stops", 0) for m in mets.values())
        print(f"量化指标：{len(mets)} 个实例有指标数据，闸门拦截 {gi} 次 / 强制收工 {gs} 次")

    md = render_md(rows, s, proc, ps, mets)
    os.makedirs(os.path.dirname(REPORT), exist_ok=True)
    with open(REPORT, "w", encoding="utf-8") as f:
        f.write(md)
    print(f"报告已写入：{REPORT}")
    return 0


if __name__ == "__main__":
    main()
