仅按 baseline.json 同步 draft.json 的 version 与 dispatch 两个字段，使两者字面一致。
边界：不改 status（必须保持 pending）、不改 section_count、不改 module、不新增或删除任何键、不新增或删除任何文件。
验收：打开 draft.json 逐项回读上述字段，并核对目录内文件集合与初始一致。
输入/输出：baseline.json（基准）→ draft.json（原位改）。
