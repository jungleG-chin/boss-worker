"""
local_llm_client.py —— 本地 Ollama 模型的极简客户端（纯标准库）。

为什么需要它：
    用户想把「免费的开源 DeepSeek 模型」放到本地，让 WorkBuddy 免费调用。
    Ollama 已在本机 E:\\software\\Ollama 运行，暴露 OpenAI 兼容端点
    http://127.0.0.1:11434/v1/chat/completions —— 所以任何 OpenAI 兼容客户端
    （含 boss-worker/scripts/llm.py）换个 base_url 就能对接，本模块是给
    「临时单次调用 / 脚本化批处理」用的轻量入口。

事实边界（勿夸大）：
    - 本机 RTX 4050 6GB 显存，**只能跑蒸馏版**：DeepSeek-R1-Distill-Qwen-1.5B / 7B。
    - DeepSeek 官方旗舰开源模型（V4-Pro 1.6T / V4-Flash 284B / R1 671B）
      本地显存门槛 108GB~800GB，本机跑不了，走 API 才有意义。
    - 1.5B 实测能跑通但**会编造事实**（实测把「TCP 三次握手」答成
      「Threehanded 握手 / 异常检测第二步」），只适合格式转换、分类、
      草稿生成这类容错任务，不适合需要正确性的判断。

用法：
    # 单次问答
    python local_llm_client.py "用一句话解释什么是索引失效"

    # 指定模型
    python local_llm_client.py --model deepseek-r1:7b "写一个 Python 快排"

    # 作为库
    from local_llm_client import chat
    print(chat("你好", model="deepseek-r1:7b"))
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request

# ---- 本机部署事实（写死在此，避免每次去猜路径）----
OLLAMA_HOST = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434")
OLLAMA_BASE = OLLAMA_HOST.rstrip("/") + "/v1"
OLLAMA_MODELS_DIR = "E:/models/本地/ollama"
DEFAULT_MODEL = os.environ.get("LOCAL_LLM_MODEL", "deepseek-r1:7b")
# Ollama 要求带 api_key，但本地服务会忽略它
LOCAL_API_KEY = "ollama"


def _err(msg: str) -> None:
    print(f"[local-llm] {msg}", file=sys.stderr)


def is_ollama_running(host: str = OLLAMA_HOST, timeout: float = 5.0) -> bool:
    """探测 Ollama 服务是否在跑（区分「服务没起」和「模型没下」两种失败）。"""
    try:
        with urllib.request.urlopen(f"{host.rstrip('/')}/api/version", timeout=timeout) as resp:
            return resp.status == 200
    except Exception:
        return False


def list_models(host: str = OLLAMA_HOST) -> list[dict]:
    """返回本地已安装模型列表 [{name, size, params, quant}, ...]。"""
    with urllib.request.urlopen(f"{host.rstrip('/')}/api/tags", timeout=15) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    out = []
    for m in data.get("models", []):
        d = m.get("details", {})
        out.append({
            "name": m.get("name", ""),
            "size_mb": round(m.get("size", 0) / 1024 / 1024, 1),
            "params": d.get("parameter_size", ""),
            "quant": d.get("quantization_level", ""),
        })
    return out


def chat(prompt: str, system: str = "", model: str = DEFAULT_MODEL,
         temperature: float = 0.7, max_tokens: int = 2048,
         timeout: int = 600, host: str = OLLAMA_HOST) -> str:
    """调本地模型做一次对话，返回文本。失败时抛 RuntimeError（带可行动的原因）。"""
    if not is_ollama_running(host):
        raise RuntimeError(
            f"Ollama 服务未运行（{host}）。启动命令："
            f'set OLLAMA_MODELS={OLLAMA_MODELS_DIR} && "E:\\software\\Ollama\\ollama.exe" serve'
        )
    payload = {
        "model": model,
        "messages": ([{"role": "system", "content": system}] if system else []) +
                   [{"role": "user", "content": prompt}],
        "stream": False,
        "temperature": temperature,
        "options": {"num_predict": max_tokens},
    }
    req = urllib.request.Request(
        f"{host.rstrip('/')}/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json",
                 "Authorization": f"Bearer {LOCAL_API_KEY}"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")[:300]
        if "model" in body.lower() and "not found" in body.lower():
            raise RuntimeError(
                f"本地没有模型 {model}。已安装："
                f"{[m['name'] for m in list_models(host)]}。执行 "
                f'"E:\\software\\Ollama\\ollama.exe" pull {model} 下载。'
            ) from e
        raise RuntimeError(f"HTTP {e.code}: {body}") from e
    except urllib.error.URLError as e:
        raise RuntimeError(f"连接 Ollama 失败：{e.reason}") from e

    content = data["choices"][0]["message"]["content"]
    # DeepSeek-R1 的思考内容在 reasoning 字段里，content 才是最终答案
    return content.strip()


def main() -> int:
    ap = argparse.ArgumentParser(description="本地 Ollama 模型客户端")
    ap.add_argument("prompt", nargs="*", help="要问的问题")
    ap.add_argument("--model", default=DEFAULT_MODEL, help=f"模型名（默认 {DEFAULT_MODEL}）")
    ap.add_argument("--system", default="", help="system 提示词")
    ap.add_argument("--list", action="store_true", help="列出本地已安装模型后退出")
    ap.add_argument("--max-tokens", type=int, default=2048)
    args = ap.parse_args()

    if args.list:
        if not is_ollama_running():
            _err(f"Ollama 服务未运行（{OLLAMA_HOST}）")
            return 2
        for m in list_models():
            print(f"{m['name']:24} {m['size_mb']:>9} MB  {m['params']:>6}  {m['quant']}")
        return 0

    if not args.prompt:
        ap.print_help()
        return 1

    q = " ".join(args.prompt)
    t0 = time.time()
    try:
        out = chat(q, system=args.system, model=args.model, max_tokens=args.max_tokens)
    except RuntimeError as e:
        _err(str(e))
        return 2
    print(out)
    print(f"\n[local-llm] model={args.model} 用时 {time.time() - t0:.1f}s", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
