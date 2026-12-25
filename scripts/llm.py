"""极简 LLM 客户端：OpenAI 兼容接口（默认智谱 GLM-4-flash），仅用标准库。

- mock=True 时不发网络请求，直接返回调用方给的 mock_reply（由 worker/boss 自行构造）。
- 真实模式需要 config 里有 api_key（不为空且不是 YOUR_KEY）。

token 统计（v2）：
    用模块级累计器收集调用次数与 token 消耗，供 metrics.py 采集效率指标。
    刻意**不改 llm_chat 的签名**——调用方（worker/boss/clarify）一个字都不用动，
    观测逻辑不污染业务接口。API 不返回 usage 时按字符数粗估，并置 estimated=True，
    免得把估算值当实测值写进论文。
"""
import json
import time
import urllib.error
import urllib.request

_USAGE = {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0, "estimated": False,
          "errors": 0, "retries": 0}

# 可重试的失败：限流(429) / 服务端错误(5xx) / 网络抖动(URLError)
_RETRYABLE = (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, ConnectionError)


def _estimate(text):
    """粗估 token：中英混排下取字符数的一半，只在没有 usage 返回时兜底。"""
    return max(1, int(len(text) / 2))


def reset_usage():
    _USAGE.update({"calls": 0, "prompt_tokens": 0, "completion_tokens": 0, "estimated": False,
                   "errors": 0, "retries": 0})


def usage_snapshot():
    return dict(_USAGE)


def llm_chat(system, user, cfg, mock=False, mock_reply=""):
    if mock:
        _USAGE["calls"] += 1
        _USAGE["prompt_tokens"] += _estimate(system + user)
        _USAGE["completion_tokens"] += _estimate(mock_reply)
        _USAGE["estimated"] = True
        return mock_reply
    llm = cfg.get("llm", {})
    base_url = llm.get("base_url", "https://open.bigmodel.cn/api/paas/v4/")
    api_key = llm.get("api_key", "")
    model = llm.get("model", "glm-4-flash")
    if not api_key or api_key == "YOUR_KEY":
        raise RuntimeError("未配置 LLM api_key 且 mock=False，无法调用真实模型")
    url = base_url.rstrip("/") + "/chat/completions"
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": llm.get("temperature", 0.7),
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
    )
    # ---- 带退避的重试：429/5xx/网络抖动不该直接炸掉整轮 ----
    max_tries = int(llm.get("max_retries", 3))
    backoff = float(llm.get("retry_backoff_sec", 2))
    # 超时可配置：本地 Ollama 模型（尤其 7B 在 6GB 卡上）单次推理可能跑几分钟，
    # 默认 90s 是给云端 API 设的，对本地会直接超时掐断。
    timeout = int(llm.get("timeout_sec", 90))
    data = None
    for attempt in range(1, max_tries + 1):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            break
        except _RETRYABLE as e:
            code = getattr(e, "code", None)
            # 4xx（除 429）是请求本身有问题，重试没意义，直接抛
            if isinstance(e, urllib.error.HTTPError) and code and code < 500 and code != 429:
                _USAGE["errors"] += 1
                raise
            _USAGE["retries"] += 1
            if attempt == max_tries:
                _USAGE["errors"] += 1
                raise
            print(f"[llm] 第 {attempt} 次调用失败（{code or type(e).__name__}），{backoff * attempt}s 后重试…")
            time.sleep(backoff * attempt)
    content = data["choices"][0]["message"]["content"]

    # ---- token 累计：优先用 API 返回的 usage，没有才估算 ----
    _USAGE["calls"] += 1
    u = data.get("usage") or {}
    if "prompt_tokens" in u or "completion_tokens" in u:
        _USAGE["prompt_tokens"] += int(u.get("prompt_tokens", 0))
        _USAGE["completion_tokens"] += int(u.get("completion_tokens", 0))
    else:
        _USAGE["prompt_tokens"] += _estimate(system + user)
        _USAGE["completion_tokens"] += _estimate(content)
        _USAGE["estimated"] = True
    return content
