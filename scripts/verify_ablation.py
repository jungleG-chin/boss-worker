"""verify_ablation.py — 客观校验「消融开关」真的把三组区分开了。

为什么要这个脚本：
    消融实验的前提是「三组确实跑在不同的规则下」。如果 --verifier-mode 只是加了个参数
    但行为没变，后面攒的所有数据都是假的。所以先用可重复的 mock 跑一遍，用退出码证明：

                     Boss 行为固定（--boss-stubborn，第2轮必说 DONE）
    ① none           → 直接收工，且客观校验其实是失败的 = 错误接受（false_accept）
    ② advisory       → Boss 否决失败的 verifier 也收工 = advisory_overrides
    ③ authoritative  → 闸门把 Boss 的 DONE 打回 CONTINUE = gate_interceptions

    三组唯一的变量是闸门权限，这才是干净的对照。

用法：python scripts/verify_ablation.py
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable
ORCH = os.path.join(ROOT, "scripts", "orchestrator.py")
DATA = os.path.join(ROOT, "data")

# 一定失败的 verifier / 一定成功的 verifier
FAIL_CMD = "python -c \"import sys; sys.exit(1)\""
PASS_CMD = "python -c \"import sys; sys.exit(0)\""
TASK = "写一个 greeter.py，greet(name) 返回 'Hello, <name>!'"

TEST_IDS = [901, 902, 903, 904]      # 临时实例 id，跑完清理


def run_mode(mode: str, verify_cmd: str, iid: int, ws: str) -> tuple[str, dict]:
    """跑一次，返回 (最终判定, 指标字典)。"""
    cmd = [PY, ORCH, "--task", TASK, "--workspace", ws, "--mock", "--boss-stubborn",
           "--verifier-mode", mode, "--verify", verify_cmd, "--max-iter", "3",
           "--instance", str(iid), "--skip-clarify"]
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", cwd=ROOT)
    out = p.stdout + p.stderr
    m = re.search(r"===== RESULT: (.+?) =====", out)
    final = m.group(1).strip() if m else "(未找到 RESULT)"
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    import importlib
    metrics = importlib.import_module("metrics")
    return final, metrics.report(iid), out


def metrics_of(iid: int) -> dict:
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    import importlib
    metrics = importlib.import_module("metrics")
    return metrics.report(iid)


def cleanup():
    for iid in TEST_IDS:
        for sub in ("process", "metrics"):
            p = os.path.join(DATA, sub, f"{iid}.jsonl")
            if os.path.exists(p):
                os.remove(p)
    for d in ("ablation_fail", "ablation_pass"):
        shutil.rmtree(os.path.join(DATA, d), ignore_errors=True)


def main() -> int:
    fails = []
    cleanup()
    try:
        print("[1/4] verifier 必失败 + 顽固 Boss：三组的最终判定应该不同")
        ws = os.path.join(DATA, "ablation_fail")
        os.makedirs(ws, exist_ok=True)

        f_none, _, _ = run_mode("none", FAIL_CMD, 901, ws)
        print(f"      ① none          → {f_none}")
        m_none = metrics_of(901)
        if not f_none.startswith("DONE"):
            fails.append(f"① none 应该直接收工，实际 {f_none}")
        if m_none.get("false_accept_auto") != 1:
            fails.append(f"① none 应该记 false_accept_auto=1（客观失败却收工），实际 {m_none.get('false_accept_auto')}")
        if m_none.get("gate_interceptions"):
            fails.append("① none 不该有闸门拦截（压根没闸门）")

        f_adv, _, _ = run_mode("advisory", FAIL_CMD, 902, ws)
        print(f"      ② advisory      → {f_adv}")
        m_adv = metrics_of(902)
        if "advisory" not in f_adv:
            fails.append(f"② advisory 应该以 Boss 否决收工，实际 {f_adv}")
        if m_adv.get("advisory_overrides", 0) < 1:
            fails.append("② advisory 应该记 advisory_overrides>=1")
        if m_adv.get("gate_interceptions"):
            fails.append("② advisory 不该有强制拦截（闸门只有建议权）")

        f_auth, _, _ = run_mode("authoritative", FAIL_CMD, 903, ws)
        print(f"      ③ authoritative → {f_auth}")
        m_auth = metrics_of(903)
        if f_auth.startswith("DONE"):
            fails.append(f"③ authoritative 不该收工（verifier 一直失败），实际 {f_auth}")
        if not m_auth.get("gate_interceptions"):
            fails.append("③ authoritative 应该记 gate_interceptions>=1（Boss 的 DONE 被打回）")
        if m_auth.get("false_accept_auto") == 1:
            fails.append("③ authoritative 不该出现错误接受")

        print("[2/4] 组间可比性：三组除闸门外其余条件一致（Boss 行为被固定住）")
        if not (m_none.get("verifier_mode") == "none"
                and m_adv.get("verifier_mode") == "advisory"
                and m_auth.get("verifier_mode") == "authoritative"):
            fails.append("verifier_mode 没写进指标，分组信息会丢")
        for label, m in (("①", m_none), ("②", m_adv), ("③", m_auth)):
            if m.get("verifier_runs", 0) < 1:
                fails.append(f"{label} 组 verifier 一次都没跑，实验不成立")
        print(f"      verifier_runs：①{m_none.get('verifier_runs')} "
              f"②{m_adv.get('verifier_runs')} ③{m_auth.get('verifier_runs')}")

        print("[3/4] 对照组：verifier 必通过时，③应该强制收工（gate_force_stops）")
        ws2 = os.path.join(DATA, "ablation_pass")
        os.makedirs(ws2, exist_ok=True)
        f_ok, _, _ = run_mode("authoritative", PASS_CMD, 904, ws2)
        m_ok = metrics_of(904)
        print(f"      authoritative + 通过的 verifier → {f_ok}")
        if not f_ok.startswith("DONE"):
            fails.append(f"verifier 通过时应收工，实际 {f_ok}")

        print("[4/4] 未配置 --verify 时自动降级为 none（不会假装自己有闸门）")
        p = subprocess.run([PY, ORCH, "--task", TASK, "--workspace", ws2, "--mock",
                            "--max-iter", "1"], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", cwd=ROOT)
        if "降级为 none" not in (p.stdout + p.stderr):
            fails.append("未配置 --verify 时应提示降级为 none")
    finally:
        cleanup()

    if fails:
        print()
        for f in fails:
            print("FAIL:", f)
        return 1
    print("\nPASS: 三组消融行为可区分——无闸门会错误接受、建议模式可被 Boss 否决、权威模式拦截 DONE")
    return 0


if __name__ == "__main__":
    sys.exit(main())
