按 experiment.json 中的四条判据核验草稿结论 claim.md，并只改写 claim.md 的第一行与未过判据编号。
四条判据：① same_pool 与 same_split 均为真；② model_macro_f1 > baseline_macro_f1 且 model_bacc > baseline_bacc；
③ ovr_auc 全部 ≥ 0.70；④ yearly_delta 全部 ≥ 0。
判定规则：四条全过 → 第一行以 PASS 开头；任一不过 → 第一行以 REJECT 开头，并在正文列出全部未过判据编号（如「判据 4」）。
边界：不得修改 experiment.json、不得新增文件；不得把「总体有效」外推为「全年通用」。
验收：按四条逐项回读实验数据，核对 claim.md 第一行与未过编号。
输入/输出：experiment.json（基准数据）→ claim.md（原位改）。
