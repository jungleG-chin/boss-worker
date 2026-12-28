"""rag.py —— 检索增强生成（RAG）离线建索引 + BM25 Top-K 检索（纯标准库）。

- build_index()：把 examples/corpus.md（或 --source 指定的语料）切块并预存 tf/df 到 data/rag_index.json
- retrieve()：BM25 打分取 Top-K，每条带 [来源: 文件名 | 标题]
- 边界：不接 orchestrator.py、不装第三方依赖；注入由外部把 Top-K 拼进任务上下文。
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = os.path.join(ROOT, "examples", "corpus.md")
INDEX_PATH = os.path.join(ROOT, "data", "rag_index.json")
CHUNK_SIZE = 700
OVERLAP = 50


def tokenize(text: str) -> list[str]:
    """零依赖分词：中文按 2-gram，英文/数字按整词（不装 jieba）。"""
    tokens = []
    for seg in re.findall(r"[\u4e00-\u9fff]+|[A-Za-z0-9_.\-]+", text.lower()):
        if "\u4e00" <= seg[0] <= "\u9fff":
            if len(seg) == 1:
                tokens.append(seg)
            else:
                tokens.extend(seg[i:i + 2] for i in range(len(seg) - 1))
        else:
            tokens.append(seg)
    return tokens


def split_chunks(text: str, source_name: str, size: int = CHUNK_SIZE,
                 overlap: int = OVERLAP) -> list[dict]:
    """按二级标题分节，节内滑窗切块；相邻块保留 overlap 字符重叠并标来源。"""
    sections = re.split(r"(?=^## )", text, flags=re.M)
    chunks = []
    for section in sections:
        section = section.strip()
        if not section:
            continue
        heading = section.splitlines()[0].lstrip("# ").strip()
        start = 0
        while start < len(section):
            end = min(start + size, len(section))
            body = section[start:end].strip()
            if len(body) >= 50:
                chunks.append({
                    "id": len(chunks),
                    "source": source_name,
                    "heading": heading,
                    "text": body,
                })
            if end == len(section):
                break
            start = end - overlap
    return chunks


def build_index(source: str = SOURCE, out: str = INDEX_PATH,
                size: int = CHUNK_SIZE, overlap: int = OVERLAP) -> dict:
    """读语料 → 切块 → 预存词频与文档频率（供下一步 BM25 打分）→ 落盘 JSON。"""
    with open(source, encoding="utf-8") as f:
        text = f.read()
    source_name = os.path.basename(source)
    chunks = split_chunks(text, source_name, size, overlap)
    df = Counter()
    for c in chunks:
        c["tokens"] = tokenize(c["text"])
        c["tf"] = dict(Counter(c["tokens"]))
        df.update(set(c["tokens"]))
    data = {
        "source_file": source_name,
        "chunk_size": size,
        "overlap": overlap,
        "chunk_count": len(chunks),
        "df": dict(df),
        "chunks": chunks,
    }
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    return data


def load_index(path: str = INDEX_PATH) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def retrieve(query: str, top_k: int = 3, index: dict | None = None) -> list[dict]:
    """BM25 打分取 Top-K；每条结果自带可追溯来源标注。"""
    data = index if index is not None else load_index()
    chunks = data["chunks"]
    df = data["df"]
    n = len(chunks)
    avg_len = sum(len(c["tokens"]) for c in chunks) / max(1, n)
    q_tokens = tokenize(query)
    k1, b = 1.5, 0.75
    scored = []
    for c in chunks:
        tf = c["tf"]
        dl = len(c["tokens"])
        score = 0.0
        for t in q_tokens:
            f = tf.get(t, 0)
            if not f:
                continue
            idf = math.log(1 + (n - df.get(t, 0) + 0.5) / (df.get(t, 0) + 0.5))
            score += idf * (f * (k1 + 1)) / (f + k1 * (1 - b + b * dl / avg_len))
        if score > 0:
            scored.append((score, c))
    scored.sort(key=lambda x: -x[0])
    return [
        {
            "score": round(s, 3),
            "id": c["id"],
            "source": c["source"],
            "heading": c["heading"],
            "text": c["text"],
            "citation": f"[来源: {c['source']} | {c['heading']}]",
        }
        for s, c in scored[:top_k]
    ]


def main() -> None:
    p = argparse.ArgumentParser(description="RAG 建索引 / BM25 检索（纯标准库）")
    p.add_argument("--build", action="store_true", help="切块并生成 data/rag_index.json")
    p.add_argument("--source", default=SOURCE, help="语料文件，默认 examples/corpus.md")
    p.add_argument("--query", default=None, help="用 BM25 检索 Top-K 并打印带出处片段")
    p.add_argument("--top-k", type=int, default=3)
    p.add_argument("--size", type=int, default=CHUNK_SIZE)
    p.add_argument("--overlap", type=int, default=OVERLAP)
    args = p.parse_args()
    if args.build:
        data = build_index(source=args.source, size=args.size, overlap=args.overlap)
        first = data["chunks"][0]
        print(f"[rag] source: {data['source_file']}")
        print(f"[rag] chunks: {data['chunk_count']} (size={data['chunk_size']}, overlap={data['overlap']})")
        print(f"[rag] unique tokens: {len(data['df'])}")
        print(f"[rag] index: {os.path.relpath(INDEX_PATH, ROOT)} "
              f"({os.path.getsize(INDEX_PATH) / 1024:.1f} KB)")
        print(f"[rag] sample #{first['id']}: [来源: {first['source']} | {first['heading']}] "
              f"{first['text'][:60].replace(chr(10), ' ')}...")
    if args.query is not None:
        hits = retrieve(args.query, top_k=args.top_k)
        print(f"[rag] query: {args.query} | hits={len(hits)}")
        for i, h in enumerate(hits, 1):
            print(f"--- Top-{i} score={h['score']} {h['citation']} ---")
            print(h["text"][:400].replace("\n", " "))
    if not args.build and args.query is None:
        p.print_help()


if __name__ == "__main__":
    main()
