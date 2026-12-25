"""客观 verifier：预置在工作区，不要修改。
覆盖 LRU 的核心语义：命中刷新、容量淘汰最久未使用。"""
import sys

sys.path.insert(0, ".")
from lru import LRUCache

c = LRUCache(2)
c.put(1, 1)
c.put(2, 2)
assert c.get(1) == 1, "基础读写失败"
c.put(3, 3)                 # 淘汰 key=2（1 刚被 get 过，是最近使用）
assert c.get(2) == -1, "淘汰的不是最久未使用的 key"
assert c.get(1) == 1, "错误淘汰了最近使用的 key"
assert c.get(3) == 3

c2 = LRUCache(1)
c2.put("a", 10)
c2.put("b", 20)
assert c2.get("a") == -1 and c2.get("b") == 20, "容量 1 的淘汰不正确"
print("CHECK OK")
