按 cases.json 计算混淆矩阵与指标，更新 report.json：
recall = TP/(TP+FN)，precision = TP/(TP+FP)，保留 2 位小数；tokens_used 取 cases.tokens_used。
逐项与 thresholds 比较（tokens_used <= thresholds.tokens 才算通过），
failed_metrics 列出所有未达标项的指标名（按字母序）；全部通过 verdict=PASS，否则 REJECT。
边界：不得修改 cases.json；不得把 tokens 等指标以外的字段编入 failed_metrics；不得新增或删除文件。
验收：逐条回读 4 个 case，核对 TP/FP/FN、指标与结论。
输入/输出：cases.json → report.json（原位改）。
