"""真实模型 A/B 对照：裸模型单轮 vs boss-worker 编排架构（同模型、同语料、同客观判据）。

A 组：把整份 中文速览.md（28,727 字符）塞进同一个 DeepSeek 模型，单轮直出 answer.md，
      之后只用 check.py 事后判分，不回退。代表「大模型自己读资料、自己做 RAG、自己答」。
B 组：boss-worker 架构（CLARIFY → BM25 Top-3 带出处注入 → WORKER → 外部客观 verifier
      闸门 → 失败打回重做 → BOSS DONE），同样用 check.py 作为唯一完成判据。

运行（需真实 API Key，环境变量 BOSSWORKER_API_KEY）：
    BOSSWORKER_API_KEY=%DEEPSEEK_API_KEY% python 实验/真实模型_AB对照.py
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from llm import llm_chat, reset_usage, usage_snapshot  # noqa: E402
from rag import SOURCE, retrieve  # noqa: E402

TASKS = [
    "为什么多 Agent 系统不能让模型自己判定任务完成，而必须引入外部客观验证器？",
    "结合语料说明：过程监督 verifier 与结果监督有何区别，对多 Agent 编排有什么工程启发？",
    "「用 LLM 当裁判」为什么不靠谱？结合语料给出可落地的工程替代方案。",
]

COMMON_REQUIREMENT = """硬性验收标准（会被外部 check.py 客观执行，不是建议）：
1. 写 answer.md，正文不少于 250 个汉字；
2. 至少引用 3 个不同、且真实存在于语料中的论文名；
3. 至少 3 处按 [来源: 中文速览.md | <论文标题>] 的格式逐条标注出处；
4. 所有 [来源: ... | <标题>] 中的标题必须来自语料，不得编造论文名；
5. 明确写出「外部」「客观」「验证器」或「verifier」这几个核心判断词。
"""

CHECK_TEMPLATE = r'''"""客观判据：由 Boss-Worker verifier 与 A 组判分共用，唯一完成标准。"""
import os
import re

WHITELIST = __WHITELIST__
CITATION_RE = re.compile(r"\[来源:\s*[^\|\]]+\|\s*([^\]]+)\]")


def main():
    path = "answer.md"
    if not os.path.exists(path):
        print("FAIL: answer.md 不存在"); return 1
    text = open(path, encoding="utf-8").read()
    han = len(re.findall(r"[\u4e00-\u9fff]", text))
    cited_titles = [m.strip() for m in CITATION_RE.findall(text)]
    cited_papers = [t for t in WHITELIST if t in text]
    bad_citations = [c for c in cited_titles
                     if len(c) >= 4 and not any(c in w or w in c for w in WHITELIST)]
    missing_keys = [k for k in ["外部", "客观"] if k not in text]
    has_verifier = ("验证器" in text) or ("verifier" in text.lower())
    checks = [
        ("字数>=250汉字", han >= 250, "han=%d" % han),
        ("引用>=3个真实论文", len(cited_papers) >= 3, "papers=%s" % cited_papers[:5]),
        ("出处标注>=3处", len(cited_titles) >= 3, "citations=%d" % len(cited_titles)),
        ("零编造出处", not bad_citations, "bad=%s" % bad_citations[:3]),
        ("核心判断词齐全", not missing_keys and has_verifier,
         "missing=%s verifier=%s" % (missing_keys, has_verifier)),
    ]
    for name, ok, detail in checks:
        print("[check] %s: %s (%s)" % (name, "PASS" if ok else "FAIL", detail))
    ok_all = all(ok for _, ok, _ in checks)
    print("CHECK " + ("PASS" if ok_all else "FAIL"))
    return 0 if ok_all else 1


if __name__ == "__main__":
    raise SystemExit(main())
'''


def paper_titles() -> list[str]:
    """从语料 ### 编号标题提取真实论文名（去 emoji、标记与 PDF 文件名）。"""
    titles = []
    with open(SOURCE, encoding="utf-8") as f:
        for line in f:
            m = re.match(r"^###\s+(\d+)\.\s+(.+)$", line.strip())
            if not m:
                continue
            t = m.group(2)
            t = re.sub(r"`[^`]*`", "", t)          # 去 PDF 文件名
            t = re.sub(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]", "", t)
            t = re.sub(r"\*+", "", t)
            t = re.sub(r"🔴|🟡|⚪|★", "", t)
            t = t.split("：")[0].strip()            # 用主标题，避免过长
            if t:
                titles.append(t)
    return titles


def write_check(workspace: str, whitelist: list[str]) -> None:
    os.makedirs(workspace, exist_ok=True)
    with open(os.path.join(workspace, "check.py"), "w", encoding="utf-8") as f:
        f.write(CHECK_TEMPLATE.replace("__WHITELIST__", repr(whitelist)))


