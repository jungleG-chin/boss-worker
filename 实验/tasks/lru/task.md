写一个 lru.py，实现 LRUCache 类：
- `LRUCache(capacity)` 初始化容量
- `get(key)` 命中返回值并刷新为最近使用，未命中返回 -1
- `put(key, value)` 写入；容量满时淘汰**最久未使用**的键
不要修改工作区里已有的 check.py（那是客观验收脚本）。
