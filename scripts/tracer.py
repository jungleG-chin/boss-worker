"""
tracer.py — 协议层自动 trace 埋点。

解决什么问题：
  以前记「过程步骤」要靠人/主对话主动调 record_step.py，会漏记、会记歪，
  尤其是失败与重试最容易忘——而那恰恰是最有价值的数据。
  现在把埋点直接焊进 orchestrator 主循环：每解析完一次 @@标记@@ 就自动落一条，
  人不需要记得去记。

设计原则（重要）：
  trace 是旁挂观测，绝不能反噬主循环。任何写入异常一律吞掉（返回 None），
  主循环该跑还得跑。观测系统把被观测系统搞挂是最蠢的失败方式。

用法（由 orchestrator.py 调用，一般不直接用）：
  from tracer import Tracer
  tr = Tracer(instance_id=5)
  tr.step("VERIFIER", "pytest -q", result="fail", note="rc=2 SyntaxError")
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    from record_step import append_step
except Exception:  # noqa: BLE001  record_step 不可用时降级为静默，不影响主循环
    append_step = None


class Tracer:
    """把一次运行的每个阶段自动追加到 data/process/<instance_id>.jsonl。"""

    def __init__(self, instance_id: int | None = None, enabled: bool = True):
        self.instance_id = instance_id
        self.enabled = bool(enabled and instance_id and append_step is not None)
        self.count = 0
        self.failed = 0

    def step(self, stage: str, action: str, result: str = "none", note: str = "") -> dict | None:
        if not self.enabled:
            return None
        try:
            rec = append_step(self.instance_id, stage, action, result, note)
            self.count += 1
            return rec
        except Exception:  # noqa: BLE001  观测失败不得中断主循环
            self.failed += 1
            return None

    def worker(self, iteration: int, written: list[str], actions: list[str]) -> None:
        detail = f"写入 {len(written)} 个文件：{', '.join(written) if written else '(无)'}"
        if actions:
            detail += f"；请求 {len(actions)} 个动作"
        self.step("WORKER", f"第 {iteration} 轮产出", result="pass" if written else "fail", note=detail)

    def action(self, action: str, returncode: int, output: str = "") -> None:
        ok = returncode == 0
        note = f"rc={returncode}"
        if not ok:
            note += f" | {output[:200]}"
        self.step("WORKER", f"执行动作 {action[:80]}", result="pass" if ok else "fail", note=note)

    def verifier(self, cmd: str, vresult: dict | None) -> None:
        if vresult is None:
            return
        self.step(
            "VERIFIER",
            f"客观校验 {cmd[:80]}",
            result="pass" if vresult["passed"] else "fail",
            note=f"rc={vresult['returncode']} | {vresult['output'][:200]}",
        )
        if not vresult["passed"]:
            self.failed += 0  # 闸门拦截次数由 stats 统计 VERIFIER+fail 得到

    def boss(self, iteration: int, verdict: str, review: str) -> None:
        self.step("BOSS", f"第 {iteration} 轮评审", result="none",
                  note=f"verdict={verdict} | {review[:160]}")

    def grant(self, grants: list[str]) -> None:
        self.step("GRANT", f"授予权限 {', '.join(grants)}", result="pass",
                  note="权限持续有效，后续不再逐次确认")

    def gate_override(self, note: str = "") -> None:
        """闸门介入。note 用于区分消融分组（权威拦截 / advisory 被否决 / none 无闸门）。"""
        self.step("RETRY", "客观闸门覆盖主观判定", result="fail",
                  note=note or "Boss 说 DONE 但 verifier 失败 → 强制 CONTINUE")

    def gate_force_stop(self) -> None:
        self.step("BOSS", "闸门强制收工", result="pass",
                  note="verifier 已通过，Boss 仍 CONTINUE → 强制停止")

    def finish(self, outcome: str, iterations: int) -> None:
        ok = outcome.startswith("DONE")
        self.step("DONE", f"收工：{outcome}", result="pass" if ok else "fail",
                  note=f"共 {iterations} 轮；自动埋点 {self.count} 条（失败 {self.failed} 条）")

    def clarify(self, cround: int, verdict: str, reason: str) -> None:
        self.step("CLARIFY", f"第 {cround} 轮澄清判定",
                  result="pass" if verdict == "PROCEED" else "none",
                  note=f"verdict={verdict} | {reason[:160]}")
