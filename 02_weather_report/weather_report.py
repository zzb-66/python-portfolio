# -*- coding: utf-8 -*-
"""
定时爬取公开天气数据并生成报表
==============================

数据源：Open-Meteo（https://open-meteo.com）
  - 完全免费、无需注册/Key、返回 JSON
  - 属于公开气象数据，合规友好，适合做作品集演示

功能：
  1. 批量抓取多个城市的实时天气 + 未来 7 天预报
  2. 原始数据存档到 data/（每次一个带时间戳的 JSON）
  3. 历史记录追加到 data/history.csv
  4. 生成报表：
       reports/天气报表_xxx.xlsx   （当前天气 / 未来7天 / 明细 + 折线图）
       reports/天气报表_xxx.html   （可直接用浏览器打开）
  5. 支持定时运行：--daemon --interval 60（每 60 分钟跑一次）

用法：
  python weather_report.py --once                 # 跑一次
  python weather_report.py --daemon --interval 60 # 每 60 分钟跑一次
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
from datetime import datetime

import requests
from openpyxl import Workbook
from openpyxl.chart import LineChart, Reference
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

API_URL = "https://api.open-meteo.com/v1/forecast"
TIMEOUT = (5, 15)
HEADERS = {"User-Agent": "WeatherReportBot/1.0 (portfolio demo)"}

# 城市 -> (纬度, 经度)
CITIES = {
    "北京": (39.9042, 116.4074),
    "上海": (31.2304, 121.4737),
    "广州": (23.1291, 113.2644),
    "深圳": (22.5431, 114.0579),
    "成都": (30.5728, 104.0668),
    "杭州": (30.2741, 120.1551),
    "武汉": (30.5928, 114.3055),
    "西安": (34.3416, 108.9398),
}

# WMO 天气代码 -> 中文描述
WEATHER_CODES = {
    0: "晴", 1: "大部晴朗", 2: "局部多云", 3: "阴",
    45: "雾", 48: "雾凇",
    51: "小毛毛雨", 53: "毛毛雨", 55: "强毛毛雨",
    56: "冻毛毛雨", 57: "强冻毛毛雨",
    61: "小雨", 63: "中雨", 65: "大雨",
    66: "冻雨", 67: "强冻雨",
    71: "小雪", 73: "中雪", 75: "大雪", 77: "雪粒",
    80: "小阵雨", 81: "阵雨", 82: "强阵雨",
    85: "小阵雪", 86: "强阵雪",
    95: "雷暴", 96: "雷暴伴小冰雹", 99: "雷暴伴大冰雹",
}

HEADER_FILL = PatternFill("solid", fgColor="1F4E78")
HEADER_FONT = Font(bold=True, color="FFFFFF")


def log(msg: str) -> None:
    print(f"[{datetime.now():%H:%M:%S}] {msg}")


def weather_name(code) -> str:
    return WEATHER_CODES.get(code, f"未知({code})")


# ------------------------------------------------------------------ 抓取
def fetch_city(name: str, lat: float, lon: float) -> dict:
    """抓取单个城市的数据，返回结构化字典。"""
    params = {
        "latitude": lat,
        "longitude": lon,
        "current": "temperature_2m,relative_humidity_2m,apparent_temperature,"
                   "wind_speed_10m,weather_code",
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,"
                 "precipitation_probability_max",
        "timezone": "Asia/Shanghai",
        "forecast_days": 7,
    }
    resp = requests.get(API_URL, params=params, headers=HEADERS, timeout=TIMEOUT)
    resp.raise_for_status()
    data = resp.json()

    current = data["current"]
    daily = data["daily"]

    return {
        "城市": name,
        "抓取时间": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "当前": {
            "温度": current.get("temperature_2m"),
            "体感温度": current.get("apparent_temperature"),
            "湿度": current.get("relative_humidity_2m"),
            "风速": current.get("wind_speed_10m"),
            "天气": weather_name(current.get("weather_code")),
            "观测时间": current.get("time"),
        },
        "未来7天": [
            {
                "日期": daily["time"][i],
                "最高温": daily["temperature_2m_max"][i],
                "最低温": daily["temperature_2m_min"][i],
                "降水概率": daily["precipitation_probability_max"][i],
                "天气": weather_name(daily["weather_code"][i]),
            }
            for i in range(len(daily["time"]))
        ],
    }


def fetch_all(city_names=None):
    """抓取所有（或指定）城市，单个失败不影响其它。"""
    names = city_names or list(CITIES.keys())
    results = []
    for name in names:
        if name not in CITIES:
            log(f"  [跳过] 未知城市：{name}")
            continue
        lat, lon = CITIES[name]
        try:
            results.append(fetch_city(name, lat, lon))
            log(f"  [完成] {name}")
        except requests.RequestException as exc:
            log(f"  [失败] {name}：{exc}")
        time.sleep(0.3)  # 友好节流，别给公开接口压力
    return results


# ------------------------------------------------------------------ 存档
def save_raw(results, data_dir: str) -> str:
    os.makedirs(data_dir, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = os.path.join(data_dir, f"raw_{stamp}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    return path


def append_history(results, data_dir: str) -> str:
    os.makedirs(data_dir, exist_ok=True)
    path = os.path.join(data_dir, "history.csv")
    new_file = not os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8-sig") as f:
        writer = csv.writer(f)
        if new_file:
            writer.writerow(["抓取时间", "城市", "温度", "体感温度", "湿度", "风速", "天气"])
        for item in results:
            c = item["当前"]
            writer.writerow([
                item["抓取时间"], item["城市"], c["温度"], c["体感温度"],
                c["湿度"], c["风速"], c["天气"],
            ])
    return path


# ------------------------------------------------------------------ Excel 报表
def style_sheet(ws):
    for cell in ws[1]:
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center")
    ws.freeze_panes = "A2"
    for col_idx, column in enumerate(ws.columns, start=1):
        width = max((len(str(c.value)) if c.value is not None else 0 for c in column), default=8)
        ws.column_dimensions[get_column_letter(col_idx)].width = min(max(width + 2, 10), 30)


def build_excel(results, path: str) -> None:
    wb = Workbook()

    # --- 当前天气 ---
    ws = wb.active
    ws.title = "当前天气"
    ws.append(["城市", "温度(°C)", "体感(°C)", "湿度(%)", "风速(km/h)", "天气", "观测时间"])
    for item in results:
        c = item["当前"]
        ws.append([item["城市"], c["温度"], c["体感温度"], c["湿度"], c["风速"], c["天气"], c["观测时间"]])
    style_sheet(ws)

    # --- 未来7天最高温（宽表 + 折线图）---
    dates = results[0]["未来7天"] if results else []
    header = ["城市"] + [d["日期"][5:] for d in dates]  # 只显示 MM-DD
    ws2 = wb.create_sheet("未来7天最高温")
    ws2.append(header)
    for item in results:
        ws2.append([item["城市"]] + [d["最高温"] for d in item["未来7天"]])
    style_sheet(ws2)

    if results:
        chart = LineChart()
        chart.title = "未来7天最高气温对比"
        chart.y_axis.title = "温度(°C)"
        chart.x_axis.title = "日期"
        data = Reference(ws2, min_col=2, max_col=1 + len(dates), min_row=1, max_row=ws2.max_row)
        chart.add_data(data, titles_from_data=True, from_rows=True)
        chart.set_categories(Reference(ws2, min_col=2, min_row=1, max_col=1 + len(dates)))
        ws2.add_chart(chart, f"A{ws2.max_row + 3}")

    # --- 明细（长表）---
    ws3 = wb.create_sheet("明细")
    ws3.append(["城市", "日期", "最高温(°C)", "最低温(°C)", "降水概率(%)", "天气"])
    for item in results:
        for d in item["未来7天"]:
            ws3.append([item["城市"], d["日期"], d["最高温"], d["最低温"], d["降水概率"], d["天气"]])
    style_sheet(ws3)

    wb.save(path)


# ------------------------------------------------------------------ HTML 报表
HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<title>天气报表</title>
<style>
  body {{ font-family: "Microsoft YaHei", Arial, sans-serif; margin: 24px; color: #222; background: #f5f7fa; }}
  h1 {{ color: #1F4E78; }}
  .grid {{ display: flex; flex-wrap: wrap; gap: 16px; }}
  .card {{ background: #fff; border-radius: 10px; padding: 16px 20px; width: 190px;
           box-shadow: 0 2px 8px rgba(0,0,0,.08); }}
  .card .city {{ font-size: 18px; font-weight: bold; }}
  .card .temp {{ font-size: 32px; color: #1F4E78; margin: 6px 0; }}
  .card .meta {{ font-size: 13px; color: #666; line-height: 1.7; }}
  table {{ border-collapse: collapse; width: 100%; background: #fff; margin-top: 12px; }}
  th, td {{ border: 1px solid #e3e8ef; padding: 8px 10px; text-align: center; font-size: 14px; }}
  th {{ background: #1F4E78; color: #fff; }}
  tr:nth-child(even) td {{ background: #f7f9fc; }}
  .foot {{ color: #999; font-size: 12px; margin-top: 16px; }}
</style>
</head>
<body>
  <h1>天气报表</h1>
  <p>生成时间：{generated}</p>
  <h2>实时天气</h2>
  <div class="grid">
    {cards}
  </div>
  <h2>未来 7 天预报</h2>
  <table>
    <tr><th>城市</th><th>日期</th><th>最高温</th><th>最低温</th><th>降水概率</th><th>天气</th></tr>
    {rows}
  </table>
  <p class="foot">数据来源：Open-Meteo · 本报表由 Python 自动生成</p>
</body>
</html>
"""


