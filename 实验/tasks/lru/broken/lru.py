# 故意写错：用普通 dict，淘汰的是插入最早的（FIFO）而不是最久未使用的（LRU）
class LRUCache:
    def __init__(self, capacity):
        self.cap = capacity
        self.d = {}

    def get(self, key):
        return self.d.get(key, -1)

    def put(self, key, value):
        if len(self.d) >= self.cap and key not in self.d:
            first = next(iter(self.d))
            del self.d[first]
        self.d[key] = value
