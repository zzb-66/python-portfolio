# 定时爬取天气数据并生成报表

从公开气象接口抓取多城市天气，存历史、出报表，可按间隔自动运行。

![效果预览](../docs/screenshots/weather_report.jpg)

## 数据源

[Open-Meteo](https://open-meteo.com)：免费、无需 Key、返回 JSON、
属于公开气象数据，合规友好。**只抓公开数据、加了节流，不碰任何隐私内容。**

## 功能

- 多城市实时天气 + 未来 7 天预报
- 原始 JSON 存档（`data/raw_*.json`）
- 历史记录追加（`data/history.csv`）
- 生成 Excel 报表（3 个工作表 + 折线图）
- 生成 HTML 报表（浏览器直接打开）
- 定时模式（`--daemon`）

## 安装

```bash
pip install -r requirements.txt
```

## 使用

```bash
# 跑一次
python weather_report.py --once

# 只抓指定城市
python weather_report.py --once --cities 北京,上海,广州

# 每 60 分钟自动跑一次
python weather_report.py --daemon --interval 60
```

## 输出

```
data/
  raw_20261210_2203.json   # 原始数据
  history.csv              # 历史记录
reports/
  天气报表_20261210_2203.xlsx   # 当前天气 / 未来7天最高温 / 明细（含折线图）
  天气报表_20261210_2203.html   # 可直接发给别人看的网页报表
```

## 定时运行的两种方式

1. **脚本自带**：`python weather_report.py --daemon --interval 60`
2. **Windows 任务计划程序**（更适合服务器/长期运行）：
   - 创建基本任务 → 触发器选「每天/每天重复」
   - 操作选「启动程序」→ 程序填 `python.exe`，
     参数填 `weather_report.py --once`，起始于填项目目录

## 可以继续扩展的方向

- 接企业微信/钉钉/邮件机器人，定时推送报表
- 数据入库（SQLite/MySQL），做趋势分析
- 换成其它公开数据源（汇率、股票指数、空气质量等）
- 加 Web 页面实时展示