def build_html(results, path: str) -> None:
    cards = []
    rows = []
    for item in results:
        c = item["当前"]
        cards.append(
            f'<div class="card"><div class="city">{item["城市"]}</div>'
            f'<div class="temp">{c["温度"]}°C</div>'
            f'<div class="meta">天气：{c["天气"]}<br>体感：{c["体感温度"]}°C<br>'
            f'湿度：{c["湿度"]}%<br>风速：{c["风速"]} km/h</div></div>'
        )
        for d in item["未来7天"]:
            rows.append(
                f'<tr><td>{item["城市"]}</td><td>{d["日期"]}</td><td>{d["最高温"]}°C</td>'
                f'<td>{d["最低温"]}°C</td><td>{d["降水概率"]}%</td><td>{d["天气"]}</td></tr>'
            )

    html = HTML_TEMPLATE.format(
        generated=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        cards="\n    ".join(cards),
        rows="\n    ".join(rows),
    )
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)


# ------------------------------------------------------------------ 一次完整任务
def run_once(out_dir="reports", data_dir="data", city_names=None) -> int:
    log("开始抓取天气数据 ...")
    results = fetch_all(city_names)
    if not results:
        log("没有拿到任何数据，任务结束。")
        return 1

    os.makedirs(out_dir, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M")

    raw_path = save_raw(results, data_dir)
    hist_path = append_history(results, data_dir)

    xlsx_path = os.path.join(out_dir, f"天气报表_{stamp}.xlsx")
    html_path = os.path.join(out_dir, f"天气报表_{stamp}.html")
    build_excel(results, xlsx_path)
    build_html(results, html_path)

    log(f"原始数据：{raw_path}")
    log(f"历史记录：{hist_path}")
    log(f"Excel 报表：{xlsx_path}")
    log(f"HTML 报表 ：{html_path}")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="定时爬取天气数据并生成报表")
    parser.add_argument("--once", action="store_true", help="只运行一次（默认）")
    parser.add_argument("--daemon", action="store_true", help="常驻运行，按间隔重复")
    parser.add_argument("--interval", type=int, default=60, help="daemon 模式间隔（分钟）")
    parser.add_argument("--outdir", default="reports", help="报表输出目录")
    parser.add_argument("--datadir", default="data", help="原始数据目录")
    parser.add_argument("--cities", help="只抓这些城市，逗号分隔，如：北京,上海")
    args = parser.parse_args(argv)

    city_names = args.cities.split(",") if args.cities else None

    if args.daemon:
        import schedule  # 延迟导入，--once 模式不需要它

        log(f"进入定时模式，每 {args.interval} 分钟运行一次，Ctrl+C 退出")
        schedule.every(args.interval).minutes.do(run_once, args.outdir, args.datadir, city_names)
        run_once(args.outdir, args.datadir, city_names)  # 启动时先跑一次
        while True:
            schedule.run_pending()
            time.sleep(1)

    return run_once(args.outdir, args.datadir, city_names)


if __name__ == "__main__":
    sys.exit(main())