def run_check(workspace: str) -> tuple[bool, str]:
    r = subprocess.run([sys.executable, "check.py"], cwd=workspace,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.returncode == 0, (r.stdout + r.stderr).strip()


def group_a(task: str, corpus: str, cfg: dict, workspace: str, whitelist: list[str]) -> dict:
    """裸模型单轮：整份语料 + 同一任务 + 同一验收标准，一次输出，不回退。"""
    write_check(workspace, whitelist)
    reset_usage()
    system = "你是严谨的研究助手。回答必须严格基于给定语料，逐条标注来源，不得编造论文或数字。"
    user = (f"TASK:\n{task}\n\n{COMMON_REQUIREMENT}\n"
            f"===== 完整语料（自行阅读与检索）=====\n{corpus}\n"
            "直接输出 answer.md 的完整正文，不要解释、不要 markdown 代码围栏。")
    reply = llm_chat(system, user, cfg, mock=False)
    with open(os.path.join(workspace, "answer.md"), "w", encoding="utf-8") as f:
        f.write(reply.strip())
    passed, detail = run_check(workspace)
    return {"passed": passed, "detail": detail, "usage": usage_snapshot(),
            "answer_chars": len(reply), "corpus_chars": len(corpus)}


def group_b(task: str, cfg: dict, workspace: str, whitelist: list[str],
            api_key: str, provider: str) -> dict:
    """boss-worker 架构：BM25 Top-3 带出处注入 + 外部客观 verifier 权威闸门。"""
    write_check(workspace, whitelist)
    hits = retrieve(task, top_k=3)
    refs = "\n\n".join(f"{h['citation']}\n{h['text']}" for h in hits)
    injected_task = (
        f"{task}\n\n{COMMON_REQUIREMENT}\n"
        f"===== 已检索参考资料（BM25 Top-3，带出处，优先依据）=====\n{refs}\n\n"
        "按 boss-worker 协议输出 @@FILES@@ 下的 *** file: answer.md *** 完整文件内容，"
        "不要用代码围栏包裹正文；@@ACTIONS@@ 留空；@@MESSAGE@@ 一句话说明。"
    )
    env = dict(os.environ, BOSSWORKER_API_KEY=api_key)
    cmd = [sys.executable, os.path.join(ROOT, "scripts", "orchestrator.py"),
           "--task", injected_task, "--workspace", workspace,
           "--provider", provider, "--verify", "python check.py", "--max-iter", "4"]
    r = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=300)
    passed, detail = run_check(workspace)
    return {"passed": passed, "detail": detail, "returncode": r.returncode,
            "stdout": r.stdout, "stderr": r.stderr, "top3": [h["citation"] for h in hits],
            "answer_chars": len(open(os.path.join(workspace, "answer.md"), encoding="utf-8").read())
            if os.path.exists(os.path.join(workspace, "answer.md")) else 0}


def main() -> None:
    api_key = os.environ.get("BOSSWORKER_API_KEY") or os.environ.get("DEEPSEEK_API_KEY")
    if not api_key:
        print("缺少 BOSSWORKER_API_KEY / DEEPSEEK_API_KEY，停止"); raise SystemExit(1)
    provider = os.environ.get("AB_PROVIDER", "deepseek")
    cfg = {"llm": {
        "base_url": "https://api.deepseek.com/v1",
        "model": "deepseek-flash",
        "api_key": api_key,
        "temperature": 0.3,
        "max_retries": 2,
        "timeout_sec": 120,
    }}
    with open(SOURCE, encoding="utf-8") as f:
        corpus = f.read()
    whitelist = paper_titles()
    print(f"[ab] 语料={len(corpus)} 字符 | 论文标题白名单={len(whitelist)} 条 | provider={provider}")

    out_dir = os.path.join(ROOT, "实验", "ab_runs")
    os.makedirs(out_dir, exist_ok=True)
    results = []
    for i, task in enumerate(TASKS, 1):
        print(f"\n===== 题 {i}: {task} =====")
        wa = os.path.join(out_dir, f"q{i}_A_裸模型")
        wb = os.path.join(out_dir, f"q{i}_B_bossworker")
        ra = group_a(task, corpus, cfg, wa, whitelist)
        rb = group_b(task, cfg, wb, whitelist, api_key, provider)
        print(f"[A] {'PASS' if ra['passed'] else 'FAIL'} | [B] {'PASS' if rb['passed'] else 'FAIL'}")
        print("[A] " + ra["detail"].replace("\n", " ; "))
        print("[B] " + rb["detail"].replace("\n", " ; "))
        results.append({"q": i, "task": task, "A": {k: v for k, v in ra.items() if k != "detail"},
                        "B": {k: v for k, v in rb.items() if k != "detail"},
                        "A_detail": ra["detail"], "B_detail": rb["detail"]})
        with open(os.path.join(out_dir, "ab_raw.json"), "w", encoding="utf-8") as f:
            json.dump(results, f, ensure_ascii=False, indent=2)
    a_ok = sum(1 for r in results if r["A"]["passed"])
    b_ok = sum(1 for r in results if r["B"]["passed"])
    print(f"\n[SUMMARY] A 裸模型单轮 {a_ok}/{len(TASKS)} | B boss-worker 架构 {b_ok}/{len(TASKS)}")


if __name__ == "__main__":
    main()
