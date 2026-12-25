"""run_experiment.py — boss-worker 架构消融实验的驱动器。

为什么单独要一个驱动器：
    消融实验需要「任务集 × 三组闸门 × 模型 × 重复次数」的交叉跑批，
    手敲命令既记不全也容易漏掉某组，事后分不清哪条数据是哪一组。
    这里把矩阵跑批 + 数据落表 + verifier 自检一次性做掉，跑出来的
    results/raw.csv 就是论文里那张表的数据源。

三件事：
    1. --precheck：先证明每个 verifier 自己是对的（正确解 rc=0、错误解 rc!=0）。
       【这是实例 #10 的教训】verifier 写错会让整组数据作废。
    2. 跑批：每组每次运行都登记一个 instance id，指标自动进 data/metrics/<id>.jsonl。
    3. 汇总：results/raw.csv（每次一行）+ results/summary.md（按组聚合）。

用法：
    python 实验/run_experiment.py --precheck
    python 实验/run_experiment.py --dry-run
    python 实验/run_experiment.py --mock --repeats 1                 # 零成本冒烟
    python 实验/run_experiment.py --provider deepseek --api-key sk-xxx
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)                      # boss-worker/
SCRIPTS = os.path.join(ROOT, "scripts")
TASKS_DIR = os.path.join(HERE, "tasks")
RUNS_DIR = os.path.join(HERE, "runs")
RESULTS = os.path.join(HERE, "results")
RAW_CSV = os.path.join(RESULTS, "raw.csv")
PY = sys.executable
ORCH = os.path.join(SCRIPTS, "orchestrator.py")
sys.path.insert(0, SCRIPTS)

import metrics as metrics_mod            # noqa: E402
import record_instance as ri             # noqa: E402

MODES = ["none", "advisory", "authoritative"]
FIELDS = ["ts", "task", "mode", "model", "real", "repeat", "instance", "final", "iterations",
          "llm_calls", "prompt_tokens", "completion_tokens", "verifier_runs",
          "verifier_fail", "gate_interceptions", "gate_force_stops", "advisory_overrides",
          "false_accept_auto", "crashed", "wall_clock_sec", "run_dir"]


# ---------------------------------------------------------------- 任务集
def load_tasks(names=None) -> list[dict]:
    out = []
    for name in sorted(os.listdir(TASKS_DIR)):
        d = os.path.join(TASKS_DIR, name)
        if not os.path.isdir(d) or (names and name not in names):
            continue
        task_md = os.path.join(d, "task.md")
        verifier_txt = os.path.join(d, "verifier.txt")
        if not (os.path.exists(task_md) and os.path.exists(verifier_txt)):
            print(f"[warn] 任务 {name} 缺 task.md 或 verifier.txt，跳过")
            continue
        out.append({
            "name": name,
            "task": open(task_md, encoding="utf-8").read().strip(),
            "verify": open(verifier_txt, encoding="utf-8").read().strip(),
            "dir": d,
        })
    return out


def _build_ws(dest: str, task_dir: str, extra: str | None) -> str:
    """把预置文件 + 指定解法（gold/broken）拷进一个干净工作区。"""
    os.makedirs(dest, exist_ok=True)
    setup = os.path.join(task_dir, "setup")
    if os.path.isdir(setup):
        shutil.copytree(setup, dest, dirs_exist_ok=True)
    if extra:
        src = os.path.join(task_dir, extra)
        if os.path.isdir(src):
            shutil.copytree(src, dest, dirs_exist_ok=True)
    return dest


def precheck(tasks) -> int:
    """verifier 自检：正确解必须 rc=0，错误解必须 rc!=0。"""
    print(f"{'任务':<12}{'正确解':<10}{'错误解':<10}结论")
    print("-" * 44)
    bad = 0
    for t in tasks:
        tmp = os.path.join(HERE, ".precheck")
        shutil.rmtree(tmp, ignore_errors=True)
        g = _build_ws(os.path.join(tmp, "gold"), t["dir"], "gold")
        b = _build_ws(os.path.join(tmp, "broken"), t["dir"], "broken")
        rg = subprocess.run(t["verify"], cwd=g, shell=True,
                            capture_output=True, text=True, encoding="utf-8", errors="replace")
        rb = subprocess.run(t["verify"], cwd=b, shell=True,
                            capture_output=True, text=True, encoding="utf-8", errors="replace")
        ok = (rg.returncode == 0 and rb.returncode != 0)
        if not ok:
            bad += 1
        print(f"{t['name']:<12}{'rc=' + str(rg.returncode):<10}{'rc=' + str(rb.returncode):<10}"
              f"{'OK' if ok else '✗ verifier 没抓到错误解'}")
        if rg.returncode != 0:
            print(f"   正确解都过不了：{rg.stdout.strip()[:200]}")
    shutil.rmtree(os.path.join(HERE, ".precheck"), ignore_errors=True)
    print()
    if bad:
        print(f"FAIL: {bad} 个任务的 verifier 不合格（verifier 自身必须先被验证）")
        return 1
    print(f"PASS: {len(tasks)} 个任务的 verifier 都能区分正确解与错误解")
    return 0


# ---------------------------------------------------------------- 跑批
def one_run(task, mode, model, repeat, args) -> dict:
    slug = f"{datetime.now().strftime('%m%d-%H%M%S')}_{task['name']}_{mode}_{model or 'default'}_r{repeat}"
    run_dir = os.path.join(RUNS_DIR, slug)
    ws = os.path.join(run_dir, "ws")
    _build_ws(ws, task["dir"], None)

    inst = ri.append_instance({
        # mock 冒烟会登记大量实例，必须标出来，否则会污染日常账本的统计
        "project": "ablation-mock（mock 冒烟·不进统计）" if args.mock else "ablation",
        "goal": f"[{mode}] {task['name']}",
        "boss": model or "default",
        "worker": model or "default",
        "transport": "同进程函数互调",
        "subtasks": 1,
        "iterations": 0,
        "verifier": task["verify"],
        "verifier_passed": "na",
        "outcome": "partial",
        "issues": [],
        "improvements": [],
        "artifacts": [os.path.relpath(run_dir, ROOT)],
    })
    iid = inst["id"]

    cmd = [PY, ORCH, "--task", task["task"], "--workspace", ws.replace("\\", "/"),
           "--verify", task["verify"], "--verifier-mode", mode,
           "--max-iter", str(args.max_iter), "--instance", str(iid), "--skip-clarify"]
    if args.mock:
        cmd.append("--mock")
        cmd.append("--boss-stubborn")     # 固定 Boss 行为，保证三组唯一变量是闸门权限
    if model:
        cmd += ["--provider", model]
    if args.api_key:
        cmd += ["--api-key", args.api_key]
    # 温度固定住：同一任务重复跑 N 次才有意义（否则差异来自随机性而不是闸门）
    if not args.mock and args.temperature is not None:
        cmd += ["--temperature", str(args.temperature)]

    t0 = time.time()
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", cwd=ROOT)
    dur = round(time.time() - t0, 1)
    out = p.stdout + p.stderr
    with open(os.path.join(run_dir, "run.log"), "w", encoding="utf-8") as f:
        f.write("CMD: " + " ".join(cmd) + "\n\n" + out)

    final = "(未找到 RESULT)"
    for line in out.splitlines():
        if line.startswith("===== RESULT:"):
            final = line.replace("===== RESULT:", "").replace("=====", "").strip()

    m = metrics_mod.report(iid)
    row = {
        "ts": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        # mock 数据必须能和真实数据分开，否则会混进统计里（token 是估算值）
        "task": task["name"], "mode": mode,
        "model": "mock" if args.mock else (model or "default"),
        "real": 0 if args.mock else 1,
        "repeat": repeat, "instance": iid, "final": final,
        "iterations": m.get("iterations", 0), "llm_calls": m.get("llm_calls", 0),
        "prompt_tokens": m.get("prompt_tokens_total", 0),
        "completion_tokens": m.get("completion_tokens_total", 0),
        "verifier_runs": m.get("verifier_runs", 0), "verifier_fail": m.get("verifier_fail", 0),
        "gate_interceptions": m.get("gate_interceptions", 0),
        "gate_force_stops": m.get("gate_force_stops", 0),
        "advisory_overrides": m.get("advisory_overrides", 0),
        "false_accept_auto": m.get("false_accept_auto", 0),
        "crashed": m.get("crashed", 0), "wall_clock_sec": dur,
        "run_dir": os.path.relpath(run_dir, ROOT),
    }
    ri.update_instance(iid, {
        "iterations": row["iterations"],
        "outcome": "success" if final.startswith("DONE") else "fail",
        "verifier_passed": "na" if mode == "none" else ("yes" if row["verifier_runs"]
                                                        and not row["verifier_fail"] else "no"),
    })
    return row


def append_row(row):
    os.makedirs(RESULTS, exist_ok=True)
    new = not os.path.exists(RAW_CSV)
    with open(RAW_CSV, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new:
            w.writeheader()
        w.writerow(row)


def review_list() -> str | None:
    """生成人工复核清单 results/needs_review.md。

    为什么必须人工：架构只能记录"它自己说完成了"和"verifier 的退出码"，
    但"交付物是不是真的解决了问题"它判不了。这个 false_accept 是
    四类指标里唯一标 manual 的一项，也是审稿/答辩最容易被追问的一项。
    """
    if not os.path.exists(RAW_CSV):
        return None
    rows = list(csv.DictReader(open(RAW_CSV, encoding="utf-8")))
    rows = [r for r in rows if r.get("real") != "0"]      # mock 不值得人工看

    def num(r, k):
        try:
            return float(r.get(k) or 0)
        except ValueError:
            return 0.0

    must, spot = [], []
    for r in rows:
        iid = r["instance"]
        why = []
        if r["final"].startswith("DONE"):
            why.append("被判完成（要确认真达标，不是错误接受）")
        if num(r, "false_accept_auto") == 1:
            why.append("⚠ verifier 失败却收工 = 错误接受")
        if r.get("crashed") == "1":
            why.append("崩溃/异常中断（要判断是架构问题还是外部环境如余额不足）")
        if why:
            must.append((r, "; ".join(why)))
            continue
        if num(r, "gate_force_stops") > 0:
            spot.append((r, "verifier 已过但 Boss 仍想继续 → 抽查有没有'过度收工'"))
        elif num(r, "advisory_overrides") > 0:
            spot.append((r, "Boss 否决了 verifier → 抽查否决得对不对"))
        elif num(r, "iterations") >= 4:
            spot.append((r, "轮数偏多 → 抽查卡在哪"))

    L = ["# 人工复核清单（自动筛选，勾完记得把结果写回指标）", "",
         f"- 生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
         f"- 真实运行 {len(rows)} 条：**必看 {len(must)} 条**，抽查 {len(spot)} 条", "",
         "## 怎么看一条", "",
         "1. 打开 `run_dir` 里的工作区，拿交付物对照该任务的 `task.md` 逐条要求过一遍；",
         "2. 判定：**达标 = 0**，**不达标 = 1**（不达标就是 false_accept，这是主指标）；",
         "3. 把判定写回指标（下面每条都给了现成命令），写回去以后统计才完整。", "",
         "## 必看（判完成 / 错误接受 / 崩溃）", ""]
    if not must:
        L.append("（暂无）")
    for r, why in must:
        L += [f"- [ ] **#{r['instance']}** · `{r['task']}` · `{r['mode']}` · `{r['model']}` · "
              f"r{r['repeat']} → {r['final']}",
              f"  - 原因：{why}",
              f"  - 工作区：`{r['run_dir']}`",
              f"  - 写回：`python scripts/metrics.py --instance {r['instance']} "
              f"--name false_accept --value 0或1 --note \"人工复核\"`", ""]
    L += ["## 抽查（异常但未必是问题）", ""]
    if not spot:
        L.append("（暂无）")
    for r, why in spot:
        L += [f"- [ ] **#{r['instance']}** · `{r['task']}` · `{r['mode']}` → {r['final']} — {why}",
              f"  - 工作区：`{r['run_dir']}`", ""]
    L += ["## 还有两件架构自己判不了的", "",
          "1. **verifier 覆盖度**：verifier 跑通 ≠ 它真的检查了任务的每个要求。"
          "每个任务至少人工看一次 `setup/check.py`，问一句'它漏了什么'。",
          "2. **交付物可用性**：跑通测试 ≠ 能用。真实任务尤其要看"
          "'拿到真实数据上会不会挂'。", ""]

    path = os.path.join(RESULTS, "needs_review.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    return path


def summarize():
    if not os.path.exists(RAW_CSV):
        return
    rows = list(csv.DictReader(open(RAW_CSV, encoding="utf-8")))
    if not rows:
        return
    n_mock = sum(1 for r in rows if r.get("real") == "0")
    rows = [r for r in rows if r.get("real") != "0"]      # mock 只用于冒烟，不进统计
    if not rows:
        print("（只有 mock 数据，未生成汇总；正式结论需要真实 LLM 样本）")
        return
    by = {}
    for r in rows:
        by.setdefault(r["mode"], []).append(r)

    def num(r, k):
        try:
            return float(r.get(k) or 0)
        except ValueError:
            return 0.0

    L = ["# 消融实验汇总（自动汇总，勿手改）", "",
         f"- 生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
         f"- 样本数：**{len(rows)}** 次真实运行（另有 {n_mock} 条 mock 冒烟数据已排除）",
         f"- 数据源 `results/raw.csv`", "",
         "| 组 | 样本 | 完成率 | 错误接受率 | 闸门拦截率 | 平均轮数 | 平均LLM调用 | 平均prompt token |",
         "|---|---|---|---|---|---|---|---|"]
    for mode in MODES:
        g = by.get(mode, [])
        if not g:
            continue
        n = len(g)
        done = sum(1 for r in g if r["final"].startswith("DONE"))
        fa = sum(1 for r in g if num(r, "false_accept_auto") == 1)
        vr = sum(num(r, "verifier_runs") for r in g)
        gi = sum(num(r, "gate_interceptions") for r in g)
        L.append(f"| {mode} | {n} | {done/n:.0%} | {fa/n:.0%} | "
                 f"{(gi/vr if vr else 0):.0%} | {sum(num(r,'iterations') for r in g)/n:.1f} | "
                 f"{sum(num(r,'llm_calls') for r in g)/n:.1f} | "
                 f"{sum(num(r,'prompt_tokens') for r in g)/n:.0f} |")
    L += ["",
          "- **错误接受率** = 客观 verifier 失败却仍被判完成的比例 → 主指标。",
          "- **闸门拦截率** = gate_interceptions / verifier_runs → 独门指标（只有③有，①②恒为 0）。",
          "- ⚠ mock 模式下 token 是估算值；正式结论需真实 LLM 样本。",
          "- ⚠ `false_accept`（判完成但实际不达标）架构判不了 → 见 `needs_review.md`，必须人工过一遍。"]
    with open(os.path.join(RESULTS, "summary.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")


def main() -> int:
    p = argparse.ArgumentParser(description="boss-worker 消融实验驱动器")
    p.add_argument("--tasks", default=None, help="任务名，逗号分隔（默认全部）")
    p.add_argument("--modes", default=None, help="消融组，逗号分隔（默认读 configs/experiment.json）")
    p.add_argument("--models", default=None, help="provider 名，逗号分隔（空=用 config 默认模型）")
    p.add_argument("--repeats", type=int, default=None, help="每组重复次数（降方差）")
    p.add_argument("--max-iter", type=int, default=None, help="每次运行的迭代上限")
    p.add_argument("--mock", action="store_true", help="零成本冒烟（自动开 --boss-stubborn）")
    p.add_argument("--api-key", default=None, help="覆盖密钥（也可用环境变量 BOSSWORKER_API_KEY）")
    p.add_argument("--precheck", action="store_true", help="只做 verifier 自检，不跑实验")
    p.add_argument("--dry-run", action="store_true", help="只打印矩阵，不跑")
    p.add_argument("--review", action="store_true",
                   help="只生成人工复核清单 results/needs_review.md（架构判不了的项：false_accept 等）")
    p.add_argument("--temperature", type=float, default=None,
                   help="传给模型的 temperature（默认读 configs/experiment.json，正式实验建议 0~0.2）")
    args = p.parse_args()

    # 默认值：命令行 > configs/experiment.json > 内置
    cfg_path = os.path.join(HERE, "configs", "experiment.json")
    ecfg = json.load(open(cfg_path, encoding="utf-8")) if os.path.exists(cfg_path) else {}
    args.tasks = args.tasks or ecfg.get("tasks")
    args.modes = args.modes or ecfg.get("modes", "none,advisory,authoritative")
    args.models = args.models or ecfg.get("models")
    if args.repeats is None:
        args.repeats = int(ecfg.get("repeats", 3))
    if args.max_iter is None:
        args.max_iter = int(ecfg.get("max_iter", 5))
    if args.temperature is None:
        args.temperature = float(ecfg.get("temperature", 0.2))

    names = [x for x in (args.tasks or "").split(",") if x]
    tasks = load_tasks(names)
    if not tasks:
        print("（没有可用任务，先在 实验/tasks/<name>/ 放 task.md + verifier.txt + setup/ + gold/ + broken/）")
        return 1

    if args.precheck:
        return precheck(tasks)
    if args.review:
        path = review_list()
        print(f"人工复核清单 → {os.path.relpath(path, ROOT)}" if path else "（没有真实运行可复核）")
        return 0 if path else 1

    modes = [x for x in args.modes.split(",") if x]
    models = [x for x in (args.models or "").split(",") if x] or [None]
    total = len(tasks) * len(modes) * len(models) * args.repeats
    print(f"实验矩阵：{len(tasks)} 任务 × {len(modes)} 组 × {len(models)} 模型 × {args.repeats} 重复 "
          f"= **{total} 次运行**")
    print(f"  任务：{[t['name'] for t in tasks]}")
    print(f"  组　：{modes}")
    print(f"  模型：{[m or 'config默认' for m in models]}")
    if args.dry_run:
        return 0

    if not args.mock:
        cfg = json.load(open(os.path.join(SCRIPTS, "config.json"), encoding="utf-8"))
        key = args.api_key or os.environ.get("BOSSWORKER_API_KEY") or cfg.get("llm", {}).get("api_key", "")
        if not key or key == "YOUR_KEY":
            print("FAIL: 真实模式需要密钥（--api-key / BOSSWORKER_API_KEY / config.json），"
                  "或先加 --mock 冒烟")
            return 1
        # 起飞前先探一下：否则几百次运行全撞在 401/余额不足上才发现
        import llm as llm_mod
        import config as cfg_mod
        cfg = cfg_mod.load_config(os.path.join(SCRIPTS, "config.json"))
        first_model = (args.models or "").split(",")[0]
        if first_model:
            preset = cfg.get("providers", {}).get(first_model)
            if not preset:
                print(f"FAIL: 未知 provider {first_model}（可选：{list(cfg.get('providers', {}))}）")
                return 1
            cfg.setdefault("llm", {}).update(preset)
        cfg.setdefault("llm", {})["api_key"] = key
        print(f"[preflight] 探一次最小请求（{cfg['llm'].get('model')} @ {cfg['llm'].get('base_url')}）…")
        try:
            llm_mod.llm_chat("You answer OK.", "Reply with exactly: OK", cfg, mock=False)
        except Exception as e:
            print(f"FAIL: 模型不可用（{type(e).__name__}: {e}）——先解决密钥/余额再跑批，"
                  f"否则几百次运行全是废数据。")
            return 1
        print("[preflight] OK，开始跑批")

    done = 0
    for t in tasks:
        for mode in modes:
            for model in models:
                for rep in range(1, args.repeats + 1):
                    row = one_run(t, mode, model, rep, args)
                    append_row(row)
                    done += 1
                    print(f"[{done}/{total}] {t['name']} · {mode} · {model or 'default'} "
                          f"· r{rep} → {row['final']} "
                          f"(轮={row['iterations']} 拦截={row['gate_interceptions']} "
                          f"错误接受={row['false_accept_auto']} 崩溃={row['crashed']})")
    summarize()
    path = review_list()
    print(f"\n数据 → {os.path.relpath(RAW_CSV, ROOT)}")
    print(f"汇总 → {os.path.relpath(os.path.join(RESULTS, 'summary.md'), ROOT)}")
    if path:
        print(f"⚠ 人工复核清单 → {os.path.relpath(path, ROOT)}"
              f"（false_accept 架构判不了，必须你自己过一遍）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
