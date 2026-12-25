"""parse_cards.py — 把 cards.md 解析成 cards.json（正确解，仅供 verifier 自检）。"""
import json
import os
import re

KEYS = ["missing", "keyAnswer", "thinking", "images"]


def parse(md: str) -> list[dict]:
    cards = []
    cur = None
    for line in md.splitlines():
        if line.startswith("## "):
            cur = {k: "" for k in KEYS}
            cards.append(cur)
            continue
        if cur is None:
            continue
        m = re.match(r"\s*[-*]\s*([A-Za-z]+)\s*[:：]\s*(.*)$", line)
        if m and m.group(1) in KEYS:
            cur[m.group(1)] = m.group(2).strip()
    return cards


def main() -> None:
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "cards.md"), encoding="utf-8") as f:
        cards = parse(f.read())
    with open(os.path.join(here, "cards.json"), "w", encoding="utf-8") as f:
        json.dump(cards, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
