"""Boss-Worker 协作编排器：主循环 worker -> apply -> verifier -> boss -> (反馈或停止)。

用法：
  python orchestrator.py --task "..." [--workspace <dir>] [--mock] [--max-iter N] [--verify "<cmd>"]

循环：
  for i in 1..max_iter:
      snapshot = 读工作区
      files, msg      = worker(task, snapshot, boss_next)   # 执行者产出文件
      apply files                                        # 写入工作区
      vresult          = verifier(verify_cmd, workspace)  # 客观校验（可选）
      verdict, review  = boss(task, msg, snapshot2, vresult)  # 评审者审查
      if verdict == DONE and (无 verifier 或 vresult 通过):
          break  # 成功收工
      elif verdict == DONE 但 verifier 失败:
          覆盖为 CONTINUE，把 verifier 错误喂回 worker        # 客观闸门
      else:
          boss_next = boss 的下一步指令                       # 继续迭代
"""
import argparse
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import config as cfg_mod
import llm as llm_mod
from workspace import snapshot_text
from tracer import Tracer
from metrics import Metrics
from worker import run as worker_run
from boss import run as boss_run
from verifier import run as verify_run
from clarify import run as clarify_run
from rag import INDEX_PATH, retrieve
from prompts import WORKER_SYS, BOSS_SYS, CLARIFY_SYS

RUN_DIR = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(RUN_DIR)


def apply_files(workspace, files):
    written = []
    for rel, content in files.items():
        full = os.path.join(workspace, rel)
        os.makedirs(os.path.dirname(full) or ".", exist_ok=True)
        with open(full, "w", encoding="utf-8") as f:
            f.write(content)
        written.append(rel)
    return written


def build_rag_context(task: str, top_k: int = 3) -> str:
    """检索 BM25 Top-K 并拼成带出处的任务上下文；未建索引时降级为空串，不让主循环崩。"""
    if not os.path.exists(INDEX_PATH):
        print("[rag] 未找到检索索引，跳过注入（先执行 python scripts/rag.py --build）")
        return ""
    hits = retrieve(task, top_k=top_k)
    if not hits:
        print(f"[rag] 无命中片段，跳过注入 top_k={top_k}")
        return ""
    lines = [f"\n\n[RAG 参考语料（BM25 Top-{top_k}，回答须按出处标注引用）]"]
    for i, h in enumerate(hits, 1):
        lines.append(f"{i}. {h['citation']}\n{h['text']}")
    lines.append("[/RAG 参考语料]")
    print(f"[rag] injected top_k={top_k} hits={len(hits)}")
    return "\n".join(lines)


def read_user_input(prompt):
    """读取用户多行输入，直到空行或 EOF。"""
    print(prompt, end="")
    lines = []
    try:
        while True:
            line = input()
            if line == "":
                break
            lines.append(line)
    except EOFError:
        pass
    return "\n".join(lines)


def run_actions(actions, grants, workspace):
    """执行 Worker 请求的动作，受权限集控制。返回 {action: result}。"""
    results = {}
    for action in actions:
        action = action.strip()
        if not action.startswith("RUN:"):
            results[action] = {
                "returncode": -1,
                "output": f"Unsupported action type: {action}",
            }
            continue
        cmd = action[4:].strip()
        if not grants or "RUN_SHELL" not in grants:
            results[action] = {
                "returncode": -1,
                "output": "Permission denied: RUN_SHELL not granted by Boss.",
            }
            continue
        try:
            r = subprocess.run(
                cmd,
                shell=True,
                cwd=workspace,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=120,
            )
            results[action] = {
                "returncode": r.returncode,
                "output": (r.stdout + r.stderr)[-1200:],
            }
        except Exception as e:  # noqa: BLE001
            results[action] = {"returncode": -1, "output": str(e)}
    return results


