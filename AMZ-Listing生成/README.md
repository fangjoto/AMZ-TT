# AMZ-Listing生成

用一个 Codex Skill 把任务表、人工分级关键词库和产品信息表整理成逐个 MSKU 的 Amazon Listing。当前版本为 **V4.1**。

[下载安装包](./amazon-listing-unified.zip?raw=1) · [浏览 Skill](./amazon-listing-unified/SKILL.md) · [主程序](./amazon-listing-unified/scripts/main.py) · [运行说明](./amazon-listing-unified/references/run.md)

## 安装和调用

1. 准备 Python 3.10 或更高版本。脚本只用标准库，无需安装其他 Amazon Skill。
2. 解压安装包，把 `amazon-listing-unified` 文件夹放入 `~/.codex/skills/`。Windows 下确认文件位于 `%USERPROFILE%\.codex\skills\amazon-listing-unified\SKILL.md`。升级前先备份同名旧目录。
3. 重启 Codex，打开工作区，附上三份表格。在新对话中输入下面的请求。

> 调用 $amazon-listing-unified，按任务表、关键词表和产品表生成全变体 Listing。沿用我的关键词分级，尺寸放亮点，保留父体SKU 和全部 MSKU。交付可编辑 HTML、CSV、文案和分析摘要，不做九图。

## 资料和输出

| 输入 | 用途 |
| --- | --- |
| 任务表 | 确认品名、受众、语言、材质、尺寸与使用限制 |
| 关键词表 | 保留人工等级和 ABA 数据，读取 Unique Words 及筛选隐藏行，按短语包含关系合并词根 |
| 产品信息表 | 按父体SKU 和 MSKU 对齐实际变体，保留颜色、数量和单位 |
| 可选竞品表 | 按卖点统计频次，整理买家问题与可验证的差异 |

默认标题上限 75 字符，Item Highlights 上限 125 字符。优先把物理尺寸放在亮点开头。ST 先补符合产品事实的未覆盖词根，再从一级、二级依次补足预算。只有标记为「未收录」的词可由助手补判。

Codex 负责分析、写作和语义复核。Python 主程序负责读表、规划亮点、计算覆盖及 ST、检查文案并打包。单独运行 start 只会完成资料接收和初排。主流程保留每轮结果，检查失败时可修正草稿后续跑。

- `Listing.html` 支持离线编辑、切换子体、调整亮点与五点、重算 ST。
- `listing.csv` 按父体SKU 和 MSKU 列出运营文案，`coverage.csv` 在有词库时列出覆盖和缺口。
- `drafts.txt` 包含十点选稿、优选五点、长描述、五条卖家场景文案及十组问答。传入已审阅的摘要时，交付包也会包含该文件。

## 开发与复核

在解压后的 Skill 目录运行以下命令，测试使用示例数据。

```sh
python -B -m unittest discover -s tests
python scripts/main.py --help
```

[配套敏感词库](./amazon-listing-unified/assets/敏感词-词库.xlsx) 用于本地检查。具体产品的关键词表由使用者提供。脚本不会自动上传商品。生成的 HTML、CSV 和交付包可能包含业务数据，请保存在私人工作区。发布商品前仍需核对事实及站点类目要求。
