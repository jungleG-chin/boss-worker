# -*- coding: utf-8 -*-
"""由 timeline_mainline.json 生成 A股2005-2026主线行情复盘 HTML 研报"""
import json, os, html as H

DATA = r"E:/Code/WorkBuddy/boss-worker/data/timeline_mainline.json"
OUT = r"E:/agent_workplace/个人成长/投资分析/A股2005-2026主线行情复盘_20260928.html"

rows = json.load(open(DATA, encoding="utf-8"))

FAMILY = {
    "周期资源": "#b8801a", "金融地产": "#2b5cff", "消费医药": "#1a9d5c",
    "科技TMT": "#7c4dff", "新能源": "#00a3a3", "主题概念": "#e8703a",
}
FAMS = list(FAMILY)

PH_BANDS = [
    (2005, 2007, "股改大牛市"), (2008, 2008, "金融危机"), (2009, 2010, "四万亿反弹"),
    (2011, 2013, "熊市·结构分化"), (2014, 2015, "杠杆牛与股灾"), (2016, 2017, "供改·价值蓝筹"),
    (2018, 2018, "去杠杆熊市"), (2019, 2021, "核心资产·科技·新能源"), (2022, 2022, "通胀熊市"),
    (2023, 2024, "题材大年"), (2025, 2026, "科技+资源双轮"),
]


def num(v):
    try:
        return float(str(v).replace("%", "").replace("+", "").replace("约", "").strip())
    except Exception:
        return None


years = [r["year"] for r in rows]
idx = [num(r["index_sh"]) for r in rows]
fam_cnt = {f: [] for f in FAMS}
for r in rows:
    c = {f: 0 for f in FAMS}
    for t in r["themes"]:
        c[t.get("family", "主题概念")] = c.get(t.get("family", "主题概念"), 0) + 1
    for f in FAMS:
        fam_cnt[f].append(c[f])

total_themes = sum(len(r["themes"]) for r in rows)
n_stock = sum(len(t.get("stocks", [])) for r in rows for t in r["themes"])
# 家族总出现次数
fam_total = {f: sum(fam_cnt[f]) for f in FAMS}
fam_rank = sorted(fam_total.items(), key=lambda x: -x[1])

mark_area = []
for a, b, name in PH_BANDS:
    mark_area.append([{"xAxis": str(a), "itemStyle": {"color": "rgba(43,92,255,.05)"},
                       "label": {"show": True, "formatter": name, "fontSize": 10,
                                 "color": "#7b8494", "position": "insideTop"}},
                      {"xAxis": str(b)}])


def esc(s):
    return H.escape(str(s))


# ---------- 逐年卡片 ----------
cards = []
for r in rows:
    y = r["year"]
    v = num(r["index_sh"])
    cls = "up" if (v is not None and v >= 0) else "down"
    sign = ("+" if (v is not None and v >= 0) else "") + (f"{v:.2f}" if v is not None else "—")
    trs = []
    for t in r["themes"]:
        fam = t.get("family", "主题概念")
        col = FAMILY.get(fam, "#888")
        st = "、".join(f'<span class="sk">{esc(s)}</span>' for s in t.get("stocks", [])) or '<span class="muted">未列（代码未核验）</span>'
        trs.append(
            f'<tr><td class="tn"><b>{esc(t["name"])}</b><br>'
            f'<span class="tag" style="background:{col}1a;color:{col};border-color:{col}55">{esc(fam)}</span></td>'
            f'<td>{esc(t["driver"])}</td><td>{st}</td><td class="pf">{esc(t["perf"])}</td></tr>')
    cards.append(f'''
<section class="yr" id="y{y}">
  <div class="yhead"><div class="ynum">{y}</div>
    <div class="ymeta"><div class="yidx {cls}">上证 {esc(r["index_sh"])}</div>
      <div class="yphase">{esc(r["phase"])}</div></div></div>
  <p class="ymkt">{esc(r["market"])}</p>
  <table class="tt"><thead><tr><th style="width:20%">主线板块</th><th style="width:31%">驱动逻辑</th>
    <th style="width:22%">代表标的</th><th style="width:27%">当年表现（口径见来源）</th></tr></thead>
    <tbody>{"".join(trs)}</tbody></table>
  <div class="src">来源：{esc(r["source"])}</div>
</section>''')

