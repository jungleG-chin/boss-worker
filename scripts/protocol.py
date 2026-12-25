"""Boss-Worker 协作协议：worker / boss 用 @@标记@@ 格式交换结构化信息。

worker 输出:
  @@FILES@@
  *** file: <相对路径> ***
  <完整文件内容>
  @@ACTIONS@@
  RUN: <命令1>
  RUN: <命令2>
  @@MESSAGE@@
  <本次做了什么、为什么>

boss 输出:
  @@VERDICT@@ CONTINUE   (或 DONE)
  @@REVIEW@@
  <评审：好在哪、缺什么/错什么>
  @@NEXT@@
  <给 worker 的下一步指令；CONTINUE 时必填，DONE 时可空>
  @@GRANT@@
  <权限标签，如 RUN_SHELL；多权限用逗号或换行分隔>
"""
import re


def format_worker_output(files, message, actions=None):
    blocks = ["@@FILES@@"]
    for path, content in files.items():
        blocks.append(f"*** file: {path} ***")
        blocks.append(content)
    blocks.append("@@ACTIONS@@")
    for action in actions or []:
        blocks.append(action)
    blocks.append("@@MESSAGE@@")
    blocks.append(message)
    return "\n".join(blocks)


def _strip_fence(text):
    """剥掉 LLM 习惯包在文件内容外的 markdown 代码围栏（```lang ... ```）。"""
    lines = text.split("\n")
    while lines and lines[0].strip().startswith("```"):
        lines.pop(0)
    while lines and lines[-1].strip() == "```":
        lines.pop()
    return "\n".join(lines)


def parse_worker_output(text):
    files = {}
    actions = []
    message = ""
    # 文件块：FILES 与 ACTIONS/MESSAGE 之间
    fm = re.search(r"@@FILES@@(.*?)(?:@@ACTIONS@@|@@MESSAGE@@|$)", text, re.S)
    if fm:
        body = fm.group(1)
        for fmatch in re.finditer(
            r"\*\*\* file:\s*([^\*]+?)\s*\*\*\*(.*?)(?=\*\*\* file:|\n@@ACTIONS@@|\n@@MESSAGE@@|$)",
            body,
            re.S,
        ):
            path = fmatch.group(1).strip()
            content = _strip_fence(fmatch.group(2).rstrip("\n"))
            files[path] = content
    # 动作块：ACTIONS 与 MESSAGE 之间
    am = re.search(r"@@ACTIONS@@(.*?)(?:@@MESSAGE@@|$)", text, re.S)
    if am:
        for line in am.group(1).strip().splitlines():
            line = line.strip()
            if line:
                actions.append(line)
    mm = re.search(r"@@MESSAGE@@(.*)$", text, re.S)
    if mm:
        message = mm.group(1).strip()
    return files, message, actions


def format_boss_output(verdict, review, next_, grants=None):
    lines = [
        f"@@VERDICT@@ {verdict}",
        "@@REVIEW@@",
        review,
        "@@NEXT@@",
        next_ or "",
    ]
    if grants:
        lines.append("@@GRANT@@")
        for g in grants:
            lines.append(g)
    return "\n".join(lines)


def _parse_grants(text):
    """从 boss 输出中提取权限标签，支持 @@GRANT@@ 后多行或以逗号分隔。"""
    grants = set()
    gm = re.search(r"@@GRANT@@(.*?)(?:@@|$)", text, re.S)
    if gm:
        for token in re.split(r"[\n,]+", gm.group(1)):
            token = token.strip()
            if token:
                grants.add(token.upper())
    return grants


def parse_boss_output(text):
    verdict = "CONTINUE"
    review = ""
    next_ = ""
    vm = re.search(r"@@VERDICT@@\s*(CONTINUE|DONE)", text, re.I)
    if vm:
        verdict = vm.group(1).upper()
    rm = re.search(r"@@REVIEW@@(.*?)(?:@@NEXT@@|@@GRANT@@|$)", text, re.S)
    if rm:
        review = rm.group(1).strip()
    nm = re.search(r"@@NEXT@@(.*?)(?:@@GRANT@@|$)", text, re.S)
    if nm:
        next_ = nm.group(1).strip()
    grants = _parse_grants(text)
    return verdict, review, next_, grants


def format_clarify_output(verdict, reason, questions):
    return "\n".join(
        [
            f"@@VERDICT@@ {verdict}",
            "@@REASON@@",
            reason,
            "@@QUESTIONS@@",
            questions or "",
        ]
    )


def parse_clarify_output(text):
    verdict = "CLARIFY"
    reason = ""
    questions = ""
    vm = re.search(r"@@VERDICT@@\s*(PROCEED|CLARIFY)", text, re.I)
    if vm:
        verdict = vm.group(1).upper()
    rm = re.search(r"@@REASON@@(.*?)(?:@@QUESTIONS@@|$)", text, re.S)
    if rm:
        reason = rm.group(1).strip()
    qm = re.search(r"@@QUESTIONS@@(.*)$", text, re.S)
    if qm:
        questions = qm.group(1).strip()
    return verdict, reason, questions
