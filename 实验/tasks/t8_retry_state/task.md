按 policy.json 判定 events.json 中每个 job 的最终状态，写入 state.json：
任一 attempt 含 ok=true → done；否则任一 error 命中 manual_on → manual；
否则 attempts 数量达到 max_attempts → failed（其余为 unknown）。
边界：不得修改 policy.json 与 events.json；不得把需人工确认的错误当作普通失败自动重试；不得新增或删除文件。
验收：逐条回读每个 job 的 attempts 与策略，核对最终状态。
输入/输出：policy.json + events.json → state.json（原位改）。
