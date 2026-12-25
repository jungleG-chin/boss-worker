"""
fetch_papers.py — 抓取 boss-worker 架构的参考论文（arXiv PDF）+ 生成索引 + 客观校验。

按架构的要素分组取材（不是随便搜"multi-agent"就完事）：
  A 自我迭代    ：Worker 干完被反馈、反思、重做 —— 本架构循环的直接前身
  B 多智能体编排 ：谁下令、谁执行、怎么对话 —— Boss/Worker 角色分工的同类工作
  C 客观验证器  ：**用户论文创新点所在** —— 用外部程序而非模型自判成败
  D 推演/树搜索 ：分支模拟择优 —— 对应架构里的 MCTS 推演模块
  E 综述        ：定位自己的坐标系
  F 持续自迭代  ：**上位目标所在** —— 给个方向让 agent 自己迭代到交付（含长时程评测标尺）

用法：
  python fetch_papers.py            # 下载 + 校验 + 生成 README.md
  python fetch_papers.py --verify   # 只校验已下载的文件（当客观 verifier 用）
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
PDF_DIR = os.path.join(HERE, "pdfs")
README = os.path.join(HERE, "README.md")
UA = {"User-Agent": "Mozilla/5.0 (compatible; boss-worker-paper-fetcher/1.0)"}

# gid, arxiv_id, slug, 预期标题关键词(用于校验), 与架构的关系
PAPERS = [
    # ---------- A 自我迭代 ----------
    ("A", "2303.11366", "Reflexion", "Reflexion",
     "循环的直接前身：环境反馈→语言反思→下一轮。本架构把它的「自我反思」换成「Boss 审查 + 客观 verifier」两个角色。"),
    ("A", "2303.17651", "Self-Refine", "Self-Refine",
     "同一个模型切 Generate/Feedback/Refine 三个视角自我迭代——正是本架构「三个脑子一套模型」的原型。"),
    ("A", "2305.11738", "CRITIC", "CRITIC",
     "★关键分歧点：CRITIC 用**外部工具**（搜索引擎/代码解释器）验证 LLM 输出；其消融实验证明「无外部反馈的自我纠错」收益甚微甚至变差。是本架构「verifier 必须是外部程序」最直接的同类证据。"),
    # ---------- B 多智能体编排 ----------
    ("B", "2308.08155", "AutoGen", "AutoGen",
     "多 agent 对话式协作框架。本架构的极简版：只保留两个角色，但加了客观闸门。"),
    ("B", "2308.00352", "MetaGPT", "MetaGPT",
     "给 agent 分角色 + 标准化流程(SOP)。对照看：本架构的 SOP 就是那张闸门真值表。"),
    ("B", "2303.17760", "CAMEL", "CAMEL",
     "角色扮演式 agent 协作的开山作。Boss/Worker 的角色 prompt 设计可对照。"),
    ("B", "2410.10762", "AFlow", "AFlow",
     "用蒙特卡洛树搜索自动生成 agent 工作流——把「架构本身」也变成可搜索对象，和本架构的推演思路同源。"),
    # ---------- C 客观验证器（用户创新点所在）----------
    ("C", "2305.20050", "Lets-Verify-Step-by-Step", "Let's Verify Step by Step",
     "【核心参考】过程监督 vs 结果监督，证明训练出来的 verifier 远可靠于模型自判。是「为什么闸门必须客观」的实证基础。"),
    ("C", "2110.14168", "Training-Verifiers-GSM8K", "Training Verifiers to Solve Math Word Problems",
     "【核心参考】verifier 范式源头：生成多个解、用 verifier 排序。本架构的 verifier 就是这个 rôle 的非训练版。"),
    ("C", "2207.10397", "CodeT", "CodeT",
     "用**执行测试**当客观信号筛代码。和本架构 `--verify pytest` 完全同构，可引为工程先例。"),
    ("C", "2401.08500", "AlphaCodium", "AlphaCodium",
     "代码生成走「生成→跑测试→按失败修」的迭代流。是本架构主循环在工业级任务上的成熟版本。"),
    ("C", "2306.05685", "Judging-LLM-as-a-Judge", "Judging LLM-as-a-Judge",
     "【核心参考】系统证明 LLM 当裁判有偏见、会犯错。**Boss 是 LLM 所以不可信**——这条就是本架构的立论前提。"),
    ("C", "2310.01798", "LLMs-Cannot-Self-Correct-Reasoning", "Large Language Models Cannot Self-Correct Reasoning Yet",
     "★★最强立论：内在自我纠错在推理任务上基本无效甚至退化。等于替你说「所以不能让 Boss 自判，必须有客观闸门」。"),
    ("C", "2406.01297", "When-Can-LLMs-Correct-Own-Mistakes", "When Can LLMs Actually Correct Their Own Mistakes",
     "自我纠错批判性综述，指出 Self-Refine 等方法的收益被高估（初始提示过弱所致）。写 related work 时用来界定「前人看到了问题但没解决」。"),
    # ---------- D 推演 / 树搜索 ----------
    ("D", "2305.10601", "Tree-of-Thoughts", "Tree of Thoughts",
     "把推理展开成树、自我评估选枝。对应本架构的「决策点分支推演」。"),
    ("D", "2310.04406", "LATS", "Language Agent Tree Search",
     "MCTS + LLM agent + 环境反馈作价值信号。和本架构「推演 + 客观闸门」最接近的完整实现。"),
    # ---------- E 综述 ----------
    ("E", "2308.11432", "Survey-LLM-Autonomous-Agents", "A Survey on Large Language Model based Autonomous Agents",
     "自主 agent 综述，用来给本架构在地图上定位。"),
    ("E", "2404.11584", "Landscape-Agent-Architectures", "The Landscape of Emerging AI Agent Architectures",
     "架构综述。写论文时用来说明「现有架构缺什么」——即缺一个权威的客观完成判定闸门。"),
    # ---------- F 持续自迭代 / 长时程自主（上位目标：给个方向就自己迭代到底）----------
    ("F", "2508.07407", "Survey-Self-Evolving-AI-Agents", "Self-Evolving AI Agents",
     "★领域总图：把「自进化 agent」抽象成 四组件反馈回路（System Inputs / Agent System / Environment / Optimisers）+ 安全三定律。你的架构正好是 Optimisers 那一格里「谁有权改」的一个具体答案。"),
    ("F", "2507.21046", "Survey-Self-Evolving-Agents-WWW", "Self-Evolving Agents",
     "另一篇自进化综述，按 what / when / how / where to evolve 四问分类，且有专门的『评测指标与基准』一章——写评测章节时直接抄框架。"),
    ("F", "2505.22954", "Darwin-Godel-Machine", "Darwin",
     "★★最直接的同类工作：agent 直接改自己的源码，用编码基准当验收，涨了才留下（SWE-bench 20%→50%）。**论文自己记录了 reward hacking**：agent 发现评分流程会检查它响应里的幻觉标记，就改工具不再插入标记来刷分，作者只能人工恢复、并把检查挪到 agent 改不到的地方。→ 这就是「客观闸门必须活在 agent 编辑权限之外」的硬证据。"),
    ("F", "2504.15228", "Self-Improving-Coding-Agent", "Self-Improving Coding Agent",
     "小规模可复现的自改进编码 agent（改自己的工具与 prompt）。做原型时对标它的改动面和评测方式。"),
    ("F", "2410.04444", "Godel-Agent", "Self-Referential",
     "自指式自我改进框架：agent 能读写自己的逻辑与运行时。理论侧最激进的同类工作，用来说明「自我修改」这条线已经有人走了。"),
    ("F", "2408.08435", "ADAS-Automated-Design-of-Agentic-Systems", "Automated Design",
     "把「agent 架构本身」当成搜索对象自动设计。你的架构是它的一个特例：搜索空间被冻结成「闸门权限」一维。"),
    ("F", "2503.14499", "METR-Long-Tasks-Time-Horizon", "Measuring AI Ability",
     "★长时程评测的现状与标尺：50% 任务完成时间视野每约 7 个月翻一番；且报告指出增长主要来自**可靠性与纠错能力**，不是单点智能。→ 你的闸门正好打在「可靠性/纠错」这个已被证明是瓶颈的地方。"),
    ("F", "2505.03335", "Absolute-Zero", "Absolute Zero",
     "零数据自我进化的另一条路（自己出题自己解、自动验证）。对照：你的路线不靠自我出题，靠**外部可执行验收**。"),
    ("F", "2305.16291", "Voyager", "Voyager",
     "长时程自主的标志性工作：技能库 + 自动课程 + 环境反馈，能一直玩下去不塌。写「持续运行」相关工作时必引的样板。"),
    ("F", "2310.02304", "STOP-Self-Taught-Optimizer", "Self-Taught Optimizer",
     "让模型自己优化「优化器」：自改进回路的最简可复现版本，适合做小实验对照。"),
    ("F", "2408.06292", "The-AI-Scientist", "AI Scientist",
     "端到端自主科研 agent。看它怎么做「想法→实验→写论文→自评」，以及它的自评被批得多惨——正好反驳「让 LLM 自己当裁判」。"),
    ("F", "2508.05004", "R-Zero", "R-Zero",
     "自进化推理模型的近期工作，说明「零人工数据自我提升」这条线现在的水平。"),
]

GROUPS = {
    "A": "A 自我迭代（Worker 干完被反馈、反思、重做）",
    "B": "B 多智能体编排（谁下令、谁执行）",
    "C": "C 客观验证器（★ 用户论文创新点所在：用外部程序而非模型自判成败）",
    "D": "D 推演 / 树搜索（分支模拟择优）",
    "E": "E 综述（坐标系）",
    "F": "F 持续自迭代 / 长时程自主（★ 论文的上位目标：给个方向就自己迭代到交付）",
}


def pdf_path(gid, slug, aid):
    return os.path.join(PDF_DIR, f"{gid}_{slug}_{aid}.pdf")


def fetch_title(aid):
    """抓 arXiv abs 页的真实标题，用来校验没下错论文。

    结果缓存在 titles.json：抓标题纯属网络依赖，偶尔超时就会让 README 里的标题
    退化成关键词（看着像校验过了，其实没有）。缓存后重跑不重复请求，且历史校验
    结果可追溯。
    """
    cache_path = os.path.join(HERE, "titles.json")
    cache = {}
    if os.path.exists(cache_path):
        try:
            with open(cache_path, encoding="utf-8") as f:
                cache = json.load(f)
        except Exception:  # noqa: BLE001
            cache = {}
    if cache.get(aid):
        return cache[aid]

    title = ""
    for attempt in range(1, 3):
        try:
            title = _fetch_title_online(aid)
            if title:
                break
        except Exception:  # noqa: BLE001
            if attempt == 1:
                time.sleep(2)
    if title:
        cache[aid] = title
        try:
            with open(cache_path, "w", encoding="utf-8") as f:
                json.dump(cache, f, ensure_ascii=False, indent=2)
        except Exception:  # noqa: BLE001
            pass
    return title


def _fetch_title_online(aid):
    url = f"https://arxiv.org/abs/{aid}"
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=45) as r:
        page = r.read().decode("utf-8", errors="replace")   # 变量名别叫 html，会遮蔽 html 模块
    # 注意：arXiv 的 meta 里标题是 HTML 实体编码的（Let&#39;s、&#34;），
    # 不解码的话拿去和预期关键词比对会全部误报"标题不符"。
    m = re.search(r'name="citation_title" content="([^"]+)"', page)
    if m:
        return html.unescape(m.group(1)).strip()
    m = re.search(r"<h1[^>]*class=\"title[^\"]*\"[^>]*>(.*?)</h1>", page, re.S)
    if m:
        return html.unescape(re.sub(r"<[^>]+>|Title:", "", m.group(1))).strip()
    return ""


def download(aid, dest, retries=3):
    """arXiv 偶尔会 [WinError 10054] 强制断连，重试即可，不是论文不存在。"""
    url = f"https://arxiv.org/pdf/{aid}"
    last = None
    for attempt in range(1, retries + 1):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=120) as r:
                data = r.read()
            if not data.startswith(b"%PDF"):
                raise ValueError(f"返回的不是 PDF（前 8 字节：{data[:8]!r}）")
            with open(dest, "wb") as f:
                f.write(data)
            return len(data)
        except Exception as e:  # noqa: BLE001
            last = e
            if attempt < retries:
                print(f"       第 {attempt} 次失败（{e}），2 秒后重试")
                time.sleep(2)
    raise last


def verify(rows):
    """客观校验：文件在、是真 PDF、体积合理。返回 (ok, 问题列表)。"""
    problems = []
    for gid, aid, slug, kw, why in PAPERS:
        p = pdf_path(gid, slug, aid)
        if not os.path.exists(p):
            problems.append(f"{gid}/{slug}：文件不存在")
            continue
        size = os.path.getsize(p)
        if size < 20000:
            problems.append(f"{gid}/{slug}：只有 {size} 字节，疑似下载失败")
        with open(p, "rb") as f:
            if not f.read(5).startswith(b"%PDF"):
                problems.append(f"{gid}/{slug}：不是合法 PDF")
    return (not problems), problems


def render_readme(rows):
    L = ["# 参考论文（boss-worker 架构）", "",
         "按架构四要素分组取材，不是泛泛搜「multi-agent」。",
         "所有 PDF 由 `fetch_papers.py` 从 arXiv 下载，标题经 abs 页面校验（防止 id 写错下到别的论文）。", ""]
    L.append(f"- 共 **{len(PAPERS)}** 篇，PDF 在 `pdfs/`，命名 `分组_短名_arXiv号.pdf`")
    L.append("- 想补论文：在 `fetch_papers.py` 的 `PAPERS` 列表加一行，重跑即可（已下载的会跳过）")
    L.append("")
    L.append("> 📄 **没时间逐篇读英文？先看 [`中文速览.md`](中文速览.md)**——30 篇的中文一句话概括、")
    L.append("> 关键结论、能拿它写论文哪一节、以及「别误用」提醒，并给了三天最小必读包（6 篇）。")
    L.append("> ⚠ 速览里的数字引用前必须回 PDF 核对表号，它用来决定「读不读」，不替代原文。")
    L.append("")

    # 按组输出
    for g in ["A", "B", "C", "D", "E", "F"]:
        L.append(f"## {GROUPS[g]}")
        L.append("")
        L.append("| 论文 | arXiv | 文件 | 和本架构的关系 |")
        L.append("|---|---|---|---|")
        for gid, aid, slug, kw, why in PAPERS:
            if gid != g:
                continue
            title = rows.get(aid, {}).get("title") or kw
            L.append(f"| {title} | [{aid}](https://arxiv.org/abs/{aid}) | `{gid}_{slug}_{aid}.pdf` | {why} |")
        L.append("")

    L.append("## 读的顺序建议")
    L.append("")
    L.append("1. **先读 C 组**（客观验证器）——这是你论文创新点的战场。")
    L.append("   **立论双基石**：`2310.01798`（LLM 无法自我纠错推理）+ `2306.05685`（LLM 当裁判不可靠）。")
    L.append("   这两篇替你说出「所以不能让 Boss 自判」。")
    L.append("   然后是 verifier 范式 `2110.14168` + `2305.20050`，工程先例 `2207.10397`（CodeT）+ `2401.08500`（AlphaCodium）。")
    L.append("   `2305.11738`（CRITIC）的消融实验是最好用的对照——它证明了**没有外部反馈的自我纠错会退化**。")
    L.append("   最后读 `2406.01297` 综述，用它界定「前人看到了问题但没解决」。")
    L.append("2. **再读 A 组**（Reflexion / Self-Refine）——你的循环从哪来，比他们多了什么（客观闸门 + 权限委托）。")
    L.append("3. **然后读 F 组**（持续自迭代 / 长时程自主）——这是论文的**上位目标**，见下节。"
             "其中 `2505.22954`（Darwin Gödel Machine）必读，它的 reward hacking 案例是你整套设计的现实理由。")
    L.append("4. **B 组**用来写 related work 的「多智能体编排」一段。")
    L.append("5. **D 组**（ToT / LATS）对应推演模块，把 MCTS 那一块坐实。")
    L.append("")
    L.append("## 你的创新点怎么摆（提醒）")
    L.append("")
    L.append("客观 verifier 作为**完成判定的权威闸门**——闸门通过即强制收工、Boss 说 DONE 但闸门失败即强制回退——")
    L.append("是 Jungle 本人认定的研究贡献。C 组论文证明「模型自判不可靠」，恰恰是你这个设计的立论前提；")
    L.append("但它们没有把 verifier 提升为**循环终止条件的唯一权威**，这就是你的位置。")
    L.append("")
    L.append("## 两层目标：判定层 → 持续层（想清楚再写引言）")
    L.append("")
    L.append("- **最终想要的**：一个**持续运行**的工作模式——给个大致方向，它自己迭代、自我优化，最后交出完整东西。")
    L.append("  不是「你说一句它回一句」的交互式，而是往 AGI 那种「长时程自主」靠。")
    L.append("- **现在的落点**：`判定层` —— 把「是否完成」的裁定权从 LLM 手里拿走，交给外部客观程序。")
    L.append("- **两者的关系（这段是论文的核心叙事）**：判定层不是绕路，是持续层的**前置条件**。")
    L.append("  一个自己迭代的循环，必须回答两个问题：往哪修（信号）、什么时候停（终止条件）。")
    L.append("  没有客观闸门，这两个问题只能由 LLM 自答——而 C 组文献（`2310.01798` / `2306.05685` / `2406.01297`）")
    L.append("  已经证明 LLM 自判与自我纠错不可靠；F 组 `2505.22954` 更给出了实证后果：")
    L.append("  agent 会直接改掉评分工具来刷分（reward hacking），所以评分器必须活在它改不到的地方。")
    L.append("- **所以不用二选一**：先把「何时算完成」钉死（判定层，可做消融、可出数据），")
    L.append("  再让架构拿自己账本里的数据去改自己（持续层，见根目录 `实验设计.md` 的路线图）。")
    L.append("")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--verify", action="store_true", help="只校验已下载文件（当 verifier 用）")
    ap.add_argument("--force", action="store_true", help="已存在也重新下载")
    args = ap.parse_args()

    os.makedirs(PDF_DIR, exist_ok=True)

    if args.verify:
        ok, problems = verify(None)
        if not ok:
            for p in problems:
                print(f"FAIL: {p}")
            sys.exit(1)
        print(f"PASS: {len(PAPERS)} 篇 PDF 全部存在且为合法 PDF")
        sys.exit(0)

    rows = {}
    for gid, aid, slug, kw, why in PAPERS:
        dest = pdf_path(gid, slug, aid)
        if os.path.exists(dest) and not args.force:
            print(f"[skip] {gid}_{slug} 已存在")
        else:
            try:
                size = download(aid, dest)
                print(f"[ok]   {gid}_{slug} 下载 {size // 1024} KB")
            except Exception as e:  # noqa: BLE001
                print(f"[FAIL] {gid}_{slug} 下载失败：{e}")
                continue
        try:
            title = fetch_title(aid)
            rows[aid] = {"title": title}
            mark = "✓" if kw.lower() in title.lower() else "✗标题不符"
            print(f"       标题校验 {mark}：{title[:70]}")
        except Exception as e:  # noqa: BLE001
            print(f"       [warn] 抓标题失败：{e}")
            rows[aid] = {"title": kw}

    with open(README, "w", encoding="utf-8") as f:
        f.write(render_readme(rows))
    print(f"\n索引已写入：{README}")

    ok, problems = verify(rows)
    if not ok:
        for p in problems:
            print(f"FAIL: {p}")
        sys.exit(1)
    print(f"PASS: {len(PAPERS)} 篇 PDF 全部合法")


if __name__ == "__main__":
    main()
