# 第一张表字段映射

下表适用于《亚马逊平台数据统计表》的 A–Y 布局。先按表头核对位置。不同国家语言的行名按业务含义匹配，例如英国的 Postage credits 和美国的 Shipping credits 都属于其他收入。法国 Revenus / Dépenses / Transferts、德国 Einnahmen / Ausgaben / Übertragungen 分别对应 Income / Expenses / Transfers。

| 列 | 填写依据 |
|---|---|
| A–E | YYYYMM、经用户确认的店铺简称、主体、站点、原币币种。店铺名称用于核对账户。站点和币种沿用模板写法。 |
| F | 对应账期的原币兑人民币月初汇率 |
| G、H | FBA product sales、FBA product sale refunds |
| I、J | Promotional rebates、Promotional rebate refunds |
| K | 其他收入，用 Income 减去 G 至 J 的合计 |
| L、M | Summary 的 Income 原币合计、人民币折算 |
| N、O | FBA selling fees、Selling fee refunds |
| P、Q | FBA transaction fees、FBA transaction fee refunds |
| R、S | Cost of Advertising、Refund for Advertiser |
| T | FBA inventory and inbound services fees（表内“仓储费”） |
| U | 平台其他费用，用 Expenses 减去 N 至 T 的合计 |
| V、W | Summary 的 Expenses 原币合计、人民币折算 |
| X、Y | Summary 的 Transfers 原币净额、人民币折算 |

保留月报符号，Transfers 取汇总净额（可能含失败转账或信用卡回收款）。单列 Tax 不并入其他收入或费用。非 FBA 销售、运费抵扣、库存赔偿等项目如出现，按该表口径留在 K 的差额中。平台其他交易费、退款管理费等留在 U 的差额中。

以第 8 行为例，K 为 `=L8-SUM(G8:J8)`，M 为 `=L8*F8`，U 为 `=V8-SUM(N8:T8)`，W 为 `=V8*F8`，Y 为 `=X8*F8`。按模板显示精度展示人民币金额，保留原公式精度。如当月汇率未确认，人民币栏暂空，或用条件公式显示空白，待汇率补齐后再核算。

## 独立复录文件

对标准布局且汇率齐全的已填行，可按下例制作临时 UTF-8 JSON（示例为虚构数据）。从用户已确认的映射、第二次查看的 PDF、汇率来源分别抄录。K、U 填原报表其余项目的独立小计。明细项逐一核对后才能记录 0。该文件用于本地比较，无需上传到技能仓库。

```json
[
  {
    "row": 8, "source": "示例月报.pdf", "store": "示例店铺全称",
    "cells": {
      "A": 202601, "B": "示例简称", "C": "示例公司", "D": "英国", "E": "英镑", "F": "8.5",
      "G": 100, "H": -10, "I": -2, "J": 1, "K": 5, "L": 94,
      "N": -10, "O": 1, "P": -9, "Q": 0, "R": -3, "S": 0, "T": -2, "U": -1, "V": -24, "X": -70
    }
  }
]
```

执行 `python scripts/recheck.py 已填.xlsx 独立复录.json`，需要 Python 和 openpyxl。脚本只读第一张表，检查上述输入、三个换算结果、五个公式单元格和新增行的留空列，并提示错误位置。公式引用及其他工作表是否保留仍按主流程检查。
