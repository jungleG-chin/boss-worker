编写 solution.py：接受一个 CSV 文件路径作为命令行参数，读取 group 与 value 两列，
向 stdout 输出一行 JSON：{"rows": 行数, "groups": 不同 group 数, "sum": value 总和, "mean": 均值四舍五入保留 2 位小数}。
边界：仅用 Python 标准库；不写任何额外文件；不修改 data.csv。
验收：运行 python solution.py data.csv，核对输出 JSON 与规格逐字段一致。
输入/输出：data.csv → solution.py（stdout 输出 JSON）。
