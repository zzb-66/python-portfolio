# Python 实用项目集

![Python](https://img.shields.io/badge/Python-3.9%2B-blue)
![License](https://img.shields.io/badge/License-MIT-green)
![Tests](https://img.shields.io/badge/tests-9%20passed-brightgreen)

三个独立、可直接运行的小项目，覆盖 **办公自动化 / 数据采集与报表 / Web API** 三种常见场景。
每个项目都自带 `README.md`、`requirements.txt`，代码带中文注释，适合学习与二次开发。

## 项目一览

| 项目 | 主题 | 技术点 |
|---|---|---|
| [01_excel_tool](01_excel_tool) | Excel 批量处理 | openpyxl、数据清洗、汇总、Excel 图表 |
| [02_weather_report](02_weather_report) | 定时爬取 + 自动报表 | requests、公开 API、定时任务、Excel/HTML 报表 |
| [03_flask_api](03_flask_api) | REST 接口 | Flask、SQLite、参数校验、API Key 鉴权、单元测试 |

## 目录结构

```
python_portfolio/
├── 01_excel_tool/
│   ├── excel_tool.py
│   ├── README.md
│   └── requirements.txt
├── 02_weather_report/
│   ├── weather_report.py
│   ├── README.md
│   └── requirements.txt
├── 03_flask_api/
│   ├── app.py
│   ├── test_api.py
│   ├── README.md
│   └── requirements.txt
├── LICENSE
└── README.md
```

## 快速开始

### 1. Excel 批量处理工具

```bash
cd 01_excel_tool
pip install -r requirements.txt
python excel_tool.py --demo        # 自动生成示例数据并处理
```

产出 `output/汇总.xlsx`（明细 / 按文件汇总 / 按产品汇总 + 柱状图）和 `汇总.csv`。

### 2. 定时爬取天气并生成报表

```bash
cd 02_weather_report
pip install -r requirements.txt
python weather_report.py --once                    # 跑一次
python weather_report.py --daemon --interval 60    # 每 60 分钟一次
```

数据源为 [Open-Meteo](https://open-meteo.com)（公开、免费、无需 Key）。
产出 `reports/天气报表_*.xlsx` 和 `reports/天气报表_*.html`。

### 3. 迷你 Todo REST API

```bash
cd 03_flask_api
pip install -r requirements.txt
python -m unittest test_api -v     # 9 个测试
python app.py                      # 启动，访问 http://127.0.0.1:5000
```

支持增删改查、列表筛选、参数校验、可选 API Key 鉴权。

## 技术栈

- Python 3.9+
- `requests` · `openpyxl` · `Flask` · `schedule`
- SQLite（标准库）
- `unittest`（标准库）

## 说明

- 示例数据（Excel）为程序随机生成，仅用于演示。
- 天气数据来自公开 API，仅抓取公开信息并做了请求节流。
- 运行时产物（示例数据、报表、数据库）已在 `.gitignore` 中排除，不会被提交。

## License

[MIT](LICENSE)
