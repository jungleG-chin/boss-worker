"""
local_llm_mcp.py —— 把本机 Ollama 暴露成 MCP 工具，让 WorkBuddy 能直接调用本地模型。

为什么需要它：
    boss-worker 那条路是「脚本编排器调本地模型」，但 WorkBuddy 在对话里想
    临时问一句、或给子 agent 派活时用不上它。本模块把 Ollama 的 OpenAI 兼容
    端点包成 MCP server，配置进 ~/.workbuddy/mcp.json 后，WorkBuddy 就会多出
    一组 local_llm_* 工具，可直接调用本地模型干活（零 API 费用）。

依赖：只��标准库 + urllib，零第三方包。Ollama 需已在本机运行。

启动方式（MCP 客户端会自动拉起）：
    python local_llm_mcp.py

可用工具：
    local_llm_list_models   列出本地已装模型
    local_llm_chat          对本地模型提问，拿回答
    local_llm_health        探活 + 看显存/服务状态
"""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request

OLLAMA_HOST = os.environ.get("OLLAMA_HOST", "http://127.0.0.1:11434")
DEFAULT_MODEL = os.environ.get("LOCAL_LLM_MODEL", "deepseek-r1:7b")

# ---- MCP 协议常量 ----
PROTOCOL_VERSION = "2024-11-05"


def _read_message():
    """从 stdin 读一条 JSON-RPC 消息（Content-Length 头分隔）。"""
    line = sys.stdin.buffer.readline()
    if not line:
        return None
    line = line.strip()
    if not line:
        return _read_message()
    # 兼容两种格式：Content-Length 头 或 裸 JSON 行
    if line.lower().startswith(b"content-length:"):
        length = int(line.split(b":", 1)[1].strip())
        while True:
            h = sys.stdin.buffer.readline().strip()
            if not h:
                break
        body = sys.stdin.buffer.read(length)
        return json.loads(body.decode("utf-8"))
    return json.loads(line.decode("utf-8"))


def _write_message(obj: dict) -> None:
    body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
    sys.stdout.buffer.write(f"Content-Length: {len(body)}\r\n\r\n".encode("ascii"))
    sys.stdout.buffer.write(body)
    sys.stdout.buffer.flush()


def _result(req_id, obj):
    _write_message({"jsonrpc": "2.0", "id": req_id, "result": obj})


def _error(req_id, code, message):
    _write_message({"jsonrpc": "2.0", "id": req_id,
                     "error": {"code": code, "message": message}})