# ---------- 规律 ----------
RULES = [
    ("主线 = 「新增资金」×「政策新词」的交集",
     "2006-07 股改+汇改（储蓄搬家/外资）→ 金融+资源；2009 四万亿信贷 → 周期+汽车家电；"
     "2014-15 两融配资杠杆 → 券商+互联网+；2019-21 外资与公募（核心资产）→ 白酒+新能源；"
     "2024-25 ETF被动资金+全球AI资本开支 → 红利+算力。<b>找主线先找钱从哪来、政策新词是什么。</b>"),
    ("主线寿命 2-3 年，第 3 年大概率是崩塌年",
     "白酒 2019-2021 三年极致 → 2022 崩；锂电光伏 2020-2021 两年 → 2022 起连跌三年；"
     "算力硬件 2023、2025 两段 → 2026 正在验证第 3 段。<b>一个板块连涨两年后，第三年要按「兑现」而非「加仓」来对待。</b>"),
    ("熊市抗跌品种 ≠ 下一轮牛市主线（最容易被误用的一条）",
     "2011 熊市银行防御最强 → 2012 主线变成地产与金改；2018 熊市银行/食品饮料最抗跌 → 2019 主线变成半导体与猪周期；"
     "2022 熊市煤炭唯一正收益 → 2023 主线变成 AI 算力。"),
    ("「涨价」是 22 年最硬的基本面催化",
     "2006 大宗、2009 煤价、2017 环保限产涨价、2021 锂盐与硅料、2022 煤炭、2025 金银铜、2026 存储/MLCC/钨。"
     "<b>凡是能验证到「产品提价且供不应求」的环节，几乎必然产生一轮主线。</b>"),
    ("每年政府工作报告/五年规划的新词，大概率是当年主线",
     "股改→一带一路→供给侧改革→互联网+→碳中和/3060→中特估→新质生产力→人工智能+。"
     "题材命名的政治层级越高，行情持续时间越长。"),
    ("2013 与 2023-2026 是两段「指数不涨、个股翻倍」的极致结构市",
     "2013 沪指 -6.75% 但创业板指 +82.73%、手游股 4 倍；2026 沪指 YTD -3.66% 但 PCB/元件/半导体设备"
     "年初至 9·23 分别 +107.51%/+96.49%/+87.07%。<b>指数收益与板块收益可以完全脱钩。</b>"),
]

NOW = [
    ("上半年科技硬件普涨，7 月起三次回撤",
     "5-6 月电子通信轮番领涨，创业板指年内高点 +36.49%（6/25）、科创50 一度 +64.25%；"
     "7 月杠杆资金出清与海外 AI 叙事动摇引发剧烈回撤，8 月修复后再度走弱，9·28 算力硬件全链崩盘。"),
    ("9·28 单日：算力硬件全链崩塌、高低切换完成",
     "沪指 -1.67% 失守 3850，创业板指 -4.53%；CPO -7.36%、PCB 近 -7%；"
     "电子主力净流出超 315 亿、通信超 168 亿；全市场仅 898 只上涨、红盘率 16%。"
     "逆势的是汽车整车（华为智行）、生猪养殖、小家电与高股息。"),
    ("存储涨价斜率已明显收敛（不是见顶，但弹性下降）",
     "Q2 DRAM 合约价 +58~63%、NAND +70%；Q3 LPDDR4X 环比仅 +7%、LPDDR5X 收窄至 +3%。"
     "服务器 DRAM / 企业级 SSD / HBM 仍坚挺，新增产能最早 2027H2 释放。"),
    ("三道门槛决定科技能否重回主线",
     "10 年期美债能否回落至 4.8% 以下、KOSPI 能否站稳 7000 点、A 股成交能否回到 2 万亿以上。"
     "当前成交连续低于 2 万亿、融资余额减少、公募增量不足——<b>产业景气未破，增量资金缺位。</b>"),
    ("9·24 行情两周年：指数大涨，但个股分化极致",
     "截至 2026-09-24：上证累计 +41.45%，创业板指 +114.89%，科创综指 +152.03%，A 股总市值 115.59 万亿（+约 45 万亿）。"
     "但 2026 年以来全 A 个股涨跌幅中位数为 <b class=\"down\">-12.4%</b>——指数牛市、个股难赚。"),
]

