"""CLARIFIER agent：循环开始前判断任务是否足够清晰，必要时向用户追问澄清。"""
from llm import llm_chat
from prompts import CLARIFY_SYS
from protocol import format_clarify_output, parse_clarify_output


def mock_clarify(task, iteration):
    """无 LLM 时的确定性兜底：简单规则演示追问机制。"""
    tl = task.lower()
    if "greet" in tl or "hello" in tl:
        return format_clarify_output(
            "PROCEED",
            "Task is clear: implement a greeting function and a test.",
            "",
        )
    if iteration >= 2:
        return format_clarify_output(
            "PROCEED",
            "Assuming reasonable defaults after clarification round.",
            "",
        )
    return format_clarify_output(
        "CLARIFY",
        "Task is too vague to implement directly.",
        "1. 这个任务要解决什么核心问题？\n"
        "2. 完成后用什么标准/测试来验收？\n"
        "3. 有没有必须遵守的技术栈或输出格式约束？",
    )


def run(task, cfg, mock=False, iteration=1):
    user = f"TASK:\n{task}\n\nReview the task. Is it clear enough to hand to a worker agent? Respond in the protocol."
    # 同 worker.py：mock 也要经过 llm_chat，避免统计盲区
    if mock:
        reply = llm_chat(CLARIFY_SYS, user, cfg, mock=True,
                         mock_reply=mock_clarify(task, iteration))
    else:
        reply = llm_chat(CLARIFY_SYS, user, cfg, mock=False)
    verdict, reason, questions = parse_clarify_output(reply)
    return verdict, reason, questions, reply, user
