# -*- coding: utf-8 -*-
"""
Excel 批量处理工具
==================

功能：
  1. 扫描一个文件夹里的所有 .xlsx 文件
  2. 清洗数据：去空行、去空格、自动补算缺失的「销售额」
  3. 汇总：按文件统计、按产品统计、生成明细
  4. 输出：一个带图表的 Excel（多工作表）+ 一个 CSV

用法：
  # 一键生成示例数据并跑通演示
  python excel_tool.py --demo

  # 处理你自己的表格
  python excel_tool.py --input 你的文件夹 --output 输出文件夹

表格要求：
  至少包含这些列（顺序随意）：日期、产品、数量、单价、销售额
  其中「销售额」可以留空，脚本会用「数量 × 单价」自动补算。
"""

from __future__ import annotations

import argparse
import csv
import glob
import os
import random
import sys
from datetime import date, datetime, timedelta

from openpyxl import Workbook, load_workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

# 必需列 / 输出样式
REQUIRED_COLUMNS = ["日期", "产品", "数量", "单价", "销售额"]
HEADER_FILL = PatternFill("solid", fgColor="1F4E78")
HEADER_FONT = Font(bold=True, color="FFFFFF")
MONEY_FORMAT = "#,##0.00"


# ------------------------------------------------------------------ 小工具
def log(msg: str) -> None:
    print(msg)


def parse_number(value):
    """把单元格里的值尽量转成 float；转不了返回 None。"""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).replace(",", "").strip()
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def norm_date(value):
    """把日期单元格统一成 YYYY-MM-DD 字符串。"""
    if isinstance(value, (datetime, date)):
        return value.strftime("%Y-%m-%d")
    if value is None:
        return None
    text = str(value).strip()
    return text or None


# ------------------------------------------------------------------ 示例数据
def generate_sample_data(folder: str, months: int = 3, seed: int = 42) -> None:
    """生成若干个月的模拟销售数据，方便直接演示。"""
    os.makedirs(folder, exist_ok=True)
    rnd = random.Random(seed)
    products = {"A产品": 19.9, "B产品": 35.5, "C产品": 9.9, "D产品": 68.0}

    for m in range(months):
        wb = Workbook()
        ws = wb.active
        ws.title = "销售数据"
        ws.append(REQUIRED_COLUMNS)

        first_day = date(2026, 9, 1)
        month_start = first_day.replace(month=first_day.month + m)

        for _ in range(40):
            day = month_start + timedelta(days=rnd.randint(0, 27))
            product = rnd.choice(list(products))
            price = products[product]
            qty = rnd.randint(1, 20)
            # 约 15% 的行故意把销售额留空，用来演示「自动补算」
            sales = None if rnd.random() < 0.15 else round(qty * price, 2)
            ws.append([day.isoformat(), product, qty, price, sales])
            if rnd.random() < 0.05:
                ws.append([None] * 5)  # 空行，演示清洗

        path = os.path.join(folder, f"销售_{month_start.year}-{month_start.month:02d}.xlsx")
        wb.save(path)
        log(f"[demo] 已生成 {path}")


# ------------------------------------------------------------------ 清洗
def process_file(path: str):
    """读取单个 Excel 并返回清洗后的记录列表。"""
    try:
        wb = load_workbook(path, data_only=True)
    except Exception as exc:  # 文件损坏 / 不是 xlsx
        log(f"  [跳过] {os.path.basename(path)}：无法打开（{exc}）")
        return []

    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        log(f"  [跳过] {os.path.basename(path)}：空文件")
        return []

    header = [str(h).strip() if h is not None else "" for h in rows[0]]
    index = {name: header.index(name) for name in REQUIRED_COLUMNS if name in header}

    missing = [name for name in REQUIRED_COLUMNS if name not in index]
    if missing:
        log(f"  [跳过] {os.path.basename(path)}：缺少列 {missing}")
        return []

    records = []
    for row in rows[1:]:
        # 整行为空则跳过
        if all(v is None or (isinstance(v, str) and not v.strip()) for v in row):
            continue

        d = norm_date(row[index["日期"]])
        product = row[index["产品"]]
        if not d or product is None or not str(product).strip():
            continue  # 缺日期或缺产品，无法统计

        qty = parse_number(row[index["数量"]]) or 0.0
        price = parse_number(row[index["单价"]]) or 0.0
        sales = parse_number(row[index["销售额"]])
        if sales is None:  # 销售额缺失 → 自动补算
            sales = round(qty * price, 2)

        records.append(
            {
                "来源文件": os.path.basename(path),
                "日期": d,
                "产品": str(product).strip(),
                "数量": qty,
                "单价": price,
                "销售额": sales,
            }
        )
    return records