JS = """
const years = %s;
const idx = %s;
const fams = %s;
const famCnt = %s;
const famColors = %s;
const bands = %s;
const C = getComputedStyle(document.documentElement);
function mk(id, opt){ const el=document.getElementById(id); if(!el) return; const c=echarts.init(el); c.setOption(opt); window.addEventListener('resize',()=>c.resize()); }

mk('c1', {
  tooltip:{trigger:'axis', valueFormatter:v=>(v>0?'+':'')+v.toFixed(2)+'%%'},
  grid:{left:48,right:18,top:44,bottom:44},
  xAxis:{type:'category',data:years,axisLabel:{fontSize:10,interval:0,rotate:45,color:'#7b8494'},
         axisLine:{lineStyle:{color:'#e3e7ee'}}},
  yAxis:{type:'value',name:'上证指数年度涨跌幅 %%',nameTextStyle:{fontSize:11,color:'#7b8494'},
         axisLabel:{formatter:'{value}%%',fontSize:11,color:'#7b8494'},splitLine:{lineStyle:{color:'#eef1f6'}}},
  series:[{type:'bar',data:idx.map(v=>({value:v,itemStyle:{color:v>=0?'#d63a2f':'#1a9d5c',borderRadius:v>=0?[3,3,0,0]:[0,0,3,3]}})),
           barMaxWidth:22,
           markLine:{silent:true,symbol:'none',data:[{yAxis:0}],lineStyle:{color:'#c3cad6',type:'solid'},label:{show:false}}}]
});

mk('c2', {
  tooltip:{trigger:'axis',axisPointer:{type:'shadow'}},
  legend:{data:fams,top:4,textStyle:{fontSize:11,color:'#4a5261'},itemWidth:12,itemHeight:8},
  grid:{left:48,right:18,top:44,bottom:44},
  xAxis:{type:'category',data:years,axisLabel:{fontSize:10,interval:0,rotate:45,color:'#7b8494'},axisLine:{lineStyle:{color:'#e3e7ee'}}},
  yAxis:{type:'value',name:'当年主线条数',nameTextStyle:{fontSize:11,color:'#7b8494'},minInterval:1,
         axisLabel:{fontSize:11,color:'#7b8494'},splitLine:{lineStyle:{color:'#eef1f6'}}},
  series: fams.map((f,i)=>({name:f,type:'bar',stack:'a',barMaxWidth:22,
           itemStyle:{color:famColors[i]},data:famCnt[i]}))
});

mk('c3', {
  tooltip:{trigger:'axis', valueFormatter:v=>(v>0?'+':'')+v.toFixed(2)+'%%'},
  grid:{left:48,right:18,top:30,bottom:44},
  xAxis:{type:'category',data:years,boundaryGap:false,axisLabel:{fontSize:10,interval:0,rotate:45,color:'#7b8494'},axisLine:{lineStyle:{color:'#e3e7ee'}}},
  yAxis:{type:'value',name:'上证年度涨跌幅 %%',nameTextStyle:{fontSize:11,color:'#7b8494'},axisLabel:{formatter:'{value}%%',fontSize:11,color:'#7b8494'},splitLine:{lineStyle:{color:'#eef1f6'}}},
  series:[{type:'line',data:idx,smooth:true,symbol:'circle',symbolSize:5,
    lineStyle:{width:2,color:'#2b5cff'},itemStyle:{color:'#2b5cff'},
    areaStyle:{color:new echarts.graphic.LinearGradient(0,0,0,1,[{offset:0,color:'rgba(43,92,255,.22)'},{offset:1,color:'rgba(43,92,255,.02)'}])},
    markArea:{silent:true,data:bands}}]
});

mk('c4', {
  tooltip:{trigger:'item',formatter:'{b}: {c} 条'},
  series:[{type:'pie',radius:['42%%','70%%'],center:['50%%','54%%'],
    data:fams.map((f,i)=>({name:f,value:famTotal[f],itemStyle:{color:famColors[i]}})),
    label:{fontSize:11,color:'#4a5261',formatter:'{b}\\n{c}条'},
    labelLine:{length:8,length2:8}}]
});
""" % (json.dumps(years, ensure_ascii=False), json.dumps(idx), json.dumps(FAMS, ensure_ascii=False),
       json.dumps([fam_cnt[f] for f in FAMS]), json.dumps([FAMILY[f] for f in FAMS]),
       json.dumps(mark_area, ensure_ascii=False))

