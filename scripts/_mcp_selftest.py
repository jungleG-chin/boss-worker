"""MCP server 协议自测（本地，不依赖 MCP 客户端库）。
用二进制模式收发，避免 text 模式下按字符读与 Content-Length 字节数不一致导致挂死。
"""
import json
import os
import subprocess
import sys

p = subprocess.Popen(
    [sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "local_llm_mcp.py")],
    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
)


def send(obj):
    body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
    p.stdin.write(b"Content-Length: %d\r\n\r\n" % len(body) + body)
    p.stdin.flush()


def recv():
    hdr = b""
    while True:
        line = p.stdout.readline()
        if not line:
            return None
        hdr += line
        if line in (b"\r\n", b"\n"):
            break
    n = 0
    for line in hdr.decode("ascii", "replace").splitlines():
        if line.lower().startswith("content-length:"):
            n = int(line.split(":", 1)[1].strip())
    if n == 0:
        raise RuntimeError(f"no Content-Length in header: {hdr!r}")
    return json.loads(p.stdout.read(n).decode("utf-8"))


send({"jsonrpc": "2.0", "id": 1, "method": "initialize",
      "params": {"protocolVersion": "2024-11-05", "capabilities": {},
                 "clientInfo": {"name": "selftest", "version": "1"}}})
r = recv()
print("INIT  ->", r["result"]["serverInfo"], "| proto", r["result"]["protocolVersion"])

send({"jsonrpc": "2.0", "method": "notifications/initialized"})
send({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
r = recv()
print("TOOLS ->", [t["name"] for t in r["result"]["tools"]])

send({"jsonrpc": "2.0", "id": 3, "method": "tools/call",
      "params": {"name": "local_llm_health", "arguments": {}}})
r = recv()
print("HEALTH->")
print(r["result"]["content"][0]["text"])

send({"jsonrpc": "2.0", "id": 4, "method": "tools/call",
      "params": {"name": "local_llm_list_models", "arguments": {}}})
r = recv()
print("LIST  ->")
print(r["result"]["content"][0]["text"])

send({"jsonrpc": "2.0", "id": 5, "method": "tools/call",
      "params": {"name": "local_llm_chat",
                 "arguments": {"prompt": "用一句话说明什么是二分查找",
                               "model": "deepseek-r1:7b", "max_tokens": 300}}})
r = recv()
print("CHAT  ->")
print(r["result"]["content"][0]["text"][:400])

p.terminate()