def log_iteration(i, rec, log_path):
    os.makedirs(os.path.dirname(log_path), exist_ok=True)
    with open(log_path, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


# 崩溃兜底用的运行期句柄：异常中断时也要把已采到的指标落盘，
# 否则只有成功样本进账本 → 评估犯幸存者偏差。
_CURRENT: dict = {}


def _finalize_metrics(crashed: str | None = None) -> None:
    """正常收工 / 异常中断共用的指标落盘出口。"""
    m = _CURRENT.get("metrics")
    if not m or not getattr(m, "enabled", False):
        return
    usage = llm_mod.usage_snapshot()
    final = _CURRENT.get("final") or ("CRASH", "")
    m.set("iterations", _CURRENT.get("iterations", 0))
    m.set("wall_clock_sec", round(time.time() - _CURRENT.get("t_start", time.time()), 1))
    m.set("llm_calls", usage["calls"])
    m.set("prompt_tokens_total", usage["prompt_tokens"])
    m.set("completion_tokens_total", usage["completion_tokens"])
    m.set("llm_retries", usage.get("retries", 0))
    m.set("llm_errors", usage.get("errors", 0))
    m.set("crashed", 1 if crashed else 0)
    m.set("outcome_is_done", 1 if str(final[0]).startswith("DONE") else 0)
    m.set("max_iter_reached", 1 if final[0] == "MAX_ITER" else 0)
    m.set("trace_steps", getattr(_CURRENT.get("tracer"), "count", 0))
    # 上下文膨胀指标：空工作区起跑时首轮快照只有几十字符，算比值会得出 >1 的假信号，
    # 所以只在首轮是「真基线」时才计算（阈值 500 字符）。
    first_chars = m.values.get("first_round_snapshot_chars")
    last_chars = m.values.get("last_round_snapshot_chars")
    iters = _CURRENT.get("iterations", 0) or 0
    total_chars = m.values.get("prompt_chars_total", 0)
    if iters:
        m.set("avg_snapshot_chars", round(total_chars / iters, 1))
    if first_chars and last_chars and first_chars >= 500:
        m.set("context_shrink_ratio", round(last_chars / first_chars, 3))
    saved = m.close()
    if saved:
        where = f"data/metrics/{_CURRENT.get('instance')}.jsonl"
        tag = f"（崩溃：{crashed}）" if crashed else ""
        print(f"[metrics] 采集 {len(saved)} 项 → {where}{tag}")


def main():
    parser = argparse.ArgumentParser(description="Boss-Worker 协作原型")
    parser.add_argument("--task", required=True, help="任务描述")
    parser.add_argument("--workspace", default=None, help="工作区目录（默认 data/workspace_demo）")
    parser.add_argument("--mock", action="store_true", help="用确定性兜底替代真实 LLM")
    parser.add_argument("--max-iter", type=int, default=8, help="最大迭代次数")
    parser.add_argument("--verify", default=None, help="客观校验命令（在工作区内执行）")
    parser.add_argument("--verifier-mode", dest="verifier_mode",
                        choices=["none", "advisory", "authoritative"], default=None,
                        help="消融开关：none=verifier 只记录不参与判定（Boss 主观）／"
                             "advisory=结果只喂给 Boss 参考，Boss 可否决（关键对照组）／"
                             "authoritative=verifier 是终止条件的唯一权威（默认，用户创新点）")
    parser.add_argument("--verifier-advisory", action="store_true",
                        help="--verifier-mode advisory 的快捷写法（消融对照组②）")
    parser.add_argument("--boss-stubborn", action="store_true",
                        help="消融实验专用：mock Boss 固定为「第2轮就宣布 DONE，不看 verifier」，"
                             "让三组之间唯一变量是闸门权限")
    parser.add_argument("--provider", default=None,
                        help="切换模型供应商预设（glm / glm-flash / deepseek / deepseek-reasoner / "
                             "moonshot / qwen），见 config.json 的 providers")
    parser.add_argument("--api-key", default=None,
                        help="临时覆盖 api_key（也可设环境变量 BOSSWORKER_API_KEY，避免写进 config.json）")
    parser.add_argument("--skip-clarify", action="store_true", help="跳过需求澄清阶段，直接进入迭代")
    parser.add_argument("--trace", dest="trace", action="store_true", help="记录完整 prompt 到 logs/dialogue.md")
    parser.add_argument("--no-trace", dest="trace", action="store_false", help="不记录完整 prompt")
    parser.add_argument("--model", default=None, help="覆盖 config 里的 llm.model（如 glm-4-flash）")
    parser.add_argument("--temperature", type=float, default=None,
                        help="覆盖 llm.temperature。正式实验建议 0~0.2："
                             "温度越高同一任务重复跑的差异越大，'重复 N 次降方差'就白做了")
    parser.add_argument("--instance", type=int, default=None,
                        help="实例 id：给了就把过程 trace + 量化指标自动落进 data/process、data/metrics（协议层埋点，无需手记）")
    parser.set_defaults(trace=None)
    args = parser.parse_args()

    cfg = cfg_mod.load_config(os.path.join(RUN_DIR, "config.json"))
    # ---- 供应商切换：换模型做鲁棒性实验不该改代码 ----
    if args.provider:
        providers = cfg.get("providers", {})
        preset = providers.get(args.provider)
        if not preset:
            parser.error(f"未知 provider：{args.provider}（可选：{', '.join(providers) or '无'}）")
        cfg.setdefault("llm", {}).update(preset)
    if args.api_key:
        cfg.setdefault("llm", {})["api_key"] = args.api_key
    elif os.environ.get("BOSSWORKER_API_KEY"):
        cfg.setdefault("llm", {})["api_key"] = os.environ["BOSSWORKER_API_KEY"]
    if args.model:
        cfg.setdefault("llm", {})["model"] = args.model
    if args.temperature is not None:
        cfg.setdefault("llm", {})["temperature"] = args.temperature
    if args.boss_stubborn:
        cfg["boss_stubborn"] = True
    mock = args.mock or cfg.get("mock", False)
    max_iter = args.max_iter or cfg.get("max_iter", 8)
    verify_cmd = args.verify or cfg.get("verify_cmd")

    # ---- 消融开关（实验组①②③）----
    if args.verifier_advisory:
        verifier_mode = "advisory"
    else:
        verifier_mode = args.verifier_mode or cfg.get("verifier_mode", "authoritative")
    if verify_cmd is None and verifier_mode != "none":
        # 没传 --verify 就谈不上闸门，客观起见降级为 none 并说清楚
        print("[warn] 未配置 --verify，verifier-mode 自动降级为 none")
        verifier_mode = "none"
    trace = args.trace if args.trace is not None else (not mock)  # 真实模式默认记录
    skip_clarify = args.skip_clarify or cfg.get("skip_clarify", False)
    workspace = os.path.abspath(
        args.workspace or os.path.join(ROOT, "data", "workspace_demo")
    )
    os.makedirs(workspace, exist_ok=True)
    log_path = os.path.join(ROOT, "logs", "run.log")
    dialogue_path = os.path.join(ROOT, "logs", "dialogue.md")

    print(f"[orchestrator] task     : {args.task}")
    print(f"[orchestrator] workspace : {workspace}")
    print(f"[orchestrator] mock={mock} max_iter={max_iter} verify={verify_cmd} trace={trace}")
    print(f"[orchestrator] 模型={cfg.get('llm', {}).get('model')} "
          f"@ {cfg.get('llm', {}).get('base_url')} | verifier_mode={verifier_mode}")

    # ---- 协议层自动 trace：给 --instance 就自动埋点，不需要人记得去记 ----
    tracer = Tracer(instance_id=args.instance)
    if tracer.enabled:
        print(f"[tracer] 自动埋点已开启 → data/process/{args.instance}.jsonl")
    else:
        print("[tracer] 未开启（需要 --instance <id>）")

    # ---- 指标层：给 --instance 就自动采量化指标，供未来做架构评估 ----
    metrics = Metrics(instance_id=args.instance)
    t_start = time.time()
    llm_mod.reset_usage()
    # 登记到模块级，供崩溃兜底路径收尾（失败样本也必须进账本，否则评估有幸存者偏差）
    _CURRENT.update(metrics=metrics, tracer=tracer, t_start=t_start,
                    instance=args.instance, iterations=0, final=None)

    # ---- trace: 写入初始 system prompts ----
    if trace:
        os.makedirs(os.path.dirname(dialogue_path), exist_ok=True)
        with open(dialogue_path, "w", encoding="utf-8") as f:
            f.write("# Boss-Worker 协作过程追踪（完整 Prompt 记录）\n\n")
            f.write("> 本文件记录双 agent 协作的每一轮**完整提示词**（system + user + reply），\n")
            f.write("> 让你看清 WORKER 怎么执行、BOSS 怎么审查下令。\n\n")
            f.write("## 初始 System Prompts\n\n")
            f.write("### WORKER_SYS（执行者角色设定）\n```\n" + WORKER_SYS + "\n```\n\n")
            f.write("### BOSS_SYS（指挥/评审角色设定）\n```\n" + BOSS_SYS + "\n```\n\n")
            f.write("### CLARIFY_SYS（需求澄清器角色设定）\n```\n" + CLARIFY_SYS + "\n```\n")
        print(f"[trace] 已写入初始 system prompts -> {dialogue_path}")

    # ---- CLARIFY STAGE：循环开始前让 Boss/Clarifier 追问澄清 ----
    task = args.task
    if not skip_clarify:
        print("\n===== CLARIFY STAGE =====")
        for cround in range(1, 3):
            cverdict, creason, cquestions, craw, cuser = clarify_run(
                task, cfg, mock=mock, iteration=cround
            )
            print(f"[clarify] round={cround} verdict={cverdict}")
            print(f"[clarify] reason: {creason}")
            if trace:
                with open(dialogue_path, "a", encoding="utf-8") as f:
                    f.write(f"\n---\n\n## CLARIFY ROUND {cround}\n\n")
                    f.write(f"**User Prompt:**\n```\n{cuser}\n```\n")
                    f.write(f"**Clarifier Reply:**\n```\n{craw}\n```\n")
                    f.write(                    f"**Parsed Verdict:** `{cverdict}`\n")
            tracer.clarify(cround, cverdict, creason)
            metrics.inc("clarify_rounds")
            if cverdict == "PROCEED":
                break
            if cquestions:
                print(f"\n[clarify] 需要澄清的问题：\n{cquestions}")
                answers = read_user_input(
                    "> 请回答（多个问题分行写，空行结束；直接空行表示跳过）：\n"
                    if cround == 1 else "> 补充回答（空行结束）：\n"
                )
                if not answers and not sys.stdin.isatty():
                    print("[clarify] 未检测到输入，结束澄清阶段")
                    break
                task += (
                    f"\n\n[CLARIFICATION ROUND {cround}]\n"
                    f"Questions:\n{cquestions}\n"
                    f"Answers:\n{answers if answers.strip() else '(skipped by user)'}"
                )
        else:
            print("[clarify] 未获得 PROCEED，按现有信息继续")

    # RAG 检索在澄清定稿后做一次，供 Worker 每轮复用（不逐轮重复拼接，避免上下文膨胀）
    rag_block = build_rag_context(task, top_k=3)

    boss_next = ""
    grants = set()
    final = None
    iterations_done = 0
    all_written = set()          # 去重后的交付文件集合
    last_written = None          # 上一轮改动的文件集合 → 本轮增量快照的依据
    for i in range(1, max_iter + 1):
        iterations_done = i
        _CURRENT["iterations"] = i
        print(f"\n===== ITERATION {i} =====")
        # 第 1 轮全量建基线，之后只喂上轮改动过的文件（治上下文膨胀）
        snapshot = snapshot_text(workspace, changed=last_written)
        metrics.inc("prompt_chars_total", len(snapshot))
        if i == 1:
            metrics.set("first_round_snapshot_chars", len(snapshot))
        metrics.set("last_round_snapshot_chars", len(snapshot))
        print(f"[ctx] worker 快照 {len(snapshot)} 字符（{'全量基线' if i == 1 else '增量'}）")
        # 把 Top-3 带出处片段拼进 Worker 任务上下文（Boss 评审基线保持不变）
        worker_task = task + rag_block
        files, wmsg, actions, wraw, wuser = worker_run(
            worker_task, snapshot, boss_next, cfg, mock=mock, iteration=i, grants=grants
        )
        written = apply_files(workspace, files)
        print(f"[worker] wrote {len(written)} file(s): {written}")
        print(f"[worker] msg: {wmsg}")
        if actions:
            print(f"[worker] requested actions: {actions}")

        tracer.worker(i, written, actions)

        all_written.update(written)
        action_results = run_actions(actions, grants, workspace)
        metrics.inc("actions_total", len(action_results))
        for action, result in action_results.items():
            status = "OK" if result["returncode"] == 0 else "FAIL"
            print(f"[action] {action} -> {status} rc={result['returncode']}")
            tracer.action(action, result["returncode"], result["output"])
            if result["returncode"] != 0:
                metrics.inc("actions_failed")

        vresult = verify_run(verify_cmd, workspace) if verify_cmd else None
        if vresult:
            tag = {"none": "（只记录，不参与判定）", "advisory": "（仅供参考）",
                   "authoritative": "（权威闸门）"}[verifier_mode]
            print(f"[verifier] passed={vresult['passed']} rc={vresult['returncode']} {tag}")
            metrics.inc("verifier_runs")
            if not vresult["passed"]:
                metrics.inc("verifier_fail")
        tracer.verifier(verify_cmd or "(未配置)", vresult)

        snapshot2 = snapshot_text(workspace, changed=set(written))
        last_written = set(written)
        metrics.inc("prompt_chars_total", len(snapshot2))
        print(f"[ctx] boss 快照 {len(snapshot2)} 字符（增量：本轮改动 {len(written)} 个文件）")
        verdict, review, nxt, new_grants, braw, buser = boss_run(
            task,
            wmsg,
            snapshot2,
            # none 模式下 Boss 根本看不到 verifier 结果（真·无闸门基线）
            vresult if verifier_mode != "none" else None,
            cfg,
            mock=mock,
            iteration=i,
            grants=grants,
            action_results=action_results,
        )
        if new_grants:
            grants.update(new_grants)
            print(f"[boss] grants updated: {sorted(grants)}")
            tracer.grant(sorted(grants))
        print(f"[boss] verdict={verdict}")
        print(f"[boss] review: {review[:240]}")
        tracer.boss(i, verdict, review)

        log_iteration(
            i,
            {
                "iter": i,
                "written": written,
                "actions": actions,
                "action_results": action_results,
                "grants": sorted(grants),
                "worker_msg": wmsg,
                "verdict": verdict,
                "boss_review": review,
                "verifier_passed": (vresult["passed"] if vresult else None),
            },
            log_path,
        )

        if trace:
            with open(dialogue_path, "a", encoding="utf-8") as f:
                f.write(f"\n---\n\n## ITERATION {i}\n\n")
                f.write(f"### WORKER（迭代 {i}）\n")
                f.write(f"**User Prompt:**\n```\n{wuser}\n```\n")
                f.write(f"**Worker Reply:**\n```\n{wraw}\n```\n")
                if actions:
                    f.write(f"**Requested Actions:** `{actions}`\n")
                    f.write(f"**Action Results:**\n```\n{action_results}\n```\n")
                f.write(f"\n### BOSS（迭代 {i}）\n")
                f.write(f"**User Prompt:**\n```\n{buser}\n```\n")
                f.write(f"**Verdict:** `{verdict}`\n")
                if new_grants:
                    f.write(f"**New Grants:** `{sorted(new_grants)}`\n\n")
                f.write(f"**Boss Reply:**\n```\n{braw}\n```\n")

        if verdict == "DONE":
            # ① none：闸门不介入，Boss 说了算（verifier 只记录，用来算 false_accept）
            if verifier_mode == "none" or vresult is None or vresult["passed"]:
                final = ("DONE", review)
                print("\n[stop] BOSS declared DONE. Stopping.")
                if vresult is not None and not vresult["passed"]:
                    # 判"完成"但客观校验其实没过 = 错误接受（false accept）
                    metrics.set("false_accept_auto", 1)
                    tracer.gate_override("none 模式：verifier 失败但按 Boss 主观收工")
                    print("[gate] ⚠ verifier 失败但仍按 Boss 主观收工（none 模式）")
                break
            # ② advisory：verifier 只作参考，Boss 可否决 → 记录"否决"次数，这就是对照组的关键数
            if verifier_mode == "advisory":
                final = ("DONE (advisory override)", review)
                metrics.inc("advisory_overrides")
                metrics.set("false_accept_auto", 1)
                tracer.gate_override("advisory 模式：Boss 否决了失败的 verifier")
                print("[gate] ⚠ Boss 否决了失败的 verifier（advisory 模式，Boss 说了算）")
                break
            # ③ authoritative：客观 verifier 是终止条件的唯一权威（用户创新点）
            print("[gate] Boss said DONE but VERIFIER FAILED -> override to CONTINUE")
            tracer.gate_override()
            metrics.inc("gate_interceptions")
            boss_next = "Verifier failed:\n" + vresult["output"][:600]
            continue
        # 客观 verifier 通过 -> 即使 BOSS 仍 CONTINUE 也强制收工（客观闸门终结无限挑刺）
        # 仅 authoritative 模式成立：advisory/none 下 Boss 有最终解释权，不能反向强停
        if verifier_mode == "authoritative" and vresult is not None and vresult["passed"]:
            final = ("DONE (verifier passed)", review)
            print("\n[stop] Verifier PASSED -> 客观闸门判定完成（BOSS 仍 CONTINUE 也停）。Stopping.")
            tracer.gate_force_stop()
            metrics.inc("gate_force_stops")
            break
        boss_next = nxt
    else:
        final = ("MAX_ITER", "Reached max iterations without DONE.")

    tracer.finish(final[0], iterations_done)

    # ---- 汇总指标并落盘（观测失败不反噬：Metrics 内部吞异常）----
    metrics.set("verifier_configured", 1 if verify_cmd else 0)
    metrics.set("verifier_mode", verifier_mode)
    metrics.set("files_delivered", len(all_written))
    _CURRENT["final"] = final
    _finalize_metrics()

    print(f"\n===== RESULT: {final[0]} =====")
    print(final[1][:400])
    print(f"Workspace: {workspace}")

    if trace:
        with open(dialogue_path, "a", encoding="utf-8") as f:
            f.write(f"\n---\n\n## FINAL RESULT\n\n**{final[0]}**\n\n{final[1]}\n")
        print(f"[trace] 完整对话已写入 -> {dialogue_path}")

    with open(os.path.join(workspace, "AGENT_REPORT.md"), "w", encoding="utf-8") as f:
        f.write(f"# Boss-Worker Run Report\n\nResult: **{final[0]}**\n\n{final[1]}\n")


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        _finalize_metrics()          # p.error 之类的正常退出
        raise
    except KeyboardInterrupt:
        _finalize_metrics("KeyboardInterrupt")
        print("\n[orchestrator] 被用户中断")
        sys.exit(130)
    except BaseException as e:       # 崩了也要把已采到的指标留下
        _finalize_metrics(f"{type(e).__name__}: {e}")
        raise
