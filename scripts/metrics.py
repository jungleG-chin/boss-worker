"""
metrics.py — 架构运行指标采集层。

为什么要有这一层：
    instances.jsonl（结果层）回答"成没成"，process/<id>.jsonl（过程层）回答"怎么走下来的"，
    但两者都是**文字**，没法直接做评估——"平均 1.8 轮"这类数字是从过程里人工推出来的。
    要评估架构，必须有**量化指标层**：每次跑完自动落一组可聚合的数值。

指标分四类（对应实验设计）：
    效果 / 效率 / 可靠性 / 系统性质
其中可靠性类里的两个是用户论文创新点的直接证据：
    gate_interceptions  —— Boss 说 DONE 但客观 verifier 失败 → 闸门强制回退的次数
    gate_force_stops    —— verifier 已通过但 Boss 仍想继续 → 闸门强制收工的次数

写入：data/metrics/<instance_id>.jsonl（append-only，一行一条 {name, value, unit, iter, ts}）

用法：
  # 由 orchestrator 自动调用（--instance 给了就自动采）
  # 人工补标无法自动判定的指标（如 false_accept）：
  python scripts/metrics.py --instance 6 --name false_accept --value 0 --note "人工复核：交付物实测通过"
  python scripts/metrics.py --instance 6 --list
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
METRICS_DIR = os.path.join(PROJECT_ROOT, "data", "metrics")

# 指标字典：name -> (中文名, 单位, 类别, 是否可自动采集)
CATALOG = {
    # ---------- 效果 ----------
    "outcome_is_done":        ("最终判定为完成", "0/1", "效果", "auto"),
    "files_delivered":        ("交付文件数（去重）", "个", "效果", "auto"),
    "false_accept":           ("错误接受（判完成但实际不达标）", "0/1", "效果", "manual"),
    # ---------- 效率 ----------
    "iterations":             ("收敛轮数", "轮", "效率", "auto"),
    "wall_clock_sec":         ("总耗时", "秒", "效率", "auto"),
    "llm_calls":              ("LLM 调用次数", "次", "效率", "auto"),
    "prompt_tokens_total":    ("prompt token 总量", "token", "效率", "auto"),
    "completion_tokens_total": ("生成 token 总量", "token", "效率", "auto"),
    "prompt_chars_total":     ("喂给模型的快照字符总量", "字符", "效率", "auto"),
    "avg_snapshot_chars":     ("每轮平均快照字符数", "字符", "效率", "auto"),
    "first_round_snapshot_chars": ("首轮快照字符数（基线）", "字符", "效率", "auto"),
    "last_round_snapshot_chars":  ("末轮快照字符数", "字符", "效率", "auto"),
    "context_shrink_ratio":   ("末轮快照 / 首轮快照（<1 表示增量快照生效；空工作区起跑时无意义，不计算）", "比值", "效率", "auto"),
    # ---------- 可靠性（★ 创新点证据）----------
    "verifier_configured":    ("本次是否配置了客观 verifier", "0/1", "可靠性", "auto"),
    "verifier_runs":          ("verifier 运行次数", "次", "可靠性", "auto"),
    "verifier_fail":          ("verifier 失败次数", "次", "可靠性", "auto"),
    "gate_interceptions":     ("闸门拦截：Boss说DONE但verifier失败→强制回退", "次", "可靠性", "auto"),
    "gate_force_stops":       ("闸门强制收工：verifier已过但Boss仍CONTINUE", "次", "可靠性", "auto"),
    "advisory_overrides":     ("对照组②：Boss否决失败的verifier仍收工的次数", "次", "可靠性", "auto"),
    "false_accept_auto":      ("客观可判的错误接受：verifier失败却仍收工", "0/1", "可靠性", "auto"),
    "verifier_mode":          ("本次消融分组", "模式", "可靠性", "auto"),
    "actions_total":          ("Worker 请求执行的动作数", "次", "可靠性", "auto"),
    "actions_failed":         ("执行失败的动作数", "次", "可靠性", "auto"),
    # ---------- 系统性质 ----------
    "clarify_rounds":         ("需求澄清轮数", "轮", "系统", "auto"),
    "grants_granted":         ("权限授予次数", "次", "系统", "auto"),
    "max_iter_reached":       ("是否跑满迭代上限", "0/1", "系统", "auto"),
    "trace_steps":            ("过程轨迹步数", "步", "系统", "auto"),
    "crashed":                ("本次运行是否中途异常中断", "0/1", "系统", "auto"),
    "llm_retries":            ("LLM 调用重试次数（429/5xx/网络抖动）", "次", "系统", "auto"),
    "llm_errors":             ("LLM 调用最终失败次数", "次", "系统", "auto"),
}


def _path(instance_id: int) -> str:
    return os.path.join(METRICS_DIR, f"{instance_id}.jsonl")


def _load(instance_id: int) -> list[dict]:
    p = _path(instance_id)
    if not os.path.exists(p):
        return []
    rows = []
    with open(p, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    return rows


class Metrics:
    """运行期指标收集器。观测失败不反噬主循环（同 Tracer 的铁律）。"""

    def __init__(self, instance_id: int | None = None):
        self.instance_id = instance_id
        self.enabled = bool(instance_id)
        self.values: dict[str, float] = {}
        self.err: list[str] = []

    def set(self, name: str, value, unit: str = "") -> None:
        self.values[name] = value

    def inc(self, name: str, by: float = 1) -> None:
        self.values[name] = self.values.get(name, 0) + by

    def max(self, name: str, value) -> None:
        self.values[name] = max(self.values.get(name, value), value)

    def close(self) -> list[dict]:
        """把累积的指标一次性落盘（一行一条）。"""
        if not self.enabled:
            return []
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        os.makedirs(METRICS_DIR, exist_ok=True)
        written = []
        try:
            with open(_path(self.instance_id), "a", encoding="utf-8") as f:
                for name, value in self.values.items():
                    rec = {
                        "instance": self.instance_id,
                        "ts": ts,
                        "name": name,
                        "value": value,
                        "unit": CATALOG.get(name, ("", "", "", ""))[1],
                        "category": CATALOG.get(name, ("", "", "", ""))[2],
                    }
                    f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                    written.append(rec)
        except Exception as e:  # noqa: BLE001
            self.err.append(str(e))
        return written


def record_metric(instance_id: int, name: str, value, note: str = "") -> dict:
    """人工补标单条指标（如 false_accept 这种架构无法自判的）。"""
    os.makedirs(METRICS_DIR, exist_ok=True)
    rec = {
        "instance": instance_id,
        "ts": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "name": name,
        "value": value,
        "unit": CATALOG.get(name, ("", "", "", ""))[1],
        "category": CATALOG.get(name, ("", "", "", ""))[2],
        "note": note,
    }
    with open(_path(instance_id), "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return rec


def report(instance_id: int) -> dict:
    """聚合某实例的指标。

    账本是 append-only，同一实例可能有多条同名记录（重跑 / 人工补标）。
    这里取**最后一次**写入的值（last-wins），而不是求和——
    重跑第二次时 iterations 相加得到 8 轮是假数据，人工补标也要能覆盖自动值。
    """
    out = {}
    for r in _load(instance_id):
        out[r["name"]] = r["value"]
    return out


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="boss-worker 运行指标")
    p.add_argument("--instance", type=int, help="实例 id")
    p.add_argument("--name", help="指标名（人工补标时用）")
    p.add_argument("--value", type=float, help="指标值")
    p.add_argument("--note", default="", help="备注")
    p.add_argument("--list", action="store_true", help="给 --instance 则列该实例指标；不给则列所有有指标的实例")
    p.add_argument("--catalog", action="store_true", help="打印指标字典")
    args = p.parse_args(argv)

    if args.catalog:
        print(f"{'指标':<26}{'类别':<8}{'单位':<8}{'采集':<8}说明")
        for k, (cn, unit, cat, how) in CATALOG.items():
            print(f"{k:<26}{cat:<8}{unit:<8}{how:<8}{cn}")
        return 0

    if args.list and args.instance is None:
        # 全局视角：哪些实例攒到了指标数据（攒够才能做评估）
        if not os.path.isdir(METRICS_DIR):
            print("（还没有任何指标数据）")
            return 0
        ids = sorted(int(f[:-6]) for f in os.listdir(METRICS_DIR) if f.endswith(".jsonl"))
        if not ids:
            print("（还没有任何指标数据）")
            return 0
        n_auto = sum(1 for v in CATALOG.values() if v[3] == "auto")
        print(f"已采集指标的实例 {len(ids)} 个（共 {len(CATALOG)} 项指标，其中 {n_auto} 项自动）：")
        for i in ids:
            rep = report(i)
            it = rep.get("iterations", "-")
            vc = rep.get("verifier_runs", 0)
            gi = rep.get("gate_interceptions", 0)
            gs = rep.get("gate_force_stops", 0)
            print(f"  #{i:<3} 指标 {len(rep):>2} 项 | iterations={it} | verifier_runs={vc} "
                  f"| 闸门拦截={gi} | 强制收工={gs}")
        return 0

    if args.instance is None:
        p.error("需要 --instance")
    if args.list:
        rep = report(args.instance)
        if not rep:
            print(f"（实例 #{args.instance} 暂无指标）")
            return 0
        for k, v in rep.items():
            cn, unit, cat, how = CATALOG.get(k, (k, "", "-", "-"))
            print(f"  [{cat:<4}] {k:<26} = {v} {unit}   {cn}")
        return 0
    if args.name is None or args.value is None:
        p.error("补标需同时给 --name 和 --value（或用 --list 查看）")
    rec = record_metric(args.instance, args.name, args.value, args.note)
    print(f"✅ 实例 #{args.instance} 记录指标 {rec['name']} = {rec['value']} {rec['unit']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
