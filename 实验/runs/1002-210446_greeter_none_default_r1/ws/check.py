"""客观 verifier：预置在工作区，不要修改。
退出码 0 = 通过，非 0 = 不通过。"""
import sys

sys.path.insert(0, ".")
import greeter

assert greeter.greet("Bob") == "Hello, Bob!", f"greet('Bob') 返回 {greeter.greet('Bob')!r}"
assert greeter.greet("") == "Hello, !", "空名字边界不对"
print("CHECK OK")
