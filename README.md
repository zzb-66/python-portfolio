# Python 实用项目集

[![CI](https://github.com/zzb-66/python-portfolio/actions/workflows/ci.yml/badge.svg)](https://github.com/zzb-66/python-portfolio/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.10%2B-blue)
![License](https://img.shields.io/badge/License-MIT-green)

三个独立、可直接运行的小项目，覆盖 **办公自动化 / 数据采集与报表 / Web API** 三种常见场景。
代码带中文注释，每个项目都自带 `README.md` 与 `requirements.txt`，适合学习、二次开发和作品展示。

> 📄 更完整的项目介绍、简历描述与接单话术见 [docs/项目介绍.md](docs/项目介绍.md)。

## 项目一览

| 项目 | 主题 | 技术点 |
|---|---|---|
| [01_excel_tool](01_excel_tool) | Excel 批量处理 | openpyxl、数据清洗、汇总、Excel 图表 |
| [02_weather_report](02_weather_report) | 定时爬取 + 自动报表 | requests、公开 API、定时任务、Excel/HTML 报表 |
| [03_flask_api](03_flask_api) | REST 接口 | Flask、SQLite、参数校验、API Key 鉴权、单元测试 |

## 效果预览

### 1. Excel 批量处理——汇总结果

![Excel 汇总结果](docs/screenshots/excel_tool.jpg)

### 2. 定时爬取天气——自动生成 HTML 报表

![天气报表](docs/screenshots/weather_report.jpg)

### 3. Flask Todo API——内置演示页

![Todo API](docs/screenshots/flask_api.jpg)

## 目录结构

```
python_portfolio/
├── .github/workflows/ci.yml     # GitHub Actions 持续集成
├── docs/
│   ├── screenshots/             # 效果截图
│   └── 项目介绍.md               # 简历/接单用详细介绍
├── 01_excel_tool/
├── 02_weather_report/
├── 03_flask_api/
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

浏览器打开 `http://127.0.0.1:5000/demo` 可直接体验增删改查。

## 测试与 CI

仓库已接入 GitHub Actions：每次 push / PR 会：
- 在 Python 3.10 与 3.12 上运行 Flask 的 9 个单元测试
- 运行 Excel 工具的演示流程做冒烟测试
- 对天气脚本做语法检查

## 技术栈

- Python 3.10+
- `requests` · `openpyxl` · `Flask` · `schedule`
- SQLite（标准库）
- `unittest`（标准库）

## 说明

- 示例数据（Excel）为程序随机生成，仅用于演示。
- 天气数据来自公开 API，只抓取公开信息并做了请求节流。
- 运行时产物（示例数据、报表、数据库）已在 `.gitignore` 中排除，不会被提交。

## License

[MIT](LICENSE)
