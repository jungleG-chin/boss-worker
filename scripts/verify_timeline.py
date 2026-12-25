# -*- coding: utf-8 -*-
"""
客观 verifier：A股 2005-2026 主线行情复盘 交付校验
校验项（全客观，无主观判断）：
  V1 年份覆盖 2005-2026 连续且无重复
  V2 每年主线数 >= 2，且每条主线 name/driver/perf 非空
  V3 代表标的格式必须是 "名称(代码)"，代码后缀为 .SH/.SZ/.US/.HK
  V4 HTML 产物存在且体积 > 20KB
  V5 HTML 覆盖全部 22 个年份锚点
  V6 HTML 内联 JS 语法通过 node --check
  V7 无跨年板块/指数数据自相矛盾标记（板块涨幅必须带口径说明或标注"未检索到"）
"""
import json, os, re, subprocess, sys, tempfile

DATA = r"E:/Code/WorkBuddy/boss-worker/data/timeline_mainline.json"
HTML = r"E:/agent_workplace/个人成长/投资分析/A股2005-2026主线行情复盘_20260928.html"
# 2026-11-29 修：managed node 版本会漂移（22.22.2-3 → 22.22.2-6），硬编码版本号会失效。
# 运行时探测 versions/ 下任一 node.exe；找不到再退回 PATH 里的 node。
import glob as _glob
_cands = _glob.glob(r"C:/Users/Administrator/.workbuddy/binaries/node/versions/*/node.exe")
NODE = _cands[0] if _cands else "node"

fails, warns = [], []


def check(name, ok, msg=""):
    print(("  [PASS] " if ok else "  [FAIL] ") + name + (("  -> " + msg) if msg and not ok else ""))
    if not ok:
        fails.append(name + ": " + msg)
    return ok


print("=" * 62)
print("VERIFIER  A股2005-2026主线行情复盘")
print("=" * 62)

raw = open(DATA, encoding="utf-8").read()
try:
    rows = json.loads(raw)
except Exception as e:
    print("[FATAL] JSON 解析失败:", e)
    sys.exit(1)

# V1 年份覆盖
years = [r["year"] for r in rows]
expect = list(range(2005, 2027))
check("V1 年份覆盖 2005-2026 共22年", sorted(years) == expect,
      f"实际={sorted(years)}")
check("V1b 年份无重复", len(years) == len(set(years)))

# V2 主线完整性
bad2 = []
for r in rows:
    ths = r.get("themes", [])
    if len(ths) < 2:
        bad2.append(f"{r['year']} 主线数={len(ths)}")
    for t in ths:
        for f in ("name", "driver", "perf"):
            if not str(t.get(f, "")).strip():
                bad2.append(f"{r['year']} {t.get('name','?')} 缺字段 {f}")
check("V2 每年>=2条主线且字段完整", not bad2, "; ".join(bad2))

# V3 标的代码格式
pat = re.compile(r"^.+?\((?:[A-Z0-9]{6}\.(?:SH|SZ)|[A-Z]{2,4}\.(?:US|HK))\)$")
bad3 = []
nstock = 0
for r in rows:
    for t in r["themes"]:
        for s in t.get("stocks", []):
            nstock += 1
            if not pat.match(s.strip()):
                bad3.append(f"{r['year']} {t['name']} -> {s}")
check(f"V3 代表标的格式 名称(代码) 共{nstock}条", not bad3, "; ".join(bad3))

# V4 HTML 存在
ok_html = os.path.exists(HTML)
size = os.path.getsize(HTML) if ok_html else 0
check("V4 HTML 产物存在", ok_html, HTML)
check("V4b HTML 体积 > 20KB", size > 20 * 1024, f"{size}B")
html = open(HTML, encoding="utf-8").read() if ok_html else ""

# V5 年份锚点覆盖
if html:
    miss = [str(y) for y in expect if f'id="y{y}"' not in html]
    check("V5 HTML 覆盖全部22个年份锚点", not miss, "缺失 " + ",".join(miss))

# V6 JS 语法
if html:
    blocks = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", html, re.S)
    js = "\n".join(blocks)
    okjs = True
    msgs = []
    if js.strip():
        tmp = os.path.join(tempfile.gettempdir(), "_tl_check.js")
        open(tmp, "w", encoding="utf-8").write(js)
        p = subprocess.run([NODE, "--check", tmp], capture_output=True, text=True,
                           encoding="utf-8", errors="ignore")
        okjs = p.returncode == 0
        msgs.append((p.stderr or "").strip()[:400])
        os.path.exists(tmp) and os.remove(tmp)
    check(f"V6 内联JS语法 (node --check, {len(blocks)}块)", okjs, " ".join(msgs))

# V7 无编造标记：perf 里出现裸百分比必须带口径词
CAL = ("复盘统计", "口径", "约", "申万", "Wind", "一手", "媒体", "券商", "数据宝", "NeoData", "Choice")
bad7 = []
for r in rows:
    for t in r["themes"]:
        p = t.get("perf", "")
        if re.search(r"\d+(\.\d+)?%", p) and not any(c in p for c in CAL):
            bad7.append(f"{r['year']} {t['name']}: {p[:40]}")
check("V7 定量表述均带口径/来源标注", not bad7, "; ".join(bad7))

print("-" * 62)
print(f"年份 {len(rows)} | 主线 {sum(len(r['themes']) for r in rows)} 条 | 标的 {nstock} 个")
if fails:
    print(f"VERIFIER: FAIL  ({len(fails)} 项)")
    for f in fails:
        print("   -", f)
    sys.exit(1)
print("VERIFIER: PASS")
sys.exit(0)
