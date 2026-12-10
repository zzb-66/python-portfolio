# Excel 批量处理工具

把一堆结构相同的 Excel 汇总成一个带图表的报表。

![效果预览](../docs/screenshots/excel_tool.jpg)

## 功能

- 扫描文件夹下所有 `.xlsx`
- 清洗：去空行、去空格、自动补算缺失的「销售额」
- 汇总：按文件、按产品、明细
- 输出：一个多工作表 Excel（含柱状图）+ 一个 CSV

## 安装

```bash
pip install -r requirements.txt
```

## 使用

```bash
# 一键演示：自动生成 3 个月的示例数据并处理
python excel_tool.py --demo

# 处理自己的表格
python excel_tool.py --input 你的文件夹 --output 输出文件夹
```

## 输入表格要求

至少包含这些列（顺序随意）：

`日期 | 产品 | 数量 | 单价 | 销售额`

其中「销售额」可以留空，脚本会用 `数量 × 单价` 自动补算。
缺少必需列或文件损坏的文件会被跳过并打印原因。

## 输出

```
output/
  汇总.xlsx   # 明细 / 按文件汇总 / 按产品汇总（带柱状图）
  汇总.csv    # 明细，UTF-8-SIG 编码，Excel 打开不乱码
```

## 可以继续扩展的方向

- 支持 `.xls`、`.csv`
- 多个工作表分别统计
- 增加「按月份/地区」维度
- 打包成 exe（PyInstaller）方便非程序员客户使用
