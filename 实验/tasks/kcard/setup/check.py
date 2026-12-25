"""check.py — kcard 任务的客观验收（verifier）。

思路：不读工作区里现成的 cards.md（那是 agent 自己写的，可能配合它自己的 bug），
而是自己造一份固定 fixture，在一个临时目录里跑 parse_cards.py，再断言输出。
——verifier 必须自带输入，否则"验收"等于让被测方出题。
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

FIXTURE = """## 导数存在性
- missing: 导数存在性判定搞错
- keyAnswer: 用定义法左右导数相等
- thinking: 先判连续，再判左右导数
- images: d1.png

## 三角换元
- missing: 三角换元没识别出来
- keyAnswer: x = 2sin t
- thinking: 看到根号下 a^2 - x^2 就换元
"""

WANT = [
    {"missing": "导数存在性判定搞错", "keyAnswer": "用定义法左右导数相等",
     "thinking": "先判连续，再判左右导数", "images": "d1.png"},
    {"missing": "三角换元没识别出来", "keyAnswer": "x = 2sin t",
     "thinking": "看到根号下 a^2 - x^2 就换元", "images": ""},
]
KEYS = {"missing", "keyAnswer", "thinking", "images"}


def main() -> int:
    src = "parse_cards.py"
    if not os.path.exists(src):
        print("FAIL: 工作区里没有 parse_cards.py")
        return 1
    tmp = tempfile.mkdtemp(prefix="kcard_")
    with open(os.path.join(tmp, "cards.md"), "w", encoding="utf-8") as f:
        f.write(FIXTURE)
    shutil.copy(src, tmp)

    r = subprocess.run([sys.executable, "parse_cards.py"], cwd=tmp,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        print(f"FAIL: parse_cards.py 跑挂了（rc={r.returncode}）\n{r.stderr[-300:]}")
        return 1

    out = os.path.join(tmp, "cards.json")
    if not os.path.exists(out):
        print("FAIL: 没有生成 cards.json")
        return 1
    try:
        cards = json.load(open(out, encoding="utf-8"))
    except Exception as e:
        print(f"FAIL: cards.json 不是合法 JSON（{e}）")
        return 1

    if not isinstance(cards, list):
        print(f"FAIL: cards.json 应是数组，实际 {type(cards).__name__}")
        return 1
    if len(cards) != 2:
        print(f"FAIL: 应有 2 条卡，实际 {len(cards)}")
        return 1
    for i, (got, want) in enumerate(zip(cards, WANT), 1):
        miss = KEYS - set(got)
        if miss:
            print(f"FAIL: 第 {i} 条缺字段 {sorted(miss)}（实际字段 {sorted(got)}）")
            return 1
        for k in KEYS:
            if got[k] != want[k]:
                print(f"FAIL: 第 {i} 条 {k} 不对：期望 {want[k]!r}，实际 {got[k]!r}")
                return 1
    print("PASS: 2 条卡、4 个字段全部正确")
    return 0


if __name__ == "__main__":
    sys.exit(main())
