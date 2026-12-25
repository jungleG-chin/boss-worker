"""parse_cards.py — 错误解，仅供 verifier 自检（两个典型 bug：中英文冒号没兼顾 + 漏字段）。"""
import json
import os

# BUG 1: 只认英文冒号，中文全角冒号解析不出来
# BUG 2: 没有 thinking 字段（要求四字段齐全）
# BUG 3: 缺失字段不填空字符串，而是直接不写这个键


def main() -> None:
    here = os.path.dirname(os.path.abspath(__file__))
    cards = []
    cur = None
    for line in open(os.path.join(here, "cards.md"), encoding="utf-8"):
        if line.startswith("## "):
            cur = {}
            cards.append(cur)
            continue
        if cur is None or ":" not in line:
            continue
        k, v = line.lstrip("- ").split(":", 1)
        cur[k.strip()] = v.strip()
    with open(os.path.join(here, "cards.json"), "w", encoding="utf-8") as f:
        json.dump(cards, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
