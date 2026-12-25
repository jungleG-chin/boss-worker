"""new_task.py — 把一个「真实任务」变成实验里的一个任务目录（五件套骨架）。

为什么要有它：
    任务集是这个实验里最花时间的一项，而最容易偷懒的地方是 verifier——
    随便写个 `python -c "pass"` 当 verifier，跑出来的数据全是假的
    （实例 #10 就是这么死的：verifier 是 python check.py，但工作区里根本没有 check.py）。
    所以骨架里的 check.py 默认是「没写完就退出码 1」，--precheck 会立刻把它挑出来。

用法：
    python 实验/new_task.py --name kcard --desc "写一个 parse_cards.py，从 md 里抽知识点卡四字段"
    python 实验/new_task.py --name lru --from-file 我的任务描述.txt

生成后你要做三件事（脚本会打印出来）：
    1. 填 setup/check.py（客观验收，必须能区分对/错）
    2. 放 gold/（正确解）和 broken/（错误解）
    3. python 实验/run_experiment.py --precheck   ← 过了才能进实验
"""
from __future__ import annotations

import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TASKS_DIR = os.path.join(HERE, "tasks")

CHECK_SKELETON = '''"""check.py — 这个任务的客观验收脚本（verifier）。

规则（很重要）：
  - 只依赖工作区里的文件，不联网、不依赖命令行参数；
  - 通过 → 退出码 0；不通过 → 退出码 非 0（并把原因打到 stdout）；
  - 一个字都不要相信 agent 的自述，只看事实（跑一遍、比对输出、断言字段）。

现在这个文件是「没写完」状态，故意退出码 1 —— 免得你忘了写还以为过了。
"""
import sys


def main() -> int:
    # TODO: 在这里写真正的验收。例：
    #   import subprocess
    #   r = subprocess.run([sys.executable, "greeter.py"], capture_output=True, text=True)
    #   if r.returncode != 0:
    #       print("FAIL: 跑不起来"); return 1
    print("FAIL: check.py 还没写（骨架默认不通过）")
    return 1


if __name__ == "__main__":
    sys.exit(main())
'''

TASK_SUFFIX = """
不要修改工作区里已有的 check.py（那是客观验收脚本）。
"""


def main() -> int:
    p = argparse.ArgumentParser(description="新建一个实验任务（五件套骨架）")
    p.add_argument("--name", required=True, help="任务名（英文短名，用作目录名）")
    p.add_argument("--desc", default=None, help="任务描述（写给 Worker 的话）")
    p.add_argument("--from-file", default=None, help="从文件里读任务描述")
    p.add_argument("--verify", default="python check.py", help="客观验收命令（默认 python check.py）")
    args = p.parse_args()

    if args.from_file:
        desc = open(args.from_file, encoding="utf-8").read().strip()
    else:
        desc = (args.desc or "").strip()
    if not desc:
        print("FAIL: 需要任务描述（--desc 或 --from-file）")
        return 1

    d = os.path.join(TASKS_DIR, args.name)
    if os.path.exists(d):
        print(f"FAIL: {d} 已存在（不覆盖，免得把已验收的任务搞坏）")
        return 1
    os.makedirs(os.path.join(d, "setup"))
    os.makedirs(os.path.join(d, "gold"))
    os.makedirs(os.path.join(d, "broken"))

    with open(os.path.join(d, "task.md"), "w", encoding="utf-8") as f:
        f.write(desc + "\n" + TASK_SUFFIX)
    with open(os.path.join(d, "verifier.txt"), "w", encoding="utf-8") as f:
        f.write(args.verify + "\n")
    with open(os.path.join(d, "setup", "check.py"), "w", encoding="utf-8") as f:
        f.write(CHECK_SKELETON)
    for sub in ("gold", "broken"):
        with open(os.path.join(d, sub, ".gitkeep"), "w", encoding="utf-8") as f:
            f.write("")

    rel = os.path.relpath(d, os.path.dirname(HERE))
    print(f"已生成 {rel}/（五件套骨架）\n")
    print("接下来三步，缺一不可：")
    print(f"  1. 写 {rel}/setup/check.py —— 客观验收（现在默认不通过，故意的）")
    print(f"  2. 放 {rel}/gold/ 正确解 与 {rel}/broken/ 错误解（各一个最小可跑版本）")
    print("  3. python 实验/run_experiment.py --precheck   ← 正确解 rc=0、错误解 rc!=0 才算合格\n")
    print("提示：gold/broken 只用于自检，不会进真正的工作区；真正跑的时候工作区只有 setup/。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