# ---- Ollama 交互 ----
def _http_get(path: str, timeout: float = 10.0):
    with urllib.request.urlopen(f"{OLLAMA_HOST.rstrip('/')}{path}", timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def _chat(prompt: str, system: str, model: str, temperature: float,
          max_tokens: int, timeout: int):
    payload = {
        "model": model,
        "messages": ([{"role": "system", "content": system}] if system else []) +
                   [{"role": "user", "content": prompt}],
        "stream": False,
        "temperature": temperature,
        "options": {"num_predict": max_tokens},
    }
    req = urllib.request.Request(
        f"{OLLAMA_HOST.rstrip('/')}/v1/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", "Authorization": "Bearer ollama"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        data = json.loads(r.read().decode("utf-8"))
    return data["choices"][0]["message"]["content"].strip()


TOOLS = [
    {
        "name": "local_llm_chat",
        "description": (
            "调用本机 Ollama 上运行的免费开源模型（如 deepseek-r1:7b / deepseek-r1:1.5b）"
            "完成一次问答。零 API 费用、不联网。适合：格式转换、分类、抽取、翻译、"
            "写草稿、解释概念、生成简单代码。**不适合需要事实正确性的判断**——"
            "7B 蒸馏模型仍可能编造（如实测会把 TCP 三次握手说成「Threehanded 握手」）。"
            "重要结论必须用更强的模型或联网核验。"
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "prompt": {"type": "string", "description": "要问的问题或指令"},
                "system": {"type": "string", "description": "可选的 system 提示词"},
                "model": {"type": "string", "description": f"模型名（默认 {DEFAULT_MODEL}）"},
                "temperature": {"type": "number", "description": "采样温度，默认 0.7"},
                "max_tokens": {"type": "integer", "description": "最大生成 token，默认 2048"},
                "timeout": {"type": "integer", "description": "超时秒数，默认 600"},
            },
            "required": ["prompt"],
        },
    },
    {
        "name": "local_llm_list_models",
        "description": "列出本机 Ollama 已安装的免费本地模型（名称/大小/参数量/量化级别）。",
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "local_llm_health",
        "description": "检查本机 Ollama 服务是否运行、模型目录位置、当前常驻显存占用。",
        "inputSchema": {"type": "object", "properties": {}},
    },
]


def _call_tool(name: str, args: dict) -> str:
    if name == "local_llm_list_models":
        data = _http_get("/api/tags")
        rows = []
        for m in data.get("models", []):
            d = m.get("details", {})
            rows.append(f"- {m['name']} | {m.get('size',0)/1024/1024:.1f} MB | "
                        f"{d.get('parameter_size','')} | {d.get('quantization_level','')}")
        return "本地已安装模型:\n" + ("\n".join(rows) if rows else "(空)")

    if name == "local_llm_health":
        try:
            ver = _http_get("/api/version")
        except Exception as e:
            return (f"Ollama 未运行 ({OLLAMA_HOST}): {e}\n"
                    f'启动: set OLLAMA_MODELS=E:/models/本地/ollama && "E:\\software\\Ollama\\ollama.exe" serve')
        ps = _http_get("/api/ps")
        loaded = ps.get("models", [])
        lines = [f"服务: 运行中 @ {OLLAMA_HOST}", f"版本: {ver.get('version','?')}",
                 f"模型目录: E:/models/本地/ollama"]
        for m in loaded:
            lines.append(f"常驻: {m['name']} | 显存 {m.get('size_vram',0)/1024/1024:.0f} MB | "
                         f"上下文 {m.get('context_length','?')}")
        return "\n".join(lines)

    if name == "local_llm_chat":
        prompt = (args.get("prompt") or "").strip()
        if not prompt:
            return "错误: prompt 不能为空"
        model = args.get("model") or DEFAULT_MODEL
        out = _chat(prompt,
                    args.get("system", ""),
                    model,
                    float(args.get("temperature", 0.7)),
                    int(args.get("max_tokens", 2048)),
                    int(args.get("timeout", 600)))
        return out

    return f"未知工具: {name}"


def main() -> int:
    while True:
        try:
            msg = _read_message()
        except Exception:
            break
        if msg is None:
            break
        method = msg.get("method")
        req_id = msg.get("id")
        params = msg.get("params", {}) or {}

        if method == "initialize":
            _result(req_id, {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "local-llm", "version": "1.0.0"},
            })
        elif method == "notifications/initialized":
            continue
        elif method == "tools/list":
            _result(req_id, {"tools": TOOLS})
        elif method == "tools/call":
            name = params.get("name", "")
            args = params.get("arguments", {}) or {}
            try:
                text = _call_tool(name, args)
                _result(req_id, {"content": [{"type": "text", "text": text}], "isError": False})
            except urllib.error.HTTPError as e:
                body = e.read().decode("utf-8", errors="replace")[:400]
                _result(req_id, {"content": [{"type": "text",
                              "text": f"HTTP {e.code}: {body}"}], "isError": True})
            except Exception as e:
                _result(req_id, {"content": [{"type": "text",
                              "text": f"{type(e).__name__}: {e}"}], "isError": True})
        elif method == "ping":
            _result(req_id, {})
        elif req_id is not None:
            _error(req_id, -32601, f"method not found: {method}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
