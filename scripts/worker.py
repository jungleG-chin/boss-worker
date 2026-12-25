"""WORKER agent：根据 task + 工作区快照 + boss 指令 + 已授权权限，产出文件/动作/说明。"""
from llm import llm_chat
from prompts import WORKER_SYS
from protocol import format_worker_output, parse_worker_output


def mock_worker(task, snapshot, boss_next, iteration, grants=None):
    """无 LLM 时的确定性兜底：能跑通循环、演示机制。"""
    files = {}
    actions = []
    tl = task.lower()
    if "greet" in tl:
        files["greeter.py"] = (
            'def greet(name):\n    """Return a friendly greeting."""\n'
            '    return f"Hello, {name}!"\n'
        )
        files["test_greeter.py"] = (
            "def test_greet():\n"
            "    from greeter import greet\n"
            '    assert greet("World") == "Hello, World!"\n'
        )
        msg = "Created greeter module + pytest test (iteration %d)." % iteration
        if grants and "RUN_SHELL" in grants:
            actions.append("RUN: pytest -q")
    else:
        files["main.py"] = (
            f"# Task: {task}\n# Iteration {iteration}\n\ndef main():\n    pass\n"
        )
        msg = f"Drafted main.py (iteration {iteration})."
    if boss_next and iteration > 1:
        for p in files:
            files[p] += f"\n# Boss feedback applied: {boss_next[:80]}\n"
        msg += " Applied boss feedback."
    return format_worker_output(files, msg, actions)


def run(task, snapshot, boss_next, cfg, mock=False, iteration=1, grants=None):
    user = f"TASK:\n{task}\n\nCURRENT WORKSPACE STATE:\n{snapshot}\n"
    if grants:
        user += f"\nCURRENTLY GRANTED PERMISSIONS: {', '.join(sorted(grants))}\n"
    else:
        user += "\nCURRENTLY GRANTED PERMISSIONS: (none)\n"
    if boss_next:
        user += f"\nBOSS NEXT INSTRUCTIONS (apply these):\n{boss_next}\n"
    user += "\nNow produce your worker output in the protocol."
    # mock 也走 llm_chat：否则调用次数/token 的统计会出现观测盲区
    # （mock 直接调 mock_worker 的话，llm_calls 永远是 0，效率指标全假）
    if mock:
        reply = llm_chat(WORKER_SYS, user, cfg, mock=True,
                         mock_reply=mock_worker(task, snapshot, boss_next, iteration, grants=grants))
    else:
        reply = llm_chat(WORKER_SYS, user, cfg, mock=False)
    files, message, actions = parse_worker_output(reply)
    return files, message, actions, reply, user
