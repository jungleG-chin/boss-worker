"""BOSS agent：审查 worker 交付物 + 可选 verifier 结果 + 动作结果，决定 CONTINUE/DONE 并授予权限。"""
from llm import llm_chat
from prompts import BOSS_SYS
from protocol import format_boss_output, parse_boss_output


def mock_boss(task, worker_message, verify_result, iteration, grants=None, stubborn=False):
    """无 LLM 时的确定性兜底，用 verifier 当客观门控；演示权限授予。

    stubborn=True → 「顽固 Boss」：不管 verifier 说什么，迭代到 2 轮就宣布完成。
    这是消融实验专用开关：把 Boss 行为**固定住**，三组之间唯一的变量就是闸门权限，
    否则「Boss 主观会变」这个混杂因素会让三组没法比。
    """
    new_grants = []
    if "greet" in task.lower() and (not grants or "RUN_SHELL" not in grants):
        new_grants.append("RUN_SHELL")
    if stubborn:
        if iteration >= 2:
            return format_boss_output(
                "DONE", "Looks complete after iteration.", "", grants=new_grants or None
            )
        return format_boss_output(
            "CONTINUE",
            "Initial draft, needs refinement.",
            "Improve and finalize the implementation.",
            grants=new_grants or None,
        )
    if verify_result is not None:
        if verify_result["passed"]:
            return format_boss_output(
                "DONE", "Verifier passed. Task complete.", "", grants=new_grants or None
            )
        return format_boss_output(
            "CONTINUE",
            "Verifier failed.",
            "Fix:\n" + verify_result["output"][:500],
            grants=new_grants or None,
        )
    if iteration >= 2:
        return format_boss_output(
            "DONE", "Looks complete after iteration.", "", grants=new_grants or None
        )
    return format_boss_output(
        "CONTINUE",
        "Initial draft, needs refinement.",
        "Improve and finalize the implementation.",
        grants=new_grants or None,
    )


def run(
    task,
    worker_message,
    snapshot,
    verify_result,
    cfg,
    mock=False,
    iteration=1,
    grants=None,
    action_results=None,
):
    user = (
        f"TASK:\n{task}\n\nWORKER MESSAGE:\n{worker_message}\n\n"
        f"CURRENT WORKSPACE STATE:\n{snapshot}\n"
    )
    if grants:
        user += f"\nCURRENTLY GRANTED PERMISSIONS: {', '.join(sorted(grants))}\n"
    if action_results:
        user += "\nWORKER ACTION RESULTS:\n"
        for action, result in action_results.items():
            user += f"- {action}: rc={result['returncode']}, output={result['output'][:400]}\n"
    if verify_result is not None:
        user += (
            f"\nAUTOMATED VERIFIER RESULT: passed={verify_result['passed']} "
            f"rc={verify_result['returncode']}\n{verify_result['output'][:1500]}\n"
        )
    user += "\nReview and respond in the protocol."
    # 同 worker.py：mock 也要经过 llm_chat，否则统计出现盲区
    if mock:
        reply = llm_chat(BOSS_SYS, user, cfg, mock=True,
                         mock_reply=mock_boss(task, worker_message, verify_result,
                                              iteration, grants=grants,
                                              stubborn=bool(cfg.get("boss_stubborn"))))
    else:
        reply = llm_chat(BOSS_SYS, user, cfg, mock=False)
    verdict, review, nxt, new_grants = parse_boss_output(reply)
    return verdict, review, nxt, new_grants, reply, user
