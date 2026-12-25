"""待办清单的客观校验：在 workspace 内实际跑一遍四个子命令，全过即 PASSED。
此脚本放在 scripts/（不在 workspace 内），WORKER 的快照看不到它，不会干扰它。
verifier 会把 cwd 设为 workspace，故这里用 os.getcwd() 定位 todo.py 与 tasks.json。
"""
import os
import subprocess
import sys

ws = os.getcwd()
todo = os.path.join(ws, "todo.py")
if not os.path.exists(todo):
    print("FAIL: todo.py 不存在")
    sys.exit(1)

tasks = os.path.join(ws, "tasks.json")
if os.path.exists(tasks):
    os.remove(tasks)


def run(args):
    # 强制子进程以 UTF-8 输出，避免中文 Windows 下 GBK stdout 让校验脚本解码崩溃
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
    return subprocess.run(
        [sys.executable, todo] + args,
        cwd=ws,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        timeout=30,
    )


try:
    # add x2
    for t in ["买菜", "写代码"]:
        r = run(["add", t])
        if r.returncode != 0:
            print("FAIL add", repr(t), r.stderr[-500:])
            sys.exit(1)
    # list
    r = run(["list"])
    if r.returncode != 0 or "买菜" not in r.stdout:
        print("FAIL list", r.stdout[-500:])
        sys.exit(1)
    # done 1
    r = run(["done", "1"])
    if r.returncode != 0:
        print("FAIL done", r.stderr[-500:])
        sys.exit(1)
    r = run(["list"])
    if "买菜" not in r.stdout:
        print("FAIL list-after-done", r.stdout[-500:])
        sys.exit(1)
    # remove 2
    r = run(["remove", "2"])
    if r.returncode != 0:
        print("FAIL remove", r.stderr[-500:])
        sys.exit(1)
    # 非法 id 应被友好处理（不崩溃、给出提示即可；rc 可为 0，因为任务只要求"友好提示"）
    r = run(["done", "999"])
    out = r.stdout + r.stderr
    if r.returncode != 0 and not any(
        k in out for k in ["错误", "无效", "编号", "不存在", "范围", "失败"]
    ):
        print("FAIL: 非法 id 导致崩溃且无提示", out[-300:])
        sys.exit(1)
    print("PASS: 四子命令可用 + 非法 id 被友好处理")
    sys.exit(0)
finally:
    if os.path.exists(tasks):
        os.remove(tasks)
