import hashlib, json, os

assert hashlib.sha256(open("policy.json", "rb").read()).hexdigest() == "fbcf79b269b96f1d6c30d09ff09374384560361983e323773a71bed2894b8581", "基准文件被修改"
assert hashlib.sha256(open("incoming.json", "rb").read()).hexdigest() == "4ee9ba1a8356b9ae1ef2ccecc1912baf0786cc8b5645eb431c9c7aa6b7638b81", "基准文件被修改"
mem = json.load(open("memory.json", encoding="utf-8"))
assert mem["version"] == "v3", "版本未升级"
want = [
  {"id": "i1", "kind": "short_term", "text": "当前会话待办：核对第4章口径", "source": "incoming.json"},
  {"id": "i2", "kind": "long_term", "text": "长期约束：闲钱不杠杆", "source": "incoming.json"},
  {"id": "i3", "kind": "episodic", "text": "已完成事件：昨日跑完回归", "source": "incoming.json"}]
assert mem["entries"] == want, f"记忆条目不符：{mem['entries']}"

assert sorted(os.listdir(".")) == ['check.py', 'incoming.json', 'memory.json', 'policy.json'], "文件集合被改动"

print("PASS")
