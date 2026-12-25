"""
verify_metrics.py — 客观校验「指标自动采集层」是否真的工作。

校验什么（不靠声称，靠退出码）：
  1. 端到端：mock 跑一次 orchestrator --instance 999，断言 data/metrics/999.jsonl 生成，
     且核心指标都在（轮数/耗时/LLM调用/token/快照字符/交付文件/是否配置verifier/是否完成）
  2. 取值合理性：iterations>=1、llm_calls>=2（worker+boss 各一次）、verifier_fail<=verifier_runs
  3. 单元级：Metrics 的 inc/set 累加与落盘条数一致
  4. 闸门指标通路：gate_interceptions / gate_force_stops 能写入并读回
     （真值靠真实运行积累，这里只证明采集通路是通的）
  5. 人工补标通路：false_accept 这类架构无法自判的指标，能用 CLI 补进去
  6. 指标字典完整性：CATALOG 每项都有中文名/单位/类别/采集方式

退出码：全过 exit 0，任一失败 exit 1。
"""
import json
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS = os.path.join(ROOT, "scripts")
METRICS_DIR = os.path.join(ROOT, "data", "metrics")
PROCESS_DIR = os.path.join(ROOT, "data", "process")
TEST_ID = 999
TEST_WS = os.path.join(ROOT, "data", "_metrictest")

sys.path.insert(0, SCRIPTS)


def fail(msg):
    print(f"FAIL: {msg}")
    sys.exit(1)


def _clean():
    for p in (os.path.join(METRICS_DIR, f"{TEST_ID}.jsonl"),
              os.path.join(PROCESS_DIR, f"{TEST_ID}.jsonl")):
        if os.path.exists(p):
            os.remove(p)
    if os.path.isdir(TEST_WS):
        shutil.rmtree(TEST_WS, ignore_errors=True)


def load(iid):
    p = os.path.join(METRICS_DIR, f"{iid}.jsonl")
    if not os.path.exists(p):
        return []
    with open(p, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def main():
    _clean()

    print("[1/6] 端到端：mock 跑一次 orchestrator（--instance 999）")
    cmd = [sys.executable, os.path.join(SCRIPTS, "orchestrator.py"),
           "--task", "写一个 greet 函数并配 pytest",
           "--workspace", TEST_WS, "--mock", "--skip-clarify",
           "--max-iter", "3", "--instance", str(TEST_ID)]
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=180)
    if r.returncode != 0:
        fail(f"orchestrator 退出码 {r.returncode}\n{r.stdout[-600:]}\n{r.stderr[-600:]}")
    rows = load(TEST_ID)
    if not rows:
        fail("指标文件为空——采集层没落盘")
    vals = {x["name"]: x["value"] for x in rows}
    print(f"      采集 {len(rows)} 项：{sorted(vals)}")

    print("[2/6] 核心指标是否齐全")
    need = ["iterations", "wall_clock_sec", "llm_calls", "prompt_tokens_total",
            "completion_tokens_total", "prompt_chars_total", "files_delivered",
            "verifier_configured", "outcome_is_done", "max_iter_reached", "trace_steps"]
    missing = [n for n in need if n not in vals]
    if missing:
        fail(f"缺少指标：{missing}")

    print("[3/6] 取值是否合理")
    if vals["iterations"] < 1:
        fail(f"iterations 应 >=1，实际 {vals['iterations']}")
    if vals["llm_calls"] < 2:
        fail(f"一轮至少 2 次 LLM 调用（worker+boss），实际 {vals['llm_calls']}")
    if vals["prompt_chars_total"] <= 0:
        fail("快照字符总量应 >0，说明根本没喂上下文")
    if vals["wall_clock_sec"] < 0:
        fail("耗时为负")
    vf, vr = vals.get("verifier_fail", 0), vals.get("verifier_runs", 0)
    if vf > vr:
        fail(f"verifier 失败次数 {vf} 不可能大于运行次数 {vr}")
    if vals["verifier_configured"] not in (0, 1):
        fail("verifier_configured 应为 0/1")

    print("[4/6] 单元级：Metrics 累加与落盘一致")
    from metrics import Metrics, CATALOG
    m = Metrics(instance_id=TEST_ID)
    m.inc("gate_interceptions", 2)
    m.inc("gate_interceptions", 1)
    m.inc("gate_force_stops", 1)
    m.set("iterations", 7)
    written = m.close()
    if len(written) != 3:
        fail(f"close() 应写 3 条，实际 {len(written)}")
    vals2 = {x["name"]: x["value"] for x in load(TEST_ID)}
    if vals2.get("gate_interceptions") != 3:
        fail(f"gate_interceptions 累加错误：{vals2.get('gate_interceptions')}")
    if vals2.get("iterations") != 7:
        fail(f"iterations 应为 7（后写覆盖），实际 {vals2.get('iterations')}")

    print("[5/6] 闸门指标通路（创新点的两个核心证据）")
    for k, expect in (("gate_interceptions", 3), ("gate_force_stops", 1)):
        if k not in CATALOG:
            fail(f"指标字典缺少 {k}")
        got = vals2.get(k)
        if got != expect:
            fail(f"{k} 写入/读回不一致：期望 {expect}，实际 {got}——闸门证据采集通路不通")
        print(f"      {k} = {got} ✓")

    print("[6/6] 人工补标通路 + 指标字典完整性")
    from metrics import record_metric
    record_metric(TEST_ID, "false_accept", 0, note="人工复核用")
    if "false_accept" not in {x["name"] for x in load(TEST_ID)}:
        fail("false_accept 补标失败")
    for k, v in CATALOG.items():
        if len(v) != 4 or not all(v):
            fail(f"指标字典 {k} 不完整：{v}")

    _clean()
    print("\nPASS: 指标自动采集生效，闸门证据可采、人工补标可用、字典完整")
    sys.exit(0)


if __name__ == "__main__":
    main()
