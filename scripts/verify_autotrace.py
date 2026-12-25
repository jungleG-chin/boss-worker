"""
verify_autotrace.py — 客观校验「协议层自动 trace 埋点」是否真的生效。

为什么需要它：
  埋点挂在 orchestrator 里，光看代码说"应该会记"不算数。
  必须真跑一次循环，然后去 data/process/<id>.jsonl 数有没有落下来——
  尤其是失败的动作有没有被自动记（人最容易漏记的就是失败）。

校验内容：
  A. 端到端：mock 跑一次 orchestrator --instance 998，断言轨迹文件生成
     + 含 WORKER / BOSS / GRANT / DONE 阶段 + 步骤数 >= 5
  B. 单元级：Tracer 对 VERIFIER pass / fail 两种结果都能落盘（闸门拦截计数的来源）
  C. 观测不反噬：instance_id 为 None 时不写任何文件（静默降级）

退出码：全过 exit 0，任一失败 exit 1。
"""
import json
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "scripts")
PROCESS_DIR = os.path.join(ROOT, "data", "process")
TEST_INSTANCE = 998           # 测试专用 id，不与真实样本冲突
TEST_WS = os.path.join(ROOT, "data", "_autotest")

sys.path.insert(0, SCRIPTS)


def _clean():
    p = os.path.join(PROCESS_DIR, f"{TEST_INSTANCE}.jsonl")
    if os.path.exists(p):
        os.remove(p)
    if os.path.isdir(TEST_WS):
        shutil.rmtree(TEST_WS, ignore_errors=True)


def fail(msg):
    print(f"FAIL: {msg}")
    sys.exit(1)


def run_orchestrator():
    cmd = [
        sys.executable, os.path.join(SCRIPTS, "orchestrator.py"),
        "--task", "写一个 greet 函数并配 pytest",
        "--workspace", TEST_WS,
        "--mock", "--skip-clarify", "--max-iter", "3",
        "--instance", str(TEST_INSTANCE),
    ]
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=180)
    if r.returncode != 0:
        fail(f"orchestrator 退出码 {r.returncode}\n{r.stdout[-800:]}\n{r.stderr[-800:]}")
    return r.stdout


def load_steps(instance):
    p = os.path.join(PROCESS_DIR, f"{instance}.jsonl")
    if not os.path.exists(p):
        return []
    rows = []
    with open(p, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def main():
    _clean()
    print("[1/3] 端到端：mock 跑一次 orchestrator（--instance 998）")
    out = run_orchestrator()
    steps = load_steps(TEST_INSTANCE)
    if not steps:
        fail("轨迹文件为空——埋点没落盘")
    stages = [s["stage"] for s in steps]
    print(f"      落盘 {len(steps)} 步，阶段序列：{stages}")

    for need in ("WORKER", "BOSS", "GRANT", "DONE"):
        if need not in stages:
            fail(f"缺少 {need} 阶段的自动埋点")
    if len(steps) < 5:
        fail(f"步骤数只有 {len(steps)}，少于预期 5 步，疑似埋点不全")

    # 关键：失败动作也要自动记（人最容易漏的就是失败）
    failed = [s for s in steps if s["result"] == "fail"]
    print(f"      其中标记为 fail 的步骤 {len(failed)} 条（失败/重试自动记录能力）")
    has_worker_fail = any(s["stage"] == "WORKER" and s["result"] == "fail" for s in failed)
    if not has_worker_fail:
        print("      ⚠ 本轮没有失败的 WORKER 动作，无法验证失败自动记录（非致命）")

    # seq 必须连续递增，且 instance 字段正确
    seqs = [s["seq"] for s in steps]
    if seqs != list(range(1, len(steps) + 1)):
        fail(f"seq 不连续：{seqs}")
    if any(s["instance"] != TEST_INSTANCE for s in steps):
        fail("instance 字段写入错误")

    print("[2/3] 单元级：VERIFIER 通过/失败两种结果都能落盘")
    from tracer import Tracer
    tr = Tracer(instance_id=TEST_INSTANCE)
    if not tr.enabled:
        fail("Tracer 未启用")
    before = len(load_steps(TEST_INSTANCE))
    tr.verifier("pytest -q", {"passed": False, "returncode": 2, "output": "SyntaxError"})
    tr.verifier("pytest -q", {"passed": True, "returncode": 0, "output": "1 passed"})
    after = load_steps(TEST_INSTANCE)
    if len(after) != before + 2:
        fail(f"VERIFIER 埋点未落盘（{before} → {len(after)}）")
    vsteps = after[-2:]
    if vsteps[0]["result"] != "fail" or vsteps[1]["result"] != "pass":
        fail(f"VERIFIER 结果记录错误：{[s['result'] for s in vsteps]}")

    # 失败的动作必须被自动记为 fail（这是最容易靠手记漏掉的一类）
    tr.action("RUN: 一个注定失败的命令", 1, "boom")
    last = load_steps(TEST_INSTANCE)[-1]
    if last["stage"] != "WORKER" or last["result"] != "fail":
        fail(f"失败动作未被自动记为 fail：{last}")
    print("      失败动作已自动记为 fail")

    print("[3/3] 观测不反噬：不给 instance 时静默降级，不写文件、不抛异常")
    quiet = Tracer(instance_id=None)
    if quiet.enabled:
        fail("无 instance 时不应启用")
    try:
        quiet.step("WORKER", "不该被记录")
        quiet.verifier("x", {"passed": False, "returncode": 1, "output": ""})
        quiet.finish("DONE", 1)
    except Exception as e:  # noqa: BLE001
        fail(f"静默降级时抛异常：{e}")

    _clean()
    print("\nPASS: 协议层自动 trace 生效，失败也会自动记，未启用时静默降级")
    sys.exit(0)


if __name__ == "__main__":
    main()
