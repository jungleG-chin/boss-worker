"""工作区快照：把 workspace 目录下的文件列出来并读取内容，喂给两个 agent 当上下文。

v2 修的是什么（上下文膨胀）：
    v1 每轮都把**整个工作区全文**喂一遍，而主循环每轮要喂两次（Worker 前 + Boss 前）。
    文件一多、轮数一多，prompt 线性膨胀，其中绝大部分内容上一轮已经看过一遍了。

    v2 的做法：第 1 轮全量（建立基线）；之后只把**本轮改动过的文件**全文喂进去，
    未改动文件降级为一行摘要（路径 + 字符数 + sha1 前 8 位）。
    - 该看的细节一个不少：改动文件仍是完整内容；
    - 省掉的是"把已经看过的东西每轮重看一遍"；
    - 摘要里的 sha1 让 Boss 仍能察觉"这个文件被动了但我没被告知"。

向后兼容：不传 changed（或 full=True）就是 v1 的全量行为，老调用不受影响。
"""
import hashlib
import os

IGNORE = {".git", "__pycache__", "logs", "data", "output", ".workbuddy", "venv"}


def list_files(workspace):
    out = []
    for root, dirs, files in os.walk(workspace):
        dirs[:] = [d for d in dirs if d not in IGNORE]
        for f in files:
            path = os.path.join(root, f)
            out.append(os.path.relpath(path, workspace))
    return sorted(out)


def _digest(text):
    return hashlib.sha1(text.encode("utf-8", errors="replace")).hexdigest()[:8]


def _read(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read()
    except Exception:  # noqa: BLE001
        return "<binary or unreadable>"


def read_workspace(workspace, max_chars=3000, changed=None, full=False):
    """生成快照文本。

    changed: 本轮改动文件的相对路径集合；None 或 full=True → 全量（v1 行为）。
    返回：未改动文件清单（若有）+ 改动文件全文。
    """
    parts = []
    summary = []
    for rel in list_files(workspace):
        content = _read(os.path.join(workspace, rel))
        is_changed = bool(full) or changed is None or (rel in changed)
        if is_changed:
            if len(content) > max_chars:
                content = content[:max_chars] + "\n...[truncated]"
            parts.append(f"### {rel}\n```\n{content}\n```")
        else:
            summary.append(f"- {rel}  ({len(content)} 字符, sha1:{_digest(content)})")

    blocks = []
    if summary:
        blocks.append(
            "## 未改动文件（仅清单，内容上轮已看过；需要完整内容就让 WORKER 重新输出该文件）\n"
            + "\n".join(summary)
        )
    blocks.append("\n\n".join(parts) if parts else "(本轮无改动文件)")
    return "\n\n".join(blocks)


def snapshot_text(workspace, changed=None, full=False, max_chars=3000):
    return read_workspace(workspace, changed=changed, full=full, max_chars=max_chars)
