"""
verify_context.py — 客观校验「增量快照治上下文膨胀」是否真的生效。

校验思路（不靠肉眼，靠可度量的断言）：
  造一个有 6 个文件、每个约 1500 字符的工作区，然后比三种快照：
    A 全量（v1 行为）      B 只改 1 个文件的增量      C 一个都没改的增量
  断言：
    1. B 显著小于 A（< 60%），证明省下了 token
    2. B 里改动文件的完整内容仍在（含其独有标记）→ 该看的细节没被省掉
    3. B 里未改动文件的路径仍在清单里 → Boss 仍知道工作区有什么
    4. B 里未改动文件的正文标记不出现 → 确实没展开，不是假压缩
    5. C 更小，且不含任何文件正文
    6. 向后兼容：changed=None 与 full=True 等价，且和 A 一样全
    7. 空工作区 / 超大文件截断 不崩、行为正确

退出码：全过 exit 0，任一失败 exit 1。
"""
import os
import shutil
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from workspace import snapshot_text  # noqa: E402

NAMES = ["alpha.py", "bravo.py", "charlie.py", "delta.py", "echo.py", "foxtrot.py"]


def fail(msg):
    print(f"FAIL: {msg}")
    sys.exit(1)


def build_ws():
    d = tempfile.mkdtemp(prefix="ctx_test_")
    ws = os.path.join(d, "ws")
    os.makedirs(ws)
    for i, name in enumerate(NAMES):
        marker = f"MARKER_{name.split('.')[0].upper()}"
        body = f"# {marker}\n" + (f"# padding line {'x' * 60}\n" * 24)
        with open(os.path.join(ws, name), "w", encoding="utf-8") as f:
            f.write(body)
    return d, ws


def main():
    d, ws = build_ws()
    try:
        full = snapshot_text(ws)
        inc_one = snapshot_text(ws, changed={"alpha.py"})
        inc_none = snapshot_text(ws, changed=set())

        print(f"全量快照   : {len(full)} 字符")
        print(f"增量(改1个): {len(inc_one)} 字符  → {len(inc_one) / len(full):.1%} of 全量")
        print(f"增量(改0个): {len(inc_none)} 字符  → {len(inc_none) / len(full):.1%} of 全量")

        # 1. 省下了 token
        if len(inc_one) >= len(full) * 0.6:
            fail(f"增量快照没省下空间：{len(inc_one)} vs 全量 {len(full)}")

        # 2. 改动文件仍是完整内容
        if "MARKER_ALPHA" not in inc_one:
            fail("改动文件 alpha.py 的完整内容丢了")

        # 3. 未改动文件仍在清单里（路径可见）
        for n in NAMES:
            if n not in inc_one:
                fail(f"未改动文件 {n} 未出现在清单里，Boss 会以为文件消失了")

        # 4. 未改动文件正文没被展开（真压缩，不是假压缩）
        for n in NAMES[1:]:
            marker = f"MARKER_{n.split('.')[0].upper()}"
            if marker in inc_one:
                fail(f"未改动文件 {n} 的正文仍在快照里展开，等于没压缩")

        # 5. 一个都没改时更小，且不含正文
        if len(inc_none) >= len(inc_one):
            fail("改 0 个文件的快照应比改 1 个的更小")
        for n in NAMES:
            if f"MARKER_{n.split('.')[0].upper()}" in inc_none:
                fail(f"改 0 个文件时 {n} 的正文不应出现")

        # 6. 向后兼容：不传 changed / full=True 仍是全量
        a = snapshot_text(ws)
        b = snapshot_text(ws, full=True)
        c = snapshot_text(ws, changed=None)
        if not (a == b == c):
            fail("向后兼容失败：changed=None 与 full=True 应与全量一致")
        for n in NAMES:
            if f"MARKER_{n.split('.')[0].upper()}" not in a:
                fail(f"全量快照漏了 {n}")

        # 7. 空工作区不崩
        empty = os.path.join(d, "empty")
        os.makedirs(empty)
        if "本轮无改动文件" not in snapshot_text(empty):
            fail("空工作区快照行为异常")

        # 8. 超大文件仍被截断（防单文件吃掉全部上下文）
        big = os.path.join(d, "big")
        os.makedirs(big)
        with open(os.path.join(big, "huge.py"), "w", encoding="utf-8") as f:
            f.write("y" * 20000)
        s = snapshot_text(big, max_chars=1000)
        if "[truncated]" not in s or len(s) > 1500:
            fail(f"超大文件未被截断：{len(s)} 字符")
    finally:
        shutil.rmtree(d, ignore_errors=True)

    print("\nPASS: 增量快照生效——省下 token 的同时保住改动文件全文与完整文件清单")
    sys.exit(0)


if __name__ == "__main__":
    main()
