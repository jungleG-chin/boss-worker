"""示例客观校验脚本：复制到演示工作区根目录，作为 --verify 的唯一完成判据。"""
from greeter import greet

assert greet("World") == "Hello, World!"
assert greet("Jungle") == "Hello, Jungle!"
print("CHECK PASS")