# ------------------------------------------------------------------ 输出
def style_sheet(ws, money_columns=()):
    """统一表头样式、冻结首行、设置列宽和金额格式。"""
    for cell in ws[1]:
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center")
    ws.freeze_panes = "A2"

    for col_idx, column in enumerate(ws.columns, start=1):
        width = max(
            (len(str(c.value)) if c.value is not None else 0 for c in column),
            default=8,
        )
        ws.column_dimensions[get_column_letter(col_idx)].width = min(max(width + 2, 10), 40)

    for col_idx in money_columns:
        for cell in ws.iter_cols(min_col=col_idx, max_col=col_idx, min_row=2):
            for c in cell:
                c.number_format = MONEY_FORMAT


def build_summary_xlsx(records, out_path: str) -> None:
    wb = Workbook()

    # --- 明细 ---
    detail = wb.active
    detail.title = "明细"
    headers = ["来源文件", "日期", "产品", "数量", "单价", "销售额"]
    detail.append(headers)
    for r in records:
        detail.append([r[h] for h in headers])
    style_sheet(detail, money_columns=(5, 6))

    # --- 按文件汇总 ---
    per_file = {}
    for r in records:
        item = per_file.setdefault(r["来源文件"], {"行数": 0, "数量": 0.0, "销售额": 0.0})
        item["行数"] += 1
        item["数量"] += r["数量"]
        item["销售额"] += r["销售额"]

    fs = wb.create_sheet("按文件汇总")
    fs.append(["来源文件", "有效行数", "数量合计", "销售额合计"])
    for name, item in sorted(per_file.items()):
        fs.append([name, item["行数"], item["数量"], round(item["销售额"], 2)])
    style_sheet(fs, money_columns=(4,))

    # --- 按产品汇总 + 图表 ---
    per_product = {}
    for r in records:
        item = per_product.setdefault(r["产品"], {"数量": 0.0, "销售额": 0.0})
        item["数量"] += r["数量"]
        item["销售额"] += r["销售额"]

    total_sales = sum(v["销售额"] for v in per_product.values()) or 1.0
    ps = wb.create_sheet("按产品汇总")
    ps.append(["产品", "数量合计", "销售额合计", "销售额占比"])
    for name, item in sorted(per_product.items(), key=lambda kv: kv[1]["销售额"], reverse=True):
        ps.append([name, item["数量"], round(item["销售额"], 2), item["销售额"] / total_sales])
    style_sheet(ps, money_columns=(3,))
    for cell in ps["D"][1:]:
        cell.number_format = "0.00%"

    # 柱状图：产品 vs 销售额
    chart = BarChart()
    chart.title = "各产品销售额"
    chart.y_axis.title = "销售额"
    chart.x_axis.title = "产品"
    data = Reference(ps, min_col=3, min_row=1, max_row=ps.max_row)
    cats = Reference(ps, min_col=1, min_row=2, max_row=ps.max_row)
    chart.add_data(data, titles_from_data=True)
    chart.set_categories(cats)
    ps.add_chart(chart, "F2")

    wb.save(out_path)


def build_summary_csv(records, out_path: str) -> None:
    headers = ["来源文件", "日期", "产品", "数量", "单价", "销售额"]
    # utf-8-sig 让 Excel 打开 CSV 不乱码
    with open(out_path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=headers)
        writer.writeheader()
        for r in records:
            writer.writerow({h: r[h] for h in headers})


# ------------------------------------------------------------------ 主流程
def run(input_dir: str, output_dir: str) -> int:
    files = sorted(glob.glob(os.path.join(input_dir, "*.xlsx")))
    files = [f for f in files if not os.path.basename(f).startswith("~$")]  # 排除临时文件
    if not files:
        log(f"在 {input_dir} 里没有找到 .xlsx 文件")
        return 1

    log(f"发现 {len(files)} 个 Excel 文件，开始处理 ...")
    all_records = []
    for path in files:
        records = process_file(path)
        log(f"  [完成] {os.path.basename(path)}：{len(records)} 行有效数据")
        all_records.extend(records)

    if not all_records:
        log("没有可用的数据，退出。")
        return 1

    os.makedirs(output_dir, exist_ok=True)
    xlsx_path = os.path.join(output_dir, "汇总.xlsx")
    csv_path = os.path.join(output_dir, "汇总.csv")
    build_summary_xlsx(all_records, xlsx_path)
    build_summary_csv(all_records, csv_path)

    total = sum(r["销售额"] for r in all_records)
    log("")
    log(f"总有效行数：{len(all_records)}")
    log(f"总销售额：{total:,.2f}")
    log(f"已输出：{xlsx_path}")
    log(f"已输出：{csv_path}")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Excel 批量处理工具")
    parser.add_argument("--input", "-i", help="待处理的 .xlsx 文件夹")
    parser.add_argument("--output", "-o", default="output", help="输出文件夹（默认 output）")
    parser.add_argument("--demo", action="store_true", help="生成示例数据并处理")
    args = parser.parse_args(argv)

    if args.demo:
        generate_sample_data("sample_data")
        args.input = "sample_data"
        args.output = args.output or "output"

    if not args.input:
        parser.print_help()
        return 1

    return run(args.input, args.output)


if __name__ == "__main__":
    sys.exit(main())
