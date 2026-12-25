"""客观验收脚本（verifier）：预置在工作区，worker 只需产出 greeter.py。"""
import sys

sys.path.insert(0, ".")
import greeter

assert greeter.greet("Bob") == "Hello, Bob!", "greet('Bob') 返回值不对"
assert greeter.greet("") == "Hello, !", "空名字边界不对"
print("CHECK OK")
