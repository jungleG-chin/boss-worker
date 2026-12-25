"""verify_experiment_env.py — 客观校验「实验环境」本身是可用的。

为什么连实验环境都要校验：
    实验跑几百次才发现 verifier 写错 / 任务缺文件 / 开关没生效，成本极高。
    这里用退出码先把环境证明一遍（全部零 API 成本）：
      1. 任务集结构完整（task.md + verifier.txt + setup/ + gold/ + broken/）
      2. verifier 自检全过（正确解 rc=0、错误解 rc!=0）← 实例 #10 的教训
      3. 冒烟跑批真的把三组数据落进 raw.csv，且 mode 列确实不同（开关没失效）
      4. 冒烟数据带 real=0 标记，不会混进正式统计

用法：python 实验/verify_experiment_env.py
"""
from __future__ import annotations

import csv
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RUNNER = os.path.join(HERE, "run_experiment.py")
TASKS_DIR = os.path.join(HERE, "tasks")
RAW_CSV = os.path.join(HERE, "results", "raw.csv")
RUNS_DIR = os.path.join(HERE, "runs")
PY = sys.executable


def run(args, **kw):
    return subprocess.run([PY, RUNNER] + args, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", cwd=ROOT, **kw)


def main() -> int:
    fails = []

    # 1. 任务集结构
    print("[1/6] 任务集结构")
    tasks = [d for d in sorted(os.listdir(TASKS_DIR)) if os.path.isdir(os.path.join(TASKS_DIR, d))]
    if not tasks:
        fails.append("实验/tasks 下没有任何任务")
    for t in tasks:
        d = os.path.join(TASKS_DIR, t)
        need = ["task.md", "verifier.txt", "setup", "gold", "broken"]
        missing = [n for n in need if not os.path.exists(os.path.join(d, n))]
        if missing:
            fails.append(f"任务 {t} 缺：{missing}")
        else:
            print(f"      {t:<10} ✓ task.md / verifier.txt / setup / gold / broken")
    if tasks:
        print(f"      共 {len(tasks)} 个任务（正式实验建议 20-30 个）")

    # 2. verifier 自检
    print("[2/6] verifier 自检（正确解 rc=0，错误解 rc!=0）")
    p = run(["--precheck"])
    if p.returncode != 0:
        fails.append("verifier 自检未通过：" + p.stdout.strip()[-200:])
    else:
        print("      " + p.stdout.strip().splitlines()[-1])

    # 3. 骨架任务的 verifier 必须「默认不通过」——否则 --precheck 形同虚设
    print("[3/6] new_task.py 骨架：没写 check.py 时必须被 precheck 抓出来")
    import shutil
    probe = "_skeleton_probe"
    pd = os.path.join(TASKS_DIR, probe)
    shutil.rmtree(pd, ignore_errors=True)
    pn = subprocess.run([PY, os.path.join(HERE, "new_task.py"), "--name", probe,
                         "--desc", "骨架自检用的临时任务"], capture_output=True, text=True,
                        encoding="utf-8", errors="replace", cwd=ROOT)
    if pn.returncode != 0:
        fails.append("new_task.py 生成骨架失败：" + (pn.stdout + pn.stderr)[-200:])
    else:
        pp = run(["--precheck", "--tasks", probe])
        if pp.returncode == 0:
            fails.append("骨架任务（check.py 没写）居然通过了 precheck → precheck 是摆设")
        else:
            print("      骨架默认不通过，被 precheck 抓出 ✓")
    shutil.rmtree(pd, ignore_errors=True)

    # 4. 冒烟跑批（mock，零成本），跑完复原 raw.csv 与 runs/
    print("[4/6] 冒烟跑批：三组是否真的落进 raw.csv")
    # 只数「数据行」，表头不算（否则第一次跑时表头会被当成数据）
    def data_rows():
        if not os.path.exists(RAW_CSV):
            return []
        return list(csv.DictReader(open(RAW_CSV, encoding="utf-8")))

    before = data_rows()
    runs_before = set(os.listdir(RUNS_DIR)) if os.path.isdir(RUNS_DIR) else set()
    p = run(["--mock", "--tasks", tasks[0] if tasks else "greeter", "--repeats", "1",
             "--max-iter", "3"])
    if p.returncode != 0:
        fails.append("冒烟跑批失败：" + (p.stdout + p.stderr)[-300:])
    rd = data_rows()[len(before):]
    if len(rd) < 3:
        fails.append(f"冒烟只落了 {len(rd)} 行（应 >=3，三组各一行）")
    else:
        modes = [r["mode"] for r in rd]
        print(f"      新增 {len(rd)} 行，mode={modes}")
        if set(modes) != {"none", "advisory", "authoritative"}:
            fails.append(f"三组不全：{modes}")
        if any(r.get("real") != "0" for r in rd):
            fails.append("mock 冒烟数据必须标 real=0（否则会混进正式统计）")
        if any(not r.get("instance") for r in rd):
            fails.append("有的行没有 instance id → 指标层对不上账")
    # 复原：把冒烟写的行删掉，避免脏数据留在正式表里
    if before:
        import io
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=list(before[0].keys()))
        w.writeheader()
        w.writerows(before)
        open(RAW_CSV, "w", encoding="utf-8").write(buf.getvalue())
    elif os.path.exists(RAW_CSV):
        os.remove(RAW_CSV)
    for d in set(os.listdir(RUNS_DIR)) - runs_before:
        shutil.rmtree(os.path.join(RUNS_DIR, d), ignore_errors=True)

    # 5. 预算能算出来（问"100 块够不够"之前得先有单价）
    print("[5/6] 成本估算能否算出数字")
    import json
    mj = os.path.join(HERE, "configs", "models.json")
    mcfg = json.load(open(mj, encoding="utf-8")) if os.path.exists(mj) else {}
    primary = mcfg.get("recommended_plan", {}).get("primary", "deepseek-flash")
    pm = mcfg.get("models", {}).get(primary, {})
    if pm.get("input_per_mtok") is None:
        fails.append(f"models.json 里主模型 {primary} 没有单价 → 算不出预算")
    else:
        pc = subprocess.run([PY, os.path.join(HERE, "cost_estimate.py"),
                             "--tasks", "20", "--repeats", "3", "--models", primary],
                            capture_output=True, text=True, encoding="utf-8",
                            errors="replace", cwd=ROOT)
        if pc.returncode != 0 or "合计" not in pc.stdout:
            fails.append("cost_estimate.py 跑不出结果：" + (pc.stdout + pc.stderr)[-200:])
        else:
            line = [l for l in pc.stdout.splitlines() if l.startswith("合计")]
            print(f"      {primary}: {line[0].strip() if line else 'OK'}")

    # 6. 指标层对得上账
    print("[6/6] dry-run 能算出矩阵规模，且不给密钥时拒绝真跑")
    p = run(["--dry-run", "--repeats", "3"])
    if "次运行" not in p.stdout:
        fails.append("dry-run 没打印矩阵规模")
    else:
        print("      " + p.stdout.strip().splitlines()[0])
    env = dict(os.environ)
    env.pop("BOSSWORKER_API_KEY", None)
    p = subprocess.run([PY, RUNNER, "--repeats", "1", "--tasks", tasks[0] if tasks else "greeter",
                        "--api-key", "sk-invalid-probe-only"], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", cwd=ROOT, env=env)
    out = p.stdout + p.stderr
    if "FAIL" not in out or p.returncode == 0:
        fails.append("密钥无效时应被 preflight 拦下（否则几百次运行全是废数据）")
    else:
        print("      无效密钥已被 preflight 拦下 ✓（" + out.strip().splitlines()[-1][:60] + "）")

    if fails:
        print()
        for f in fails:
            print("FAIL:", f)
        return 1
    print("\nPASS: 实验环境可用——任务集完整、verifier 能抓错（含骨架负向测试）、"
          "三组能落数、预算可算、mock 不污染正式统计")
    return 0


if __name__ == "__main__":
    sys.exit(main())
