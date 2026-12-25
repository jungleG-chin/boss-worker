"""VERIFIER：运行一个 shell 命令作为客观校验（如 pytest / 编译 / 自定义检查）。

返回 dict: {passed: bool, returncode: int, output: str} 或 None（未配置命令）。
这是 Boss-Worker 循环的"客观真相"闸门——Boss 说 DONE 也必须过这关才真停。
"""
import subprocess


def run(cmd, workspace):
    if not cmd:
        return None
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
        passed = r.returncode == 0
        output = (r.stdout + r.stderr)[-2000:]
        return {"passed": passed, "returncode": r.returncode, "output": output}
    except Exception as e:  # noqa: BLE001
        return {"passed": False, "returncode": -1, "output": str(e)}