JS = JS.replace("const famTotal = null;", "")
JS = "const famTotal = %s;\n" % json.dumps(fam_total, ensure_ascii=False) + JS

HTML = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>A股 2005-2026 主线行情复盘 · 逐年板块梳理</title>
<script src="https://cdn.jsdelivr.net/npm/echarts@5/dist/echarts.min.js"></script>
<style>
  :root{{--bg:#f7f8fa;--card:#fff;--ink:#1c2027;--ink2:#4a5261;--ink3:#7b8494;--line:#e3e7ee;
    --up:#d63a2f;--down:#1a9d5c;--accent:#2b5cff;--warn:#b8801a;--soft:#eef2fb;}}
  *{{box-sizing:border-box;}}
  body{{margin:0;background:var(--bg);color:var(--ink);line-height:1.7;font-size:15px;
    font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;}}
  .wrap{{max-width:1180px;margin:0 auto;padding:28px 20px 60px;}}
  h1{{font-size:26px;margin:0 0 6px;letter-spacing:-.3px;}}
  .sub{{color:var(--ink3);font-size:13px;margin-bottom:22px;}}
  h2{{font-size:19px;margin:34px 0 12px;padding-left:11px;border-left:4px solid var(--accent);}}
  h3{{font-size:15.5px;margin:20px 0 8px;}}
  .card{{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:18px 20px;margin-bottom:14px;}}
  .tldr{{background:linear-gradient(180deg,#fff 0%,#f4f7ff 100%);border:1px solid #cdd9f5;}}
  .grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:12px;}}
  .kpi{{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:14px 16px;}}
  .kpi .lab{{font-size:12.5px;color:var(--ink3);}}
  .kpi .val{{font-size:22px;font-weight:700;margin:4px 0 2px;}}
  .kpi .note{{font-size:12px;color:var(--ink3);}}
  .up{{color:var(--up);}} .down{{color:var(--down);}} .warn{{color:var(--warn);}} .muted{{color:var(--ink3);}}
  table{{width:100%;border-collapse:collapse;font-size:13.5px;margin:10px 0;}}
  th,td{{border:1px solid var(--line);padding:8px 10px;text-align:left;vertical-align:top;}}
  th{{background:#f4f6fa;font-weight:600;color:var(--ink2);}}
  .chart{{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px 8px;margin-bottom:14px;}}
  .yr{{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:16px 18px;margin-bottom:14px;}}
  .yhead{{display:flex;align-items:baseline;gap:14px;flex-wrap:wrap;}}
  .ynum{{font-size:24px;font-weight:800;letter-spacing:-.5px;}}
  .ymeta{{display:flex;gap:12px;align-items:baseline;flex-wrap:wrap;}}
  .yidx{{font-size:15px;font-weight:700;}}
  .yphase{{font-size:12.5px;color:var(--ink3);background:var(--soft);padding:2px 9px;border-radius:20px;}}
  .ymkt{{margin:6px 0 10px;font-size:13.5px;color:var(--ink2);}}
  .tn b{{font-size:13.5px;}}
  .tag{{display:inline-block;font-size:11px;padding:1px 7px;border:1px solid;border-radius:20px;margin-top:5px;}}
  .sk{{display:inline-block;font-size:12px;background:#f4f6fa;border:1px solid var(--line);
    border-radius:4px;padding:1px 6px;margin:2px 3px 2px 0;white-space:nowrap;}}
  .pf{{font-size:12.5px;color:var(--ink2);}}
  .src{{font-size:11.5px;color:var(--ink3);border-top:1px dashed var(--line);padding-top:7px;margin-top:8px;}}
  .rule{{background:var(--card);border:1px solid var(--line);border-left:4px solid var(--warn);
    border-radius:8px;padding:12px 16px;margin-bottom:10px;}}
  .rule b.t{{font-size:14.5px;color:var(--ink);}}
  .rule p{{margin:5px 0 0;font-size:13.5px;color:var(--ink2);}}
  ol{{padding-left:20px;}} li{{margin-bottom:7px;font-size:13.8px;color:var(--ink2);}}
  .disc{{font-size:12px;color:var(--ink3);border-top:1px solid var(--line);margin-top:32px;padding-top:14px;}}
  .nowbox{{background:#fff8f0;border:1px solid #f0d8b8;border-radius:10px;padding:16px 20px;}}
</style>
</head>
<body><div class="wrap">

<h1>A股 2005–2026 主线行情复盘</h1>
<div class="sub">22 个年份 · {total_themes} 条主线 · {n_stock} 个代表标的（均带代码） · 数据截至 2026-09-28 · boss-worker 架构产出</div>

<div class="card tldr">
  <h3 style="margin-top:0">一句话结论</h3>
  <p style="margin:0;font-size:14.5px">
  A股 22 年间共经历 <b>11 个阶段</b>，每年主线几乎都可以还原成
  <b class="up">「当年新增的那笔钱」</b> 与 <b class="up">「政策文件里的那个新词」</b> 的交集；
  主线平均寿命 <b>2–3 年</b>，而<b>熊市里最抗跌的品种，从来不是下一轮牛市的领涨板块</b>——
  这是复盘里最反直觉、也最有用的一条。
  当前（2026-09-28）正处在 2025 年启动的「科技+资源双轮」的<b class="warn">第 2 年高位去杠杆阶段</b>：
  产业景气未破，但增量资金缺位。
  </p>
</div>

<div class="grid" style="margin-bottom:16px">
  <div class="kpi"><div class="lab">覆盖年份</div><div class="val">22 <span style="font-size:14px;color:var(--ink3)">年</span></div><div class="note">2005 – 2026（2026 为 YTD）</div></div>
  <div class="kpi"><div class="lab">收录主线</div><div class="val">{total_themes} <span style="font-size:14px;color:var(--ink3)">条</span></div><div class="note">平均每年 {total_themes/len(rows):.1f} 条</div></div>
  <div class="kpi"><div class="lab">出镜最多的板块家族</div><div class="val" style="font-size:19px">{esc(fam_rank[0][0])}</div><div class="note">{fam_rank[0][1]} 次 / 次之 {esc(fam_rank[1][0])} {fam_rank[1][1]} 次</div></div>
  <div class="kpi"><div class="lab">2026 当前位置</div><div class="val down">高位回撤</div><div class="note">沪指 YTD -3.66%，仅科创50 +15.76%</div></div>
</div>

<h2>一、22 年指数与主线全景</h2>
<div class="chart"><div id="c1" style="height:340px"></div></div>
<p class="muted" style="font-size:12.5px;margin:-6px 0 16px">
上证指数年度涨跌幅：<span class="up">红=上涨</span> / <span class="down">绿=下跌</span>。
2014 年 +52.87% 取自上交所公告（一手）；2015 年口径为「约 +10%」；2026 年为 1/1–9/28 年内累计。
</p>

<div class="chart"><div id="c3" style="height:320px"></div></div>
<p class="muted" style="font-size:12.5px;margin:-6px 0 16px">
阶段划分（背景色带）：股改大牛市 → 金融危机 → 四万亿反弹 → 熊市结构分化 → 杠杆牛与股灾 →
供改价值蓝筹 → 去杠杆熊市 → 核心资产·科技·新能源 → 通胀熊市 → 题材大年 → 科技+资源双轮。
</p>

<div class="chart"><div id="c2" style="height:360px"></div></div>
<p class="muted" style="font-size:12.5px;margin:-6px 0 16px">
每年主线的「板块家族」堆叠：可以看到主线从 <b>周期资源</b>（2005-2011）主导，
逐步让位给 <b>科技TMT</b>（2013 起）与 <b>新能源</b>（2020-2022）的过程。
</p>

<div class="chart"><div id="c4" style="height:300px"></div></div>

<h2>二、2026 年当前：主线正在被打断</h2>
<div class="card nowbox">
{"".join(f'<h3>{esc(a)}</h3><p style="font-size:13.6px;color:var(--ink2);margin:0 0 10px">{b}</p>' for a, b in NOW)}
</div>

<h2>三、逐年主线明细（2005 → 2026）</h2>
{"".join(cards)}

<h2>四、22 年复盘提炼的 6 条规律</h2>
{"".join(f'<div class="rule"><b class="t">{i}. {esc(a)}</b><p>{b}</p></div>' for i, (a, b) in enumerate(RULES, 1))}

<h2>五、怎么用这份复盘（给你的下一步）</h2>
<div class="card">
<ol>
<li><b>先定「钱从哪来」再定板块。</b>下一轮如果仍是政策驱动、居民存款搬家 + ETF 被动资金主导，
则主线大概率延续「红利底仓 + 科技弹性」的哑铃结构；若是外资回流主导，则重演核心资产。</li>
<li><b>盯政策新词，不要盯旧主线。</b>过去 22 年每一轮的主线词都能在政策文件里找到出处
（股改 / 一带一路 / 供给侧改革 / 互联网+ / 碳中和 / 中特估 / 新质生产力 / 人工智能+）。</li>
<li><b>一个板块连涨两年，第三年按「兑现」对待。</b>白酒（19-21）、锂电光伏（20-21）、
算力硬件（23、25）都验证过这条。</li>
<li><b>和你上一份「健康 × AI应用」研报的交叉验证：</b>2026 年 9 月资金高低切的方向恰好是
AI 应用、传媒、低位消费——但这属于<b>避险套利而非主线确立</b>；AI 应用的付费方仍是 B 端企业，
健康消费侧的医美/体检/保健品 2026H1 利润集体下滑，两条逻辑目前都还没拿到业绩验证。</li>
<li><b>时间窗口提醒：</b>你计划的抄底窗口在 2029-30 美债危机前后。健康与 AI 应用若兑现，
大概率在 2027 年前后——正好落在下行区间内，需用「左侧分批 + 分档止损」而非一次性建仓。</li>
</ol>
</div>

<div class="disc">
<b>数据来源与口径说明：</b>指数年度涨跌幅与板块涨跌幅来自券商复盘研报、交易所公告、
Wind/Choice 统计与财经媒体报道，已按「一手 / 非一手」逐年标注；标注为「非一手」的百分比
（如 2007 年有色 +1267%、2009 年煤炭 +203.5%）为复盘文章转述，<b>未经原始文件核实，引用前请核对原文</b>。
代表标的股票代码已按各年上市时间核对，未核代码的板块一律不列标的。2026 年为进行中年份，
数据截至 2026-09-28。<br><br>
<b>免责声明：</b>本文件为历史行情复盘与方法论整理，<b>不构成任何投资建议</b>，不预测市场、不推荐个股。
所有结论均为对已发生事实的归纳，历史规律不代表未来表现。投资有风险，决策需自主判断。
</div>

</div>
<script>
{JS}
</script>
</body></html>"""

os.makedirs(os.path.dirname(OUT), exist_ok=True)
open(OUT, "w", encoding="utf-8").write(HTML)
print("生成:", OUT, os.path.getsize(OUT), "bytes")
