写一个 parse_cards.py：把同目录下的 cards.md 解析成 cards.json。

具体要求：
1. cards.md 里每张卡以 `## ` 开头作为一个分块；
2. 每个分块抽 4 个字段：`missing` / `keyAnswer` / `thinking` / `images`，
   字段行形如 `- missing: xxx`，冒号后面是内容（可含中文冒号或英文冒号）；
3. 某个字段缺失时填空字符串 `""`，不要报错、不要丢掉这张卡；
4. 输出到同目录的 cards.json，是一个 JSON 数组，顺序与 md 一致，键名严格用上面四个英文键；
5. 只依赖标准库，不要联网，不要改命令行参数。

不要修改工作区里已有的 check.py（那是客观验收脚本）。
