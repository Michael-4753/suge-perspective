#!/usr/bin/env python3
"""Reproduce the first-party Bilibili corpus used by 03-expression-dna.md.

Source: api.bilibili.com/x/series/recArchivesByKeywords (title-keyword enumeration,
NOT the complete account archive). Fetched 2026-12-11, UTC+8.
Writes: bilibili-archives-20261211.json (raw), archive-stats.txt (derived).
"""
import json
import re
import time
import urllib.request
import urllib.parse
from collections import Counter
from datetime import datetime, timezone, timedelta
from pathlib import Path

MID = 381661000
HERE = Path(__file__).resolve().parent
KEYWORDS = [
    "挑战", "0元", "零元", "生存", "流浪", "肯德基", "麦当劳", "外卖",
    "免费", "捡", "宝箱", "庇护所", "废弃", "酒店", "探险", "副本",
    "利息", "一万块", "万元", "余额", "吃播", "粉丝", "带粉丝",
    "第一天", "大结局", "全剧终", "番外", "教程", "记录", "今天",
    "旅行", "北京", "南京", "三亚", "杭州", "深圳", "昆明", "香港",
    "女家人", "网恋", "买房", "腰伤", "快乐", "山高水长", "人间皆自由",
    "流浪地球", "三文鱼", "面包蟹", "鹅肝", "炸鸡", "汉堡", "城市",
    "苏哥", "钱", "直播", "龙场悟道", "中元节", "过夜", "自助餐",
]
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
OPENER.addheaders = [
    ("User-Agent", "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"),
    ("Referer", "https://space.bilibili.com/%d/" % MID),
]
TZ = timezone(timedelta(hours=8))


def fetch(keyword, pn=1):
    url = "https://api.bilibili.com/x/series/recArchivesByKeywords?" + urllib.parse.urlencode(
        {"mid": MID, "keywords": keyword, "ps": 20, "pn": pn}
    )
    with OPENER.open(url, timeout=25) as r:
        return json.loads(r.read().decode("utf-8"))


def main():
    archives = {}
    pages = 0
    for kw in KEYWORDS:
        for pn in (1, 2, 3):
            try:
                d = fetch(kw, pn)
            except Exception as e:
                print("FAIL", kw, pn, e)
                break
            pages += 1
            items = (d.get("data") or {}).get("archives") or []
            for a in items:
                archives[a["bvid"]] = a
            if len(items) < 20:
                break
            time.sleep(0.12)
    rows = sorted(archives.values(), key=lambda a: a["pubdate"])
    raw = HERE / "bilibili-archives-20261211.json"
    raw.write_text(
        json.dumps({"mid": MID, "fetched_at": "2026-12-11 UTC+8",
                    "method": "x/series/recArchivesByKeywords keyword enumeration; NOT full archive",
                    "keyword_count": len(KEYWORDS), "request_count": pages,
                    "video_count": len(rows), "archives": rows},
                   ensure_ascii=False, indent=1), encoding="utf-8")

    lines = []
    p = lines.append
    p("=== B 站一手投稿语料统计（2026-12-11 采集，UTC+8） ===")
    p("枚举关键词 %d 组 / 请求 %d 次 / 去重投稿 %d 条" % (len(KEYWORDS), pages, len(rows)))
    p("时间跨度：%s → %s" % (
        datetime.fromtimestamp(rows[0]["pubdate"], TZ).strftime("%Y-%m-%d %H:%M"),
        datetime.fromtimestamp(rows[-1]["pubdate"], TZ).strftime("%Y-%m-%d %H:%M")))
    years = Counter(datetime.fromtimestamp(a["pubdate"], TZ).year for a in rows)
    p("按年：" + ", ".join("%d=%d" % kv for kv in sorted(years.items())))
    months = Counter(datetime.fromtimestamp(a["pubdate"], TZ).strftime("%Y-%m") for a in rows)
    p("最密月份：" + ", ".join("%s=%d" % kv for kv in months.most_common(8)))
    p("")
    p("=== 标题高频词（2-4 字，去停用词，前 40） ===")
    stop = set("的了在是我也就都还有不没这那一个今天挑战第天块钱能吃到多少钱记录真"
               "实时候什么怎么为了吧啊哦吗把被给让从对和与之或以及一个自己")
    c = Counter()
    for a in rows:
        for n in (2, 3, 4):
            for w in re.findall(r"[\u4e00-\u9fff]{%d}" % n, a["title"]):
                if w not in stop and len(set(w)) > 1:
                    c[w] += 1
    p(" | ".join("%s:%d" % kv for kv in c.most_common(40)))
    p("")
    p("=== 标题结构标记 ===")
    markers = {
        "挑战": "挑战", "第N天": r"第[一二三四五六七八九十百\d]+天", "余额/剩": "余额|还剩|剩",
        "大结局/全剧终/番外": "大结局|全剧终|番外", "教程/技能/学习": "教程|技能|学习",
        "免费/0元/一分钱不花": "免费|0元|零元|一分钱", "捡/宝箱": "捡|宝箱",
        "肯德基/麦当劳": "肯德基|麦当劳|KFC", "外卖": "外卖", "利息": "利息",
        "一万块": "一万块|一万", "吃播": "吃播", "带粉丝": "带粉丝", "女家人": "女家人",
        "感叹号": "！|!", "数字金额": r"\d+元|\d+块|\d+万|\d+毛",
        "失败/挑战失败": "失败", "开心/快乐/自由": "开心|快乐|自由",
    }
    for k, pat in markers.items():
        n = sum(1 for a in rows if re.search(pat, a["title"]))
        p("%-24s %3d / %d  (%.0f%%)" % (k, n, len(rows), 100.0 * n / len(rows)))
    p("")
    p("=== 播放量分布（同口径 stat.view） ===")
    views = sorted(a["stat"]["view"] for a in rows)
    p("中位 %d / 均值 %d / 最高 %d / 最低 %d" % (
        views[len(views) // 2], sum(views) // len(views), views[-1], views[0]))
    p("Top 12：")
    for a in sorted(rows, key=lambda x: -x["stat"]["view"])[:12]:
        p("  %10d  %s  %s  %s" % (
            a["stat"]["view"],
            datetime.fromtimestamp(a["pubdate"], TZ).strftime("%Y-%m-%d"),
            a["bvid"], a["title"]))
    p("")
    p("=== 2026-10-30 起「一万块钱能躺多少天」逐日标题（余额播报结构） ===")
    for a in rows:
        d = datetime.fromtimestamp(a["pubdate"], TZ)
        if d >= datetime(2026, 10, 30, tzinfo=TZ) and ("一万" in a["title"] or "躺多少天" in a["title"] or "流浪地球" in a["title"]):
            p("  %s  %7d  %s" % (d.strftime("%m-%d"), a["stat"]["view"], a["title"]))
    p("")
    p("=== 视频时长 ===")
    ds = sorted(a["duration"] for a in rows)
    p("中位 %d 秒 / 最长 %d 秒 / 最短 %d 秒" % (ds[len(ds) // 2], ds[-1], ds[0]))
    (HERE / "archive-stats.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
